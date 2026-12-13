"""Optional CPU experiment. Run with python -m incidentroom.neural data/HDFS_v1.zip."""

import argparse
from collections import Counter
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np

from incidentroom.evaluate import collect, metrics, read_sample


def features(events):
    tokens = ["<start>", *(severity + " " + template for _, severity, template in events), "<end>"]
    return Counter(zip(tokens, tokens[1:]))


def predict(train, labels, test):
    """Fit a 16/8-unit tanh network using full-batch binary cross-entropy."""
    vocab = sorted(set().union(*train))
    def matrix(rows):
        return np.log1p([[row.get(key, 0) for key in vocab] for row in rows])

    x = matrix(train)
    rng = np.random.default_rng(42)
    widths = [len(vocab), 16, 8, 1]
    weights = [rng.normal(0, a ** -0.5, (a, b)) for a, b in zip(widths, widths[1:])]
    biases = [np.zeros(b) for b in widths[1:]]

    def forward(data):
        first = np.tanh(data @ weights[0] + biases[0])
        second = np.tanh(first @ weights[1] + biases[1])
        prob = 1 / (1 + np.exp(-(second @ weights[2] + biases[2])))
        return [data, first, second, prob]

    for _ in range(500):
        layers = forward(x)
        delta = (layers[-1] - np.array(labels)[:, None]) / len(x)
        for i in (2, 1, 0):
            gradient = layers[i].T @ delta
            bias_gradient = delta.sum(axis=0)
            if i:
                delta = (delta @ weights[i].T) * (1 - layers[i] ** 2)
            weights[i] -= 0.1 * gradient
            biases[i] -= 0.1 * bias_gradient
    return forward(matrix(test))[-1].ravel().tolist()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    with ZipFile(args.archive) as archive:
        selected = read_sample(archive)
        traces = collect(archive, selected)
    train = [key for key, (_, split) in selected.items() if split == "development"]
    test = [key for key, (_, split) in selected.items() if split == "held-out"]
    scores = predict([features(traces[k]) for k in train], [selected[k][0] for k in train],
                     [features(traces[k]) for k in test])
    results = [(selected[k][0], score >= 0.5) for k, score in zip(test, scores)]
    print(json.dumps({"metrics": metrics(results), "scores": dict(zip(test, scores)),
                      "errors": [k for k, (a, b) in zip(test, results) if a != b]}, indent=2))


if __name__ == "__main__":
    main()
