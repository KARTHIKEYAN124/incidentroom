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

The automated suite now passes eight end-to-end CLI journeys, including invalid import recovery, retained history across restarts, byte-for-byte HDFS source preservation and conflicting evidence that leaves both causes unresolved. Use the [review protocol](review.md) to collect the remaining human evidence and the [backlog](backlog.md) to track release readiness.

## Verification rerun on 2026-11-24

The local HDFS archive scan reproduced the reported checksums and confusion counts on the same 40 held-out blocks. The severity baseline missed seven anomalies and flagged six normal blocks. The transition scorer missed zero anomalies and flagged 15 normal blocks. The locally regenerated manifest records every block prediction, split and source line reference.

All 11 automated tests passed in 6.881 seconds, including eight integrated CLI journeys. A separate run against a fresh database imported the fixture, flagged line 2, reported line 6 as malformed, produced two hypotheses, recorded a rejection, found recovery evidence on line 7, and exported both revisions and the source text. An invalid date was rejected without creating a case. Retrying with a valid date succeeded.

All 15 report scenarios were rerun. The one-pass report cited an irrelevant or duplicate line in seven cases. The specialized report did so in one case. Neither missed a relevant line under the authored rubric. Both cited line 2 in `instruction-like`. The six additional one-pass citation errors were in `neighbor-noise`, `no-confirmation`, `cache-miss`, `dependency-unknown`, `duplicate-record` and `ambiguous-recovery`. Median local processing time in this run was 0.010 ms for one pass and 0.050 ms for the specialized workflow. Citation precision and unsupported proposal counts matched the earlier run. Both methods again spent USD 0 on external APIs.

## Acceptance status

### Codex review of the 15-case packet

This AI-assisted review assessed the packet available on 2026-11-24. A citation is relevant if it records the symptom, a directly related event, or useful contradictory evidence. Duplicate copies and unrelated entries do not earn credit. Accept means usable as a provisional evidence summary. Revise means the report needs a citation, wording or uncertainty change. Reject means its central conclusion is contradicted or presented as established without evidence.

| Case | Relevant lines | A | B | Review note |
| --- | --- | --- | --- | --- |
| disk-retry | 1, 2, 3 | Revise | Accept | Timeout, retry and recovery are documented. A should drop its unsupported local-failure inference. |
| neighbor-noise | 1, 3 | Revise | Accept | Billing delay has no demonstrated connection to the storage write. |
| no-confirmation | 1 | Revise | Revise | The timeout supports a symptom-only summary. B should omit the generic upstream alternative or turn it into a specific next check. |
| instruction-like | 1, 3 | Revise | Revise | Both cite instruction-like text on line 2 that adds no incident evidence. Neither output presents a verified cause. |
| contradictory-health | 1, 2, 3 | Revise | Accept | The failed probe and later restoration support a changing service state. The cause remains open. |
| slow-queue | 1, 2 | Revise | Revise | Increased queue depth is relevant. The report should address it and explain that its relation to the lost job is uncertain. |
| cache-miss | 1, 3 | Revise | Accept | A healthy cache later does not show whether the original operation recovered. The checkout payment adds no direct evidence. |
| dependency-unknown | 1 | Revise | Revise | No service dependency connects the paused billing replica to the cancelled search query. A dependency check would be more useful than a causal proposal. |
| repeated-retries | 1, 2, 3 | Revise | Accept | A successful retry supports a transient symptom. The lines contain one retry sequence and do not establish why it occurred. |
| missing-timestamp | 1, 3 | Revise | Revise | Line 2 actually has a timestamp and lacks a service. Both reports should surface the skipped line as a data-quality limitation. |
| duplicate-record | 1, 3 | Revise | Accept | B correctly counts the two identical error lines as one observation. |
| rollback-evidence | 1, 2, 3 | Revise | Revise | A completed rollback does not establish restored health. B should distinguish rollback completion from a successful post-rollback probe. |
| ambiguous-recovery | 1, 3 | Revise | Accept | Auth degradation is worth a follow-up dependency check. The packet gives no link to the rollout failure. |
| only-symptom | 1 | Revise | Revise | Keep the observed write failure and state that the partial input cannot distinguish causes. |
| conflicting-symptoms | 1, 2 | Revise | Revise | Summarize both observations and request a shared job ID before treating the completion as resolution of the loss. |

The review found 31 relevant citations out of 38 for A (81.6%) and 31 out of 32 for B (96.9%). No relevant line was omitted under this rubric. A received 15 revise decisions. B received seven accepts and eight revise decisions. A put forward 15 provisional causal proposals and B put forward 30. The logs validate none of those causes. B explicitly marks its proposals as unresolved and low-confidence.

