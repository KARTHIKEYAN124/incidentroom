"""Train once, then score real case blocks without using their labels."""
import argparse
import re
from functools import lru_cache
from pathlib import Path
from zipfile import ZipFile

import torch
from incidentroom import deep, graph

CHECKPOINT = Path("data/models.pt")


def prepare(traces, selected):
    torch.set_num_threads(1)
    ids = [k for k, (_, split) in selected.items() if split == "development"]
    vocab = sorted({(s, t) for k in ids for _, s, t in traces[k]})
    x, size = deep.encode(traces, ids, len(ids))
    y = torch.tensor([int(selected[k][0]) for k in ids])
    bundle = dict(ids=ids, vocab=vocab, x=x, y=y, weights={}, cutoffs={})
    for name in ("logbert", "lstm", "transformer", "contrastive"):
        model = deep.train(name, x, y, size)
        bundle["weights"][name] = model.state_dict()
        bundle["cutoffs"][name] = (float(deep.scores(name, model, x[y == 0], x, y).quantile(.95))
                                   if name in ("logbert", "lstm") else .5)
    CHECKPOINT.parent.mkdir(exist_ok=True)
    torch.save(bundle, CHECKPOINT)


@lru_cache(maxsize=1)
def load_models():
    torch.set_num_threads(1)
    bundle = torch.load(CHECKPOINT, weights_only=True, map_location="cpu")
    size = len(bundle["vocab"]) + 3
    models = {}
    for kind, weights in bundle["weights"].items():
        model = deep.Autoencoder(size) if kind == "lstm" else deep.Encoder(
            size, bundle["x"].size(1), {"logbert": size, "transformer": 2, "contrastive": 12}[kind])
        model.load_state_dict(weights)
        models[kind] = model.eval()
    return bundle, models


@torch.no_grad()
def score_block(events):
    bundle, models = load_models()
    x, y = bundle["x"], bundle["y"]
    lookup = {(s, t.rstrip("\r")): i for i, (s, t) in enumerate(bundle["vocab"], 3)}
    width = x.size(1)
    inputs = [lookup.get((e["severity"], re.sub(r"\d+", "#", e["message"].rstrip("\r"))), deep.UNKNOWN)
              for e in events[:width]]
    if not inputs or all(t == deep.UNKNOWN for t in inputs):
        return {"abstained": "No recognized HDFS templates"}
    row = torch.tensor([inputs + [deep.PAD] * (width - len(inputs))])
    result = {"source_ids": [e["id"] for e in events[:width]], "omitted": max(0, len(events)-width),
              "unknown": inputs.count(deep.UNKNOWN), "scores": {}}
    for name, model in models.items():
        score = float(deep.scores(name, model, row, x, y)[0])
        cutoff = bundle["cutoffs"][name]
        result["scores"][name] = dict(score=score, cutoff=cutoff, alert=score > cutoff)
    model = models["contrastive"]
    sim = deep.F.normalize(model(row)) @ deep.F.normalize(model(x)).T
    result["neighbors"] = [bundle["ids"][i] for i in sim[0].topk(3).indices.tolist()]
    result["attribution"] = deep.explain(models["transformer"], row[0],
                                         [(i,) for i in result["source_ids"]])
    return result


def enrich(state, dependencies=None):
    if state.get("hdfs_offset") and CHECKPOINT.exists():
        groups = {}
        for event in sorted(state["events"], key=lambda e: e["id"]):
            for block in event["blocks"]:
                if block in groups or len(groups) < 16:
                    groups.setdefault(block, []).append(event)
        state["blocks"] = {key: score_block(events) for key, events in groups.items()}
        timeline = set(state["timeline"])
        for block in state["blocks"].values():
            if block.get("scores", {}).get("contrastive", {}).get("alert"):
                timeline.add(block["source_ids"][0])
        state["timeline"] = [e["id"] for e in state["events"] if e["id"] in timeline]
    if dependencies:
        torch.set_num_threads(1)
        state["graph"] = graph.analyze(graph.fit(), state, dependencies)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    with ZipFile(args.archive) as source:
        selected = deep.read_sample(source)
        prepare(deep.collect(source, selected), selected)
