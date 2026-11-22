# Evaluation

## LogHub HDFS_v1 anomaly benchmark

Download the academic dataset to `data/HDFS_v1.zip` from the publisher. The archive and generated source-line manifest stay local. [LogHub download and terms](https://zenodo.org/records/8196385)

```sh
python -m incidentroom.evaluate data/HDFS_v1.zip
```

Run on 2026-11-22 with Python 3.14 on Windows. The archive MD5 matched the publisher, and its SHA-256 was `04f919f2185821f23f045dca611a7586429bdabc601bd7b43f30005f8e289b01`. The fixed seed `incidentroom-2026-11-22` ranks IDs by SHA-256 within each label. The 40 development and 40 held-out sequences have disjoint block IDs, with 20 anomaly and 20 normal blocks in each. The manifest records each prediction, label, split and exact source line numbers. Sampling is by block ID and class, so this balanced sample cannot estimate operational false-alert rates. It does not provide a chronological holdout.

| Detector | TP | FP | FN | TN | Precision | Recall | F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| WARN or ERROR | 13 | 6 | 7 | 14 | 0.684 | 0.650 | 0.667 |
| Severity or unseen transition | 20 | 15 | 0 | 5 | 0.571 | 1.000 | 0.727 |

The transition detector learns adjacent message templates from development normal blocks. It found seven additional anomalies while flagging nine additional normal blocks. Improve template normalization and test on a chronological sample before adopting it as the default. There were zero API calls and USD 0 external API cost in both runs. The timestamps in the archive were used only as header fields. Sequence order follows source line order.

## Preliminary report comparison

```sh
python -m incidentroom.report_evaluation
python -m unittest discover -s tests -v
```

The 15 original synthetic scenarios have authored evidence keys. The runner emits missing and extra citations for each method and case. Both methods see the same parsed fixture. The one-pass baseline submits neighboring lines and a provisional explanation. The specialized workflow searches service activity and recovery separately, then reviews their combined evidence. The comparison runs locally without a model API.

| Method | Relevant / submitted citations | Unsupported proposed causes | Median local processing time | External API cost per case |
| --- | ---: | ---: | ---: | ---: |
| One pass | 31 / 38 (81.6%) | 15 | 0.006 ms | USD 0 |
| Specialized | 31 / 32 (96.9%) | 30 | 0.032 ms | USD 0 |

Both retrieved every relevant line in this set. The specialized workflow still cited an instruction-like message because it matched the service and time window. The message stayed inert. The unsupported count includes every causal proposal in this set because the fixtures establish no causes. The specialized report exposes two explicitly unresolved alternatives per case, so it produces more unsupported proposals. Local timing excludes operator interaction, CLI startup and database access. Independent evidence judgments, analyst decision accuracy and timed analyst triage still need reviewer data.

The automated suite passed six end-to-end CLI journeys, including invalid import recovery and retained history across restarts. Use the [review protocol](review.md) to collect the remaining human evidence and the [backlog](backlog.md) to track release readiness.
