"""Small CPU models for the fixed LogHub block benchmark."""
import argparse
import json
from pathlib import Path
from zipfile import ZipFile

import torch
from torch import nn
import torch.nn.functional as F

from incidentroom.evaluate import collect, read_sample, metrics

PAD, UNKNOWN, MASK = 0, 1, 2
WIDTH = 24


class Encoder(nn.Module):
    def __init__(self, size, length, outputs):
        super().__init__()
        self.token = nn.Embedding(size, WIDTH, padding_idx=PAD)
        self.position = nn.Embedding(length, WIDTH)
        layer = nn.TransformerEncoderLayer(WIDTH, 4, 48, dropout=0.1, batch_first=True)
        self.layers = nn.TransformerEncoder(layer, 2, enable_nested_tensor=False)
        self.head = nn.Linear(WIDTH, outputs)

    def forward(self, x, masked=False, embed=False):
        h = self.token(x) + self.position(torch.arange(x.size(1)))
        h = self.layers(h, src_key_padding_mask=x.eq(PAD))
        if masked:
            return self.head(h)
        mean = (h * x.ne(PAD).unsqueeze(-1)).sum(1) / x.ne(PAD).sum(1, keepdim=True)
        return mean if embed else self.head(mean)


class Autoencoder(nn.Module):
    def __init__(self, size):
        super().__init__()
        self.embedding = nn.Embedding(size, 16, padding_idx=PAD)
        self.encoder = nn.LSTM(16, 12, batch_first=True)
        self.decoder = nn.LSTM(12, 16, batch_first=True)
        self.output = nn.Linear(16, size)

    def forward(self, x):
        h, _ = self.encoder(self.embedding(x))
        code = h[torch.arange(len(x)), x.ne(PAD).sum(1) - 1]
        decoded, _ = self.decoder(code[:, None].expand(-1, x.size(1), -1))
        loss = F.cross_entropy(self.output(decoded).transpose(1, 2), x,
                               ignore_index=PAD, reduction="none")
        return loss.sum(1) / x.ne(PAD).sum(1)


def masked_loss(model, x, mask):
    logits = model(x.masked_fill(mask, MASK), masked=True)
    return F.cross_entropy(logits[mask], x[mask], reduction="none")


def contrastive(z, y):
    z = F.normalize(z)
    eye = torch.eye(len(y), dtype=torch.bool)
    positive = y[:, None].eq(y) & ~eye
    similarity = (z @ z.T / 0.15).masked_fill(eye, -1e9)
    return -(similarity.log_softmax(1) * positive).sum(1).div(positive.sum(1).clamp_min(1)).mean()


def train(kind, x, y, size, epochs=60):
    torch.manual_seed(42)
    normal = x[y == 0]
    model = Autoencoder(size) if kind == "lstm" else Encoder(
        size, x.size(1), {"logbert": size, "transformer": 2, "contrastive": 12}[kind])
    optimizer = torch.optim.AdamW(model.parameters(), lr=0.004)
    for _ in range(epochs):
        optimizer.zero_grad()
        if kind == "logbert":
            mask = (torch.rand(normal.shape) < 0.2) & normal.ne(PAD)
            if not mask.any():
                mask[0, 0] = True
            loss = masked_loss(model, normal, mask).mean()
            embeddings = model(normal, embed=True)
            loss = loss + 0.05 * embeddings.var(0, unbiased=False).mean()
        elif kind == "lstm":
            loss = model(normal).mean()
        elif kind == "transformer":
            loss = F.cross_entropy(model(x), y)
        else:
            loss = contrastive(model(x), y)
        loss.backward()
        optimizer.step()
    return model.eval()


@torch.no_grad()
def scores(kind, model, x, reference, labels):
    if kind == "logbert":
        rows, positions = x.nonzero(as_tuple=True)
        losses = []
        for batch, pos in zip(rows.split(128), positions.split(128)):
            mask = torch.zeros_like(x[batch], dtype=torch.bool)
            mask[torch.arange(len(batch)), pos] = True
            losses.append(masked_loss(model, x[batch], mask))
        return torch.zeros(len(x)).scatter_add_(0, rows, torch.cat(losses)) / x.ne(PAD).sum(1)
    if kind == "lstm":
        return model(x)
    if kind == "transformer":
        return model(x).softmax(1)[:, 1]
    similarity = F.normalize(model(x)) @ F.normalize(model(reference)).T
    return labels[similarity.topk(3).indices].float().mean(1)


def encode(traces, keys, n):
    tokens = [[(s, t) for _, s, t in traces[k]] for k in keys]
    vocab = {token: i for i, token in enumerate(sorted(set().union(*tokens[:n])), 3)}
    ids = [torch.tensor([vocab.get(token, UNKNOWN) for token in row]) for row in tokens]
    return nn.utils.rnn.pad_sequence(ids, batch_first=True), len(vocab) + 3


@torch.no_grad()
def explain(model, sequence, events):
    length = len(events)
    if length < 2:
        return []
    variants = sequence.repeat(length, 1)
    variants[torch.arange(length), torch.arange(length)] = PAD
    base = model(sequence[None]).softmax(1)[0, 1]
    changes = base - model(variants).softmax(1)[:, 1]
    return [{"line": events[i][0], "score_drop": float(changes[i])}
            for i in changes.abs().argsort(descending=True)[:3].tolist()]


def benchmark(selected, traces, epochs=60):
    train_ids, test_ids = [[k for k, (_, part) in selected.items() if part == split]
                           for split in ("development", "held-out")]
    n = len(train_ids)
    x, size = encode(traces, train_ids + test_ids, n)
    y = torch.tensor([int(selected[k][0]) for k in train_ids])
    result = {}
    for kind in ("logbert", "lstm", "transformer", "contrastive"):
        model = train(kind, x[:n], y, size, epochs)
        cutoff = 0.5
        if kind in ("logbert", "lstm"):
            cutoff = float(scores(kind, model, x[:n][y == 0], x[:n], y).quantile(0.95))
        values = scores(kind, model, x[n:], x[:n], y)
        cases = {}
        for key, row, score in zip(test_ids, x[n:], values.tolist()):
            case = {"actual": selected[key][0], "alert": score > cutoff, "score": score}
            if kind == "transformer":
                case["attribution"] = explain(model, row, traces[key])
            if kind == "contrastive":
                with torch.no_grad():
                    sim = F.normalize(model(row[None])) @ F.normalize(model(x[:n])).T
                case["neighbors"] = [train_ids[i] for i in sim[0].topk(3).indices.tolist()]
            cases[key] = case
        result[kind] = {"metrics": metrics((c["actual"], c["alert"]) for c in cases.values()),
                        "cutoff": cutoff, "cases": cases}
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--output", type=Path, default=Path("data/deep.json"))
    args = parser.parse_args()
    torch.set_num_threads(1)
    with ZipFile(args.archive) as source:
        selected = read_sample(source)
        traces = collect(source, selected)
    results = benchmark(selected, traces)
    args.output.parent.mkdir(exist_ok=True, parents=True)
    args.output.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(json.dumps({k: v["metrics"] for k, v in results.items()}, indent=2))
