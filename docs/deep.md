# CPU deep learning experiments

The normal workspace has no PyTorch dependency. The experiments were developed with Python 3.12 and PyTorch 2.8.0 CPU. Allow several GB of disk for the environment and package cache. Use a separate environment from the original NumPy benchmark.

```powershell
uv venv --python 3.12 .venv
uv pip install --index-url https://download.pytorch.org/whl/cpu torch==2.8.0
uv pip install -r requirements-deep.txt
.venv\Scripts\python -m unittest discover -s tests -v
.venv\Scripts\python -m incidentroom.deep data/HDFS_v1.zip
.venv\Scripts\python -m incidentroom.graph
```

Obtain the original archive following [the dataset instructions](evaluation.md). Keep it local. Each benchmark run starts from scratch and writes per-block scores, alert flags, ground truth, thresholds, nearest neighbors and line attributions to ignored data/deep.json. Use --output with a fresh path to keep earlier runs. Training uses one CPU thread and no API. These are experimental scores and leave the workspace triage policy unchanged.

## Sequence models

The [runner](../incidentroom/deep.py) reuses the 40 development and 40 held-out HDFS blocks. It encodes severity and normalized template pairs in source order. The vocabulary uses development data only, including anomalous development templates. Sequence padding uses the maximum observed length across the benchmark. Each model trains for 60 full-batch AdamW updates at 0.004 with seed 42. Every comparison uses the same split. The evaluation set has been reused, so a new chronological holdout is needed before deployment.

* **LogBERT-style detector** uses a two-layer bidirectional transformer with four attention heads, learned positions and width 24. It learns randomly masked events on normal blocks with a penalty for dispersion of normal block embeddings. At inference each event is hidden in turn. Its score is mean negative log likelihood. This compact adaptation uses batch variance and mean loss in place of the original implementation's full training and decision procedure.
* **LSTM autoencoder** compresses each normal sequence to 12 hidden values, then reconstructs its tokens with a separate recurrent decoder. Mean reconstruction cross-entropy measures novelty. Both normal-only objectives use the 95th percentile of training-normal scores. Twenty normal blocks give an unstable threshold.
* **Supervised transformer** pools contextual event vectors and predicts a binary label. Alert when the anomaly score exceeds 0.5.
* **Contrastive retrieval** learns 12-dimensional representations using supervised contrastive loss with temperature 0.15. Three nearest development blocks vote by cosine similarity. Sharing an anomaly label is a coarse training signal for similarity. It does not show two incidents have the same cause.
* **Explainability** hides one source event at a time from the supervised transformer while retaining the other positions. The three largest absolute score changes point to original HDFS line numbers. Positive score_drop means hiding that event lowered the alert score. Negative values identify counterevidence. Occlusion measures model sensitivity and cannot establish causation.

## Service graph

Use the case ID returned by the import in the README.

```powershell
.venv\Scripts\python -m incidentroom.graph CASE_ID examples/dependencies.json
```

The [graph command](../incidentroom/graph.py) opens SQLite read-only and uses case timeline alerts as node inputs. The example assumes billing calls storage. Replace the JSON with an analyst-supplied caller-to-dependencies mapping for your case. Only observed services are allowed. Unknown dependencies and self-links are rejected. The command returns alert source IDs, the assumed graph and simulated exposure scores.

HDFS block labels cannot validate microservice propagation. The two-layer graph network learns a synthetic target indicating whether the service or one of its dependencies within two hops is flagged. It aggregates mean neighbor features, trains on 256 generated eight-node graphs and tests on 64 separately generated graphs. The generator assumes independent directed edges and independent initial alerts. Exact graph traversal would solve this synthetic rule directly. Scores are illustrative and uncalibrated. No topology discovery, service changes or production impact prediction is performed.

## 2026-12-13 PyTorch results

| Method | TP | FP | FN | TN | Precision | Recall | F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| LogBERT-style | 16 | 7 | 4 | 13 | 0.696 | 0.800 | 0.744 |
| LSTM autoencoder | 11 | 3 | 9 | 17 | 0.786 | 0.550 | 0.647 |
| Transformer encoder | 16 | 4 | 4 | 16 | 0.800 | 0.800 | 0.800 |
| Contrastive three-neighbor vote | 17 | 3 | 3 | 17 | 0.850 | 0.850 | 0.850 |

The contrastive vote made two fewer errors than the existing neural classifier. That margin is small on 40 blocks. The LSTM missed nine anomalies, more than the severity baseline. These models detect unusual sequences. They cannot establish root cause.

On the synthetic graph test, the GNN missed or falsely flagged 1 of 512 nodes. Using only initial alerts made 144 errors. This measures agreement with the simulated propagation rule. In a separate CLI smoke test the graph read a fresh imported case and identified storage line 2 as the alert input. All 18 automated tests passed in the optional environment.

### Error index

These one-based positions follow the held-out ordering in data/deep.json and the original evaluation manifest. The local JSON contains every corresponding block ID and score.

* **logbert** missed positions 22, 23, 26, 27. False alerts occurred at 3, 9, 10, 15, 16, 17, 18.
* **lstm** missed positions 22, 23, 25, 26, 27, 28, 29, 36, 37. False alerts occurred at 3, 12, 15.
* **transformer** missed positions 25, 30, 32, 34. False alerts occurred at 14, 15, 16, 18.
* **contrastive** missed positions 25, 30, 32. False alerts occurred at 14, 15, 18.
