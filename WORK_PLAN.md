# Work Plan

Roadmap generated from GitHub label state by the Guide triage role.
Only the region between the markers is machine-generated.

<!-- guide:plan-body:start -->
_Generated: 2026-12-25T04:30:46Z (snapshot; compare against live labels)_
## Operator Attention: Merge-Risk-Hold Pileup

Judge-approved PRs under a hold (`loom:blocked` or `loom:operator`) — a human merge decision, or the prerequisite shown, is missing.

_None._

## Very Important

`loom:very-important` (one counts per workspace); every stage takes these first.

- **#2**: Draft and ratify the target spec

## Important

`loom:important`; taken before unlabelled work.

- **#173**: Routed controller: 612 max-transition, 22 max-capacitance and 1 antenna violation are uninvestigated (and grew in the last regeneration)
- **#246**: Run the pinned PR 177 electrical repair on one heavy Spot shard *(held)*
- **#275**: Characterize min/max delay of the foundry GPIO pad in ngspice over the row 12 corners

## Ready

Human-approved issues (`loom:issue`) ready for implementation — excluding held (`loom:blocked`/`loom:operator`/`loom:frozen`), `loom:building`, and issues with an open linked PR (native admission `OPEN_PR`; listed under Issues with Open PRs).

- **#274**: CI gate: fail check:ci when the committed layout was not built from the committed netlist
- **#275**: Characterize min/max delay of the foundry GPIO pad in ngspice over the row 12 corners

## Issues with Open PRs (Not Dispatchable)

`loom:issue` issues an open linked PR already holds — native admission would refuse them (`OPEN_PR`); listed with the PR and its stage, not counted above.

_None._

## In Progress

Issues currently being built (`loom:building`).

- **#2**: Draft and ratify the target spec
- **#173**: Routed controller: 612 max-transition, 22 max-capacitance and 1 antenna violation are uninvestigated (and grew in the last regeneration)
- **#255**: Correct HyperRAM reset defaults for power-up and maximum CS#-low time
- **#257**: Correct CA1-referenced first-data timing in the command FSM and device model
- **#276**: Remove unused EXPECTED_MEASUREMENTS constant and two dead imports

## PRs Awaiting Review

PRs waiting on Judge (`loom:review-requested`).

_None._

## Approved (Awaiting Merge)

PRs that passed review (`loom:pr`); unmarked PRs are queued for Champion auto-merge, PRs marked `*(held …)*` are not (the hold decides).

_None._

## Proposed

Issues carrying `loom:curated`.

- **#2**: Draft and ratify the target spec *(curated)*
- **#5**: Track the gap to T1 (klayout-tools design-evidence-tiers.md) *(curated)*
- **#173**: Routed controller: 612 max-transition, 22 max-capacitance and 1 antenna violation are uninvestigated (and grew in the last regeneration) *(curated)*
- **#255**: Correct HyperRAM reset defaults for power-up and maximum CS#-low time *(curated)*
- **#257**: Correct CA1-referenced first-data timing in the command FSM and device model *(curated)*
- **#274**: CI gate: fail check:ci when the committed layout was not built from the committed netlist *(curated)*
- **#275**: Characterize min/max delay of the foundry GPIO pad in ngspice over the row 12 corners *(curated)*

## Proposed (Architect / Hermit)

_None._

## Epics

_None._

## Backlog Balance

| Bucket | Count |
|------|-------|
| Operator merge-risk holds | 0 |
| Very important | 1 |
| Important | 3 |
| Ready (`loom:issue`, net of holds/building/open-linked-PRs) | 2 |
| In Progress (`loom:building`) | 5 |
| Held, no other bucket | 4 |
| PRs awaiting review | 0 |
| Approved PRs awaiting merge | 0 |
| Curated | 7 |
| Architect / Hermit proposals | 0 |
| Active epics | 0 |
<!-- guide:plan-body:end -->
