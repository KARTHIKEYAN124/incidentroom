# IncidentRoom

IncidentRoom is an offline command-line investigation workspace for students and junior operations analysts. Import a bounded log collection, investigate a flagged event, review its hypotheses and export a JSON report with exact source references.

See the [project proposal and architecture](docs/proposal.md), [dated progress log](PROGRESS.md), and [prioritized backlog](docs/backlog.md).

## Local baseline

Requires Python 3.10 or later. No package installation or API key is required.

```sh
python -m incidentroom.baseline examples/demo.log
python -m unittest discover -s tests -v
```

The demo should flag `blk_1` at lines 2 and 3 and leave `blk_2` unflagged. The parser uses HDFS-style severity fields and block IDs. It reports original line numbers for alerts, leaves the source file intact, and skips lines without a recognized header or block ID. The workspace below handles timestamp normalization and malformed-line diagnostics.

## Demonstrate an incident

The workspace expects UTF-8 lines in the form `ISO-8601-with-offset SERVICE INFO|WARN|ERROR MESSAGE`. Use the case ID printed by the import in place of `CASE_ID` in the remaining commands.

```sh
python -m incidentroom.workspace import examples/incident.log --end 2026-11-22T10:10:00+01:00
python -m incidentroom.workspace show CASE_ID
python -m incidentroom.workspace investigate CASE_ID 2
python -m incidentroom.workspace review CASE_ID reject "Check for a recovery event" --evidence 2
python -m incidentroom.workspace review CASE_ID accept "Keep the causes open" --evidence 7
python -m incidentroom.workspace export CASE_ID
python -m incidentroom.workspace dashboard
```

The report should include source lines 2 and 7, the objection and both revisions. The database persists locally between commands. Pass `--db PATH` before the subcommand to use a different database. An import can handle up to 10 MiB and 50,000 lines. See `--help` for commands and options.

Use `--hypothesis transient` on a review to target a particular hypothesis. Use `--config workspace.example.json` before the subcommand to load the sample configuration. Import a bounded HDFS text file with `--hdfs-offset=+00:00` if UTC is your documented assumption. The investigation groups HDFS events by block ID where available. Original timestamp text and bytes remain available alongside normalized timestamps.

Each case has a budget of 12 searches and each search returns up to 25 candidates. Reviews and exports stay available after that limit. The local OS account controls access to all cases in its database. Keep the database in a user-private directory. New POSIX databases request owner-only access and Windows inherits the directory permissions. Shared per-user case access remains on the roadmap.

For distributed logs, include `trace_id=<32 hex digits>` in the message. An anchor with a valid nonzero trace ID limits the primary search to that trace across services. Missing or different IDs can still appear in the neighbor search. The parser supports this text field only. Recovery signals require a later same-service INFO event. Instruction filtering is heuristic. Treat all exported source text as untrusted data.

## Evaluation and limits

On 40 held-out HDFS blocks the severity baseline achieved 0.667 F1. The experimental transition scorer achieved 0.727 F1 with more false positives. The optional two-hidden-layer neural classifier scored 0.800 F1, missing four anomalies and flagging four normal blocks. See the [evaluation report](docs/evaluation.md) for counts and replay instructions. The operational workspace runs separate deterministic rules and needs no network or API credentials. External API spend is USD 0.

The CLI uses a single local user and its own workspace input format. Its hypotheses are templates, and it cannot verify causality. Across 15 authored regression cases, citation precision was 81.6% for one pass and 100% for specialized retrieval. All 30 specialized causal proposals remain unverified. Independent evidence review and usability validation follow the [review protocol](docs/review.md).

## Deep learning and review tools

See [CPU experiments, installation and results](docs/deep.md) for masked log modeling, an LSTM autoencoder, a transformer classifier, contrastive retrieval, event attribution and the service dependency GNN. The contrastive vote achieved 0.850 F1 on the reused 40-block holdout. The graph is a synthetic exposure demonstration. Neither changes live triage.

Run a private timed session with `python -m incidentroom.human_review data/analyst.csv`. The [review guide](docs/review.md) covers independent adjudication, scoring and usability sessions.

## Roadmap

Complete the independent review and final evaluation for v1.0. Future work includes a chronological benchmark, a citation-checked report generator that abstains on insufficient evidence, and authentication and case permissions for shared use.

Keep source datasets and private case exports in ignored local directories. See the proposal for dataset terms, cost assumptions and limits.
