# 0013 The target spec is ratified, with C1 as its single named rider

Status: ratified on merge under the reviewer keys. This record is the act of
ratification and is ratified by the same merge. Authority: operator ruling of
2026-12-06 (issue #2, option `b`).

## Context

Issue #2 asked for a draft and ratified target spec. The draft landed in PRs #8
and #94 and every original acceptance criterion is met. `spec/` then carried
four choices reserved for the ratifier:

| # | Choice | Outcome |
|---|---|---|
| C1 | Device AC timings assume a 2 V/ns input slew; the pad's achievable slew is unmeasured | **not settled: the rider** |
| C2 | A shared 3.3 V ±10 % rail reaches 3.63 V against the device's 3.60 V maximum | settled by [0010](0010-io-supply-window-bounded-by-device-vccq.md) |
| C3 | `tCSM` 1.00 µs is an *Industrial Plus* figure; +125 °C is outside its basis | settled by [0011](0011-tcsm-thermal-basis.md) |
| C4 | Corner-set tie-breaks: 27 °C against 25 °C; cross-supply codes | settled by [0012](0012-corner-set-tie-breaks.md) |

The operator ruled from an attended `/fleet:decide` session (round
`20261206-r27`, question `r27-q18-ratifications`; the resolution is recorded on
issue #2):

> option `b`. Settle C2, C3 and C4 now from the evidence in the draft, then
> ratify the target spec with C1 (device 2 V/ns input slew vs achievable pad
> slew) as the single named rider, pending pad characterization (#98,
> sky130-io-ring#7). Ratification applies at a head carrying current EE-key
> approval (and market-key approval where the procedure requires it); if the
> keys are not current, re-request them, and this ruling stands for that head.

## Decision

1. **The target spec is ratified**: [../target-spec.md](../target-spec.md)
   rows 1–20, the interface files its [index](../README.md) names, and decision
   records 0001–0012.
2. **C2, C3 and C4 are settled** by 0010, 0011 and 0012, each from the evidence
   already in the draft, as the ruling directs.
3. **C1 is the single named rider.** Its scope is set out below.
4. **Ratification applies at a head that carries current EE-key and market-key
   approval.** The procedure this repo uses (two independent reviewer sessions,
   a trusted `RATIFY-KEY` marker each at the head; `.loom/docs/ratification-hold.md`)
   requires both keys, so both are required here. If the keys are not current at
   that head they are to be re-requested, and the ruling stands for that head. A
   head without both keys is not ratified.

## The rider: C1

**C1, input slew rate. Open.**

Every AC timing in the device interface assumes an input slew of **2 V/ns**,
and a single-ended CK is allowed **≥ 1 V/ns**. The pad's achievable slew into
the real load is unmeasured, and io-ring's edge-rate ceiling implies at least
0.59 V/ns at its slow corner (a floor, not an estimate; `GE.4` bounds it above at about 2.7 V/ns). The write-up is
[../pad-interface.md](../pad-interface.md), section C1.

- **What it conditions.** Any claim that consumes a device AC timing. In
  [../target-spec.md](../target-spec.md) those are rows **1, 11, 12, 14 and 19** (row 1 because its pin SPICE consumes them).
  They are conditional on C1, and **a conditional row is not met while C1 is
  open**. Results may still be recorded, and each states the unmet assumption.
- **How it closes.** By an experiment, not an argument: characterize the pad's
  actual output slew into the real load across the corner set, then show the
  write-path setup and hold still close at 50 MHz with that slew, against a
  model whose tIS and tIH are the 100 MHz-column values. The ask is filed as
  `2AMLogic/sky130-io-ring#7`, item 5 of the restated list. #98 closed on
  2026-11-15 with the finding that the pad liberty gives delay arcs but no
  fast-corner figure at this voltage class, so liberty alone cannot close C1.
- **What passes.** Measured slew, 20–80 % of VDDIO at all 75 corners, at or above 2 V/ns (1 V/ns for CK) closes it against the published tIS/tIH. Below that, a passing run with the same constants does not validate them; the check is made at the device's input thresholds and the residual assumption is named for an operator decision (decision [0014](0014-ratification-review-clarifications.md), section 3).
- **If it does not close.** The response is the 25 MHz fallback (decision 0003)
  or a pad change requested from io-ring, each by a new decision record. Agents
  do not relax a row to absorb it.
- **It is the only rider.** An open item found after ratification is an
  ordinary new decision record, not a second rider.

## Known open at ratification, besides the rider

One more place in `spec/` says it is owed a decision record and is not among
C1–C4, which the ruling named: the **power-up sequencing consequence** in
[../pad-interface.md](../pad-interface.md). io-ring's `SUP.6` leaves the pad
high-Z while the core supply is absent, so the controller cannot hold RESET#
and CS# before its own supply is up. Target-spec row 8's guarantee therefore
begins when the core supply is up, and the board must hold the pins until then.

It was recorded here as open; decision [0014](0014-ratification-review-clarifications.md)
now settles it as a board requirement and a row 8 clarification. The ruling
delegates C2–C4 and names C1 as the single rider, so this item is neither. It does not condition a target row the way C1 does: it states where
row 8's guarantee starts rather than resting on an unmet device assumption.
That reading is the reviewer's to check.

## What ratification does not do

- **It makes no row met.** A row is met only by its proof, recorded at its named
  corners. Ratification fixes what must be shown, not what has been shown.
- **It changes no target value.** The only figure that moved in settling C2–C4
  is the I/O supply upper corner, 3.63 V to 3.60 V, a tightening
  ([0010](0010-io-supply-window-bounded-by-device-vccq.md)). Figures the draft
  marked as proposals, the 20 % read-capture margin (0003) and the 0.10 mm²
  area budget (row 17), are ratified as proposed. Row 18's power budget is
  still to be set at first synthesis, as the row says.
- **It binds no one else.** `2AMLogic/sky130-io-ring` and
  `2AMLogic/sky130-pll` are compared at the commits `spec/` names. Their own
  ratification is theirs.
- **It says nothing about any device.** The behavioural model is written from
  the public interface definition, revision of record Rev. \*H
  ([../device-model-params.md](../device-model-params.md)). Rev. \*C was never
  read and the two were not diffed. The reviewer note in
  [0006](0006-clk90-requirement.md) that asks for that comparison before
  ratifying is answered by the spec citing Rev. \*H alone.

## Consequences

- T1 items 5–8 are no longer gated on the absence of a ratified spec. They are
  gated on evidence against this one. Re-grading the signoff record is a
  follow-up and is not part of this record.
- **Change control.** A change to a ratified row is a new decision record.
  Agents do not relax a row to make later results pass.
- The operator may veto this ratification within 24 hours of the merge
  (`.loom/docs/ratification-lane.md`, "The post-merge veto").
