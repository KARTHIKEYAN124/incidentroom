"""Estimate two-hop exposure to flagged dependencies in an imported case."""
import argparse
import json
from contextlib import closing
from pathlib import Path
import sqlite3

import torch
from torch import nn

from incidentroom.workspace import load


class DependencyGNN(nn.Module):
    def __init__(self):
        super().__init__()
        self.first = nn.Linear(2, 12)
        self.second = nn.Linear(24, 1)

    def forward(self, edges, alerts):
        adjacency = edges / edges.sum(-1, keepdim=True).clamp_min(1)
        def aggregate(x):
            return torch.cat((x, adjacency @ x), dim=-1)
        hidden = self.first(aggregate(alerts)).relu()
        return self.second(aggregate(hidden)).squeeze(-1)


def simulate(count, nodes, seed):
    rng = torch.Generator().manual_seed(seed)
    edges = (torch.rand(count, nodes, nodes, generator=rng) < 0.18).float()
    edges.diagonal(dim1=1, dim2=2).zero_()
    alerts = (torch.rand(count, nodes, 1, generator=rng) < 0.15).float()
    direct = edges @ alerts
    target = (alerts + direct + edges @ direct > 0).float().squeeze(-1)
    return edges, alerts, target


def fit():
    torch.manual_seed(42)
    model = DependencyGNN()
    optimizer = torch.optim.Adam(model.parameters(), lr=0.03)
    edges, alerts, target = simulate(256, 8, 7)
    for _ in range(150):
        optimizer.zero_grad()
        loss = nn.functional.binary_cross_entropy_with_logits(model(edges, alerts), target)
        loss.backward()
        optimizer.step()
    return model.eval()


@torch.no_grad()
def analyze(model, state, dependencies):
    services = sorted({event["service"] for event in state["events"]})
    index = {name: i for i, name in enumerate(services)}
    if len(index) > 256 or not isinstance(dependencies, dict):
        raise ValueError("Provide a caller-to-dependencies object for up to 256 services")
    edges = torch.zeros(len(index), len(index))
    for caller, targets in dependencies.items():
        if caller not in index or not isinstance(targets, list):
            raise ValueError("Expected a known caller and a list of dependencies")
        for target in targets:
            if not isinstance(target, str) or target not in index or caller == target:
                raise ValueError("Dependencies must be distinct services in this case")
            edges[index[caller], index[target]] = 1
    flagged = set(state["timeline"])
    lines = {name: [] for name in services}
    for event in state["events"]:
        if event["id"] in flagged:
            lines[event["service"]].append(event["id"])
    alerts = torch.tensor([[float(bool(lines[name]))] for name in services])
    scores = model(edges, alerts).sigmoid().tolist()
    return {"case": state["id"], "alert_lines": lines, "assumed_dependencies": dependencies,
            "simulated_exposure_scores": dict(zip(services, scores)),
            "limits": "Synthetic two-hop exposure model. No causal inference or corrective action."}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=Path("incidentroom.sqlite3"))
    parser.add_argument("case", nargs="?")
    parser.add_argument("dependencies", type=Path, nargs="?")
    args = parser.parse_args()
    torch.set_num_threads(1)
    model = fit()
    if args.case is None:
        edges, alerts, target = simulate(64, 8, 8)
        prediction = model(edges, alerts) > 0
        print(json.dumps({"synthetic_nodes": target.numel(),
                          "errors": int((prediction != target).sum()),
                          "alerts_only_errors": int((alerts.squeeze(-1) != target).sum())}))
    elif args.dependencies is None:
        parser.error("Provide the dependency JSON file after the case ID")
    else:
        try:
            with closing(sqlite3.connect(args.db.resolve().as_uri() + "?mode=ro", uri=True)) as db:
                state = load(db, args.case)
            print(json.dumps(analyze(model, state, json.loads(args.dependencies.read_text(encoding="utf-8-sig"))), indent=2))
        except (ValueError, sqlite3.Error, OSError) as exc:
            parser.error(str(exc))
