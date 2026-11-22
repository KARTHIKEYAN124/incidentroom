# IncidentRoom

IncidentRoom is an offline investigation workspace in development for students and junior operations analysts. It is designed to turn system logs into incident reports whose observations link to exact source lines.

See the [project proposal and architecture](docs/proposal.md), [dated progress log](PROGRESS.md), and [prioritized backlog](docs/backlog.md).

## Local baseline

Requires Python 3.10 or later. No package installation or API key is required.

```sh
python -m incidentroom.baseline examples/demo.log
python -m unittest discover -s tests -v
```

The demo should flag `blk_1` at lines 2 and 3 and leave `blk_2` unflagged. The parser uses HDFS-style severity fields and block IDs. It reports original line numbers for alerts, leaves the source file intact, and skips lines without a recognized header or block ID. Timestamp normalization and import diagnostics are pending.

## Evaluation and releases

The baseline demo uses original synthetic data and costs USD 0 in external API calls. Held-out HDFS evaluation and incident report review are tracked in the backlog. The workspace, evidence review and evaluation report are planned deliverables.

Keep source datasets and private case exports in ignored local directories. See the proposal for dataset terms, cost assumptions and limits.
