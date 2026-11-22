# IncidentRoom project proposal

**Proposed on 2026-11-22**

## Problem and users

Students and junior operations analysts need to investigate a fixed collection of system logs, separate symptoms from possible causes, and hand off a report that a reviewer can verify against the original lines. Misleading signals, duplicates and missing context can make a plausible explanation look stronger than the evidence warrants. The product is an offline incident workspace for simulated operations exercises.

## Functional requirements

- Import a bounded log collection with an optional time window and surface invalid records with actionable recovery instructions. Show an anomaly timeline and correlate events by service, timestamp and repeated pattern.
- Keep persistent incident records with status, linked events, notes, unresolved hypotheses and reviewer history. Let reviewers accept, reject or revise proposals and attach exact source lines.
- Run separate triage, evidence retrieval and hypothesis review modules. Rejection must record an objection and rerun retrieval using a different evidence criterion, such as recovery or cross-service counterevidence.
- Export an incident report with detected anomalies, source-linked observations, competing explanations, uncertainty and simulated next checks. Show case volume, reviewed false alerts and investigation history in a dashboard.

## Non-functional requirements

- Preserve original bytes, line numbers, event IDs, source timestamps and timezone metadata. Record explicitly supplied timezones for naive timestamps. Store notes and audit events separately from raw evidence.
- Treat log text as untrusted data. Escape it at display and export boundaries, enforce structured module outputs, and validate every evidence reference against the current case. Simulated recommendations remain text and have no execution capability.
- Target a local CPU-only installation. Start with a single local analyst and case-scoped reads and writes. Require authentication and per-case authorization before any shared deployment.
- Start with a 10 MiB and 50,000-line cap per interactive import, 25 evidence candidates per retrieval and a target of under five seconds for triage on the capped fixture. Record the reference machine and actual measurements.
- Use a reproducible startup, sample configuration without credentials, automated checks, recoverable import failures and persistent state after restart.

## Dataset access and licensing

Use HDFS_v1 from LogHub for academic evaluation. Its upstream listing identifies it as labeled and links the full corpus. Sample by labeled HDFS block ID, retain source-line mappings, and stream a local copy to extract selected sequences. Record archive checksum, split seed, sample manifest and timezone assumptions. Cite the LogHub paper and repository. LogHub describes academic/research availability and attribution for use or distribution. Keep raw or restricted data, credentials and case exports out of Git. Use original synthetic logs for demos and automated checks, and keep real logs local. Review the archive terms before distributing derived material. [LogHub dataset and terms](https://github.com/logpai/loghub#-license)

Block labels support anomaly scoring. Root-cause assessments require a separate human-reviewed evidence rubric.

## Architecture and contracts

```mermaid
flowchart LR
    A[Fixed log collection] --> I[Bounded importer]
    I --> R[(Immutable source and line index)]
    R --> T[Triage]
    T --> E[Evidence retrieval]
    R --> E
    E --> H[Hypothesis review]
    H --> C[(Case and audit store)]
    C --> U[Analyst workspace]
    U -->|Reviewer objection and new criterion| E
    U --> D[Dashboard and report export]
```

| Module | Input | Output |
| --- | --- | --- |
| Triage | Normalized events, sequence IDs and time bounds | Candidate sequence IDs, anomaly scores, trigger types and source references |
| Evidence retrieval | Case, candidate, search criteria and prior references | Ranked source references, search criteria used and counterevidence |
| Hypothesis review | Candidate, evidence and reviewer objection if any | Competing hypotheses, support and contradiction references, uncertainty and simulated checks |

## Baseline and evaluation

- Anomaly baseline flags a block if any event is WARN or ERROR. Compare against a lightweight sequence scorer using repeated event patterns and event order. Fix settings on a development split and report precision, recall, F1, confusion counts and errors on at least 40 held-out labeled sequences. Split by block ID and use chronological grouping where feasible. Report sampled class balance.
- Reporting baseline uses one pass to select evidence and draft a report from the same bounded candidate pool. Compare it to the specialized workflow across at least 15 hand-reviewed scenarios with a frozen rubric. Include misleading lines, contradictory evidence, duplicates, missing timestamps and logs that look like instructions.
- Measure evidence precision as relevant references divided by all submitted references. Separately report missing citations, unsupported hypotheses, reviewer decision accuracy, paired triage time and per-case API cost. Capture per-case failures and performance/cost trade-offs. Evaluate the predeclared scenarios even when results are unfavorable.
- Default to local deterministic modules at zero external API spend. If a later experiment uses a model, record provider, model, pricing date, input/output token counts and calls. Cap the experiment at three calls and an estimated USD 0.05 per case. Calculate cost as input and output token counts multiplied by their respective rates and stop before exceeding the budget.
- Recruit three outside reviewers where practical. Give each the same scripted tasks, record difficulties and completion times, reproduce critical defects, and link at least one fix or document the decision to defer.

## End-to-end acceptance journeys

| Journey | Reproducible input | Success criterion |
| --- | --- | --- |
| Import and triage | Fixed fixture with an incident and a separate normal window | Import with a time window, see the expected candidate on the timeline and open its exact source lines |
| Investigate | Fixture with a nearby but unrelated warning | Find the linked service events and display competing explanations with uncertainty and verifiable references |
| Reject and revise | Fixture with a misleading symptom and a later recovery signal | Persist the objection, change the retrieval criterion, surface a different relevant line and retain the original revision |
| Review and export | Case with conflicting or incomplete evidence | Record a decision, export a report with working evidence references and include remaining uncertainty and simulated checks |
| Recover from import failure | Oversized file followed by valid file containing a duplicate, missing timestamp and instruction-like text | Reject the oversized input without creating a partial case, then import successfully with recoverable diagnostics and inert log text |
| Resume and audit | Restart with a reviewed false alert and an open incident | Recover notes and status, and verify dashboard counts and decision history |

## Milestones and responsibilities

| Milestone | Release evidence | Proposed accountable role |
| --- | --- | --- |
| v0.1 | Reproducible parser, deterministic subset preparation, runnable anomaly baseline and feasibility results | Member 1, data preparation and baseline |
| v0.2 | Persistent workspace and integrated import, triage, review, revision and export demo | Member 2, investigation modules and audit trail. Member 3, workspace and integration |
| v1.0 | Five or more journey tests, held-out and human-reviewed evaluations, limitations, usability findings and final demo | Member 3, release integration and usability. Members 1 and 2, evaluation and report checks |

Team names and ownership need confirmation. Each member should author identifiable changes, cross-review another member's work, and explain the full data-to-report flow, evaluation and limitations in the final demonstration. Update PROGRESS.md during each active week with dated evidence and preserve prior entries. Publish each working milestone with a short changelog and a reproducible command.

## Risks and mitigations

| Risk | Mitigation |
| --- | --- |
| Dataset imbalance or leakage | Split entire blocks, freeze thresholds before held-out scoring and publish sample counts |
| Uncertain causality | Keep competing explanations and contradictory evidence visible and separate benchmark labels from evidence judgments |
| Untrusted or sensitive logs | Treat text as inert, use case-scoped retrieval, keep datasets outside Git and avoid external transmission of real lines |
| Large files or missing metadata | Stream dataset preparation, cap workspace imports and record timestamp issues without inventing event time |
| API cost or service outage | Use local defaults, enforce experiment limits and record failures in evaluation |
| Thin review evidence | Assign each scenario an independent reviewer, retain per-case decisions and report recruitment gaps |