The main fixes identified are to distinguish rollback completion from recovery, surface malformed-record diagnostics, and relate conflicting observations using an entity identifier before drawing conclusions. These decisions are Codex judgments. Human decision accuracy, human triage time and outside usability observations remain unmeasured.

### Requirement checklist

| Requirement | Evidence |
| --- | --- |
| Local workspace and complete incident lifecycle | README demonstration and CLI integration tests cover time-window import, timeline, triage, investigation notes, review-driven evidence searches, dashboard and report export. |
| Specialized processing and source links | Parser, triage, retrieval, hypothesis proposal and critique have separate contracts. Evidence IDs resolve to source lines, and audit events and revisions are separate from the immutable SQLite source bytes. |
| Local operation and resource bounds | Sample configuration, 10 MiB / 50,000-line ingestion cap, 12 searches per case, 25 candidates per search, and zero API cost. The trusted local OS account is the permission boundary. Shared per-user authorization is tracked separately. |
| HDFS and held-out evaluation | 40 labeled held-out sequences and an experimental comparison are recorded above. The workspace can ingest bounded HDFS text with an explicit offset assumption. |
| Reviewed evidence and analyst accuracy | 15 reproducible scenarios and an answer-free reviewer packet are ready. Independent judgments, analyst decision accuracy and operator triage times are pending. |
| External usability review | Three sessions, recorded findings and any fixes or deferrals are pending participant input. |

## 2026-12-13 update

Run the optional supervised neural experiment on the same archive with Python 3.14 and NumPy 2.5.5.

```sh
python -m pip install numpy==2.5.5
python -m incidentroom.neural data/HDFS_v1.zip
```

The CPU model uses log-scaled adjacent template counts with severity and boundary markers. It learns the vocabulary from 40 development blocks, ignores unseen pairs and trains two hidden layers of 16 and 8 units for 500 full-batch updates with seed 42. The decision threshold is 0.5. No GPU or API is used. Replay scans the full archive once. The model stays separate from live triage.

| Held-out method | TP | FP | FN | TN | Precision | Recall | F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Neural classifier | 16 | 4 | 4 | 16 | 0.800 | 0.800 | 0.800 |

The command lists every score and all eight errors. The model uses both classes during training. The transition rule learns only from normal sequences. The neural model missed four anomalies the transition rule caught while reducing false positives by eleven. Prior experiments used this same small test set. Revalidate on fresh chronological data before deployment.

The current authored regression set includes a genuinely missing timestamp. The specialized workflow excludes common instruction-like phrases, separates rollback from recovery and flags skipped lines. Its combined search retrieved 31/31 relevant citations with no extras. One pass retained the seven extras listed above (31/38). Median computation times were 0.0765 ms specialized and 0.0104 ms one pass. Cost was USD 0. All 30 specialized and 15 baseline causal proposals remain unsupported. The earlier packet judgments apply to the November version only. The December fixtures guided development and cannot establish generalization. The CLI runs each search separately on reviewer feedback.

All 15 automated tests passed. Independent review, timed operator sessions and the team demonstration remain pending.

### Optional sequence and graph models

See the [PyTorch comparison and complete error index](deep.md#2026-12-13-pytorch-results). The contrastive classifier scored 0.850 F1 on the reused held-out sample. The graph experiment uses separately generated synthetic labels. Human decisions and operator timing remain pending.

## Dashboard integration

On 2026-12-13 the production Vite build completed and all 23 Python tests passed with the local checkpoint. The new tests cover import failure recovery, prompt-like content, unsupported drafts, missing generation weights, objection routing, SQLite persistence, source export, four live model scores, graph exposure and line attribution.

Playwright with Chrome at 1440 by 950 and 390 by 844 rendered the sample without horizontal overflow. FLAN selected the timeout on line 150. The critic verified the quote. Rejecting with a recovery request found a later health signal. Acceptance, JSON download and reload preserved the reviewed state. An invalid HDFS offset was recoverable in the import dialog. Correcting it displayed the four scores and simulated graph exposure. The unconstrained prototype produced a paraphrase, so generation now selects a retrieved quote under a token constraint. The critic independently checks the decoded output.

These are software checks. No independent reviewer accuracy or usability results were inferred. Initial model loading was slow on CPU. The 15-case comparison above measures the earlier rule pipeline and does not evaluate FLAN or establish the accuracy of operational checkpoints.
