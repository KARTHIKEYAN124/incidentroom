# Project progress

## 2026-11-22

- Codex, acting on Karthikeyan's request, created the private repository and pushed the [initial proposal](https://github.com/KARTHIKEYAN124/incidentroom/commit/67d70f4). No individual team implementation contributions have been recorded yet.
- Opened the [baseline](https://github.com/KARTHIKEYAN124/incidentroom/issues/1), [integration](https://github.com/KARTHIKEYAN124/incidentroom/issues/2), [evaluation](https://github.com/KARTHIKEYAN124/incidentroom/issues/3) and [shared workspace](https://github.com/KARTHIKEYAN124/incidentroom/issues/4) issues with acceptance criteria.
- Chose a CPU-only workflow and planned local extraction of HDFS sequences. Team assignments are provisional. Benchmark measurements, release evidence and external reviewer feedback are pending.
- Codex added the [severity baseline](https://github.com/KARTHIKEYAN124/incidentroom/commit/ed9d08a) for issue #1. The synthetic run flagged `blk_1` at lines 2 and 3 and left `blk_2` unflagged. Three automated tests passed, covering demo output, duplicate references, malformed headers and severity words inside message text. Reproducible dataset extraction and labeled scoring remain open.

- Codex implemented and ran the [HDFS benchmark](https://github.com/KARTHIKEYAN124/incidentroom/commit/76c80d6) for [#1](https://github.com/KARTHIKEYAN124/incidentroom/issues/1). Verified the publisher checksum and scored 40 held-out blocks. Baseline F1 was 0.667 and transition F1 was 0.727. Transition scoring increased false positives from six to 15. The original archive and generated manifest are kept local.

- Published [v0.1](https://github.com/KARTHIKEYAN124/incidentroom/releases/tag/v0.1) with the held-out results and benchmark replay command.
- Codex implemented the local CLI workspace for [#2](https://github.com/KARTHIKEYAN124/incidentroom/issues/2), including separate triage, retrieval and review steps, immutable source bytes in SQLite, review history and report export. Six repeatable CLI journeys passed alongside the three baseline checks. This includes oversized import recovery, duplicate suppression, time filtering and a rejected hypothesis that finds a previously uncited recovery line.

- Published [v0.2](https://github.com/KARTHIKEYAN124/incidentroom/releases/tag/v0.2) from [the integrated workspace commit](https://github.com/KARTHIKEYAN124/incidentroom/commit/6fa8436).
- Codex prepared 15 evidence scenarios and ran a [paired local comparison](https://github.com/KARTHIKEYAN124/incidentroom/commit/ede6f92) for [#3](https://github.com/KARTHIKEYAN124/incidentroom/issues/3). Specialized evidence precision was 96.9% versus 81.6% for one pass. It produced 30 unresolved unsupported proposals versus 15. Repeated review now searches neighboring services after the recovery search, and all nine tests passed. The review packet exports source lines and both reports without the authored answers. Independent reviewers, operator timings, usability findings and the three-person demonstration remain pending.

## 2026-11-24

- Codex audited the functional, non-functional and evaluation checklist for [#3](https://github.com/KARTHIKEYAN124/incidentroom/issues/3). Added bounded HDFS import with explicit offset, block correlation and byte-preserving storage, a sample local configuration, per-case search limits and hypothesis-specific review decisions.
- Verified 11 passing tests, including eight CLI journeys. New journeys check conflicting evidence and exact HDFS timestamps, block references and immutable bytes. Regenerated the 15-case reviewer packet. Human review, analyst timing and external usability sessions are still pending.
- Codex reviewed all 15 cases against their source lines for [#3](https://github.com/KARTHIKEYAN124/incidentroom/issues/3). The [case-by-case review](docs/evaluation.md#codex-review-of-the-15-case-packet) records seven accepts and eight revise decisions for the specialized report. It flags irrelevant cited text, a mislabeled malformed-record fixture and an unsupported recovery inference after rollback. This is AI-assisted evidence. The independent review, usability sessions and three-person walkthrough remain pending.

- Codex reran the [technical acceptance checks](docs/evaluation.md#verification-rerun-on-2026-11-24) for [#3](https://github.com/KARTHIKEYAN124/incidentroom/issues/3). All 11 tests passed, the standalone incident lifecycle and failed-import retry passed, and both the 40-block HDFS benchmark and 15-case report comparison reproduced the earlier scores. The evaluation lists every extra citation by case and the updated processing times.

## Weekly entry guide

Append a dated entry each active week. Include actual contributors, completed technical work, experiments and results, design changes, obstacles and fixes, with commit, issue or PR links. Record unmeasured results as pending.

## 2026-12-13

Codex added the [CPU benchmark](https://github.com/KARTHIKEYAN124/incidentroom/commit/22e9d20), corrected [trace and recovery handling](https://github.com/KARTHIKEYAN124/incidentroom/commit/b738612) and added [review scoring and tests](https://github.com/KARTHIKEYAN124/incidentroom/commit/77b7584) for [#3](https://github.com/KARTHIKEYAN124/incidentroom/issues/3). All 15 tests passed. Neural F1 reached 0.800 with four misses. Citation filtering removed the remaining authored false citation. Both hypotheses per case still lack causal confirmation. External sessions and team contributions require actual participant records.

### December 13 follow-up

Codex added the [resumable reviewer](https://github.com/KARTHIKEYAN124/incidentroom/commit/25d9bb5), [sequence experiments and attribution](https://github.com/KARTHIKEYAN124/incidentroom/commit/f5a768e) and [graph simulation and tests](https://github.com/KARTHIKEYAN124/incidentroom/commit/6af6304). Eighteen tests passed. The best observed F1 was 0.850. LSTM recall fell to 0.550. HDFS lacks service exposure labels, so the graph benchmark remains synthetic. No external participant results were available for issue #3.

### December 13 dashboard integration

Codex connected [local inference and retrieval](https://github.com/KARTHIKEYAN124/incidentroom/commit/b0a6b55) to the [React dashboard and SQLite API](https://github.com/KARTHIKEYAN124/incidentroom/commit/6ae835e). Constrained generation replaced unreliable free-form extraction. All 23 tests passed in the prepared environment. Chrome verified the sample lifecycle and invalid-offset recovery. Independent human review is still pending for issue #3.
