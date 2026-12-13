# Independent review and final demonstration

## Evidence review

Assign the 15 cases to a reviewer independent of the fixture author. Generate a packet with exact line numbers and neutral report labels. Save it locally and share it with the reviewer.

```sh
python -m incidentroom.report_evaluation --review-pack
```

Have the reviewer mark relevant source lines, unsupported causal claims, reasons for accepting or rejecting each report, and elapsed time. Compare the judgments to the authored evidence key in `examples/evidence-scenarios.csv` after collecting them. Record disagreements per case and finalize the rubric before re-scoring. Report decision accuracy as expected decisions matched divided by decisions reviewed, including the denominator and unresolved disagreements.

| Scenario | Reviewer | Relevant lines | Unsupported proposals | Decision and reason | Seconds |
| --- | --- | --- | --- | --- | --- |
| Pending review | | | | | |

## Usability sessions

Recruit three people outside the team where practical. Ask each to start from the README and import the demo, find and explain the flagged source line, reject the initial hypothesis, find the new recovery line and export the report. Ask them to try an invalid timestamp or oversized import and recover. Observe without coaching until they request help. Measure task completion and triage time, then ask which command or output was hardest to interpret.

| Participant ID | Journey | Outcome and time | Difficulty | Reproduction | Fix, issue or reason to defer |
| --- | --- | --- | --- | --- | --- |
| Pending sessions | | | | | |

Record findings without personal information. Reproduce critical defects and link at least one improvement or record why a change was deferred.

## Team walkthrough

Each of the three team members should demonstrate the entire workflow from dataset access and parsing through triage, review, revision and export. Each should explain the anomaly metrics, evidence precision trade-off, unsupported hypotheses, local API cost and what the system can infer about causality. Link actual authored commits and review work in PROGRESS.md. Record the presenters and demonstration link or date in the final evaluation entry.

## Score the December packet

Use the current packet and two copies of [the blank CSV](../examples/review-template.csv). Have the analyst and independent adjudicator work separately. Use space-separated line numbers in relevant, an integer count in unsupported, accept/revise/reject in decision, positive elapsed seconds and a quoted reason if it contains commas. Resolve rubric disputes before scoring. Save both files under ignored data/ and keep reviewer identities private.

```sh
python -m incidentroom.score_reviews data/adjudicated.csv data/analyst.csv
```

Each file must cover all 30 reports once. The output separates A and B, measures analyst decisions against adjudication, lists disagreements and calculates citation precision against the adjudicated lines. Review duration measures report assessment only. Time the full CLI journey separately.
