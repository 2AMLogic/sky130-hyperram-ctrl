# 0012 Corner-set tie-breaks: 27 °C mid sample kept, cross-supply codes adopted (C4)

Status: ratified on merge under the reviewer keys, with the target spec
([0013](0013-ratification-with-c1-rider.md)). Judged at: the corner set of
decision [0004](0004-pvt-corner-set.md), against `2AMLogic/sky130-io-ring`
`PVT.1`–`PVT.5` read at commit
`1aecfa749b69da677fb47570ab910ffffcefbe3c`.

Resolves the two differences 0004 left for the ratifier. It widens the corner
set for pad-inclusive simulation and relaxes nothing.

## Context

Three blocks on the same PDK converge on the five process corners
(tt/ff/ss/fs/sf) and −40 … +125 °C, and differ on two points:

| Point | This spec (0004) | sky130-pll | sky130-io-ring | Foundry liberty |
|---|---|---|---|---|
| mid temperature sample | 27 °C | **27 °C**, ratified (`DR-003`, 2026-08-27, by the operator's PR approval) | 25 °C (`PVT.2`, proposed) | named `025C` |
| cross-supply corners | none named | — | `hl`, `lh` (`PVT.5`): VDDIO and VDD crossed | — |

The io-ring rows were re-read at that repo's HEAD,
`b55fa65c59e046ded078473300875b3face56323`, on 2026-12-07 and are identical
there. `DR-003` is identical at sky130-pll's HEAD
`0392a1f25e09a7b3d82a0be4eea9ded5c8f369f6`.

A 2 °C difference changes no verdict (0004), but a result named `…_25C` and
one named `…_27C` are not interchangeable, and this repo compares its pad
figures with io-ring's. io-ring calls the cross-supply codes "the
level-shifter stress points" (`PVT.5`), and this controller's read and write
paths both run through that shifter (`GF.8`).

The operator ruled on 2026-12-06 (issue #2, option `b`) that C4 is settled now
from the evidence already in the draft. This record is that settlement.

## Options

- Mid sample: (a) keep 27 °C; (b) move to 25 °C.
- Cross-supply points: (a) adopt them for pad-inclusive simulation; (b) leave
  them out.

## Decision

**Mid sample: 27 °C, unchanged.**

- ngspice campaigns sample −40 / 27 / 125 °C, as 0004 says.
- Core STA uses the liberty corners the pinned PDK ships, as 0004 says. Their
  `025C` naming is the foundry's, not a sample this spec chooses.
- An io-ring figure produced at 25 °C is **cited as a 25 °C figure**. It is
  never relabelled, and **no pass/fail verdict rests on the 2 °C difference**:
  where a comparison needs the same point, this repo simulates the pad at
  27 °C.

**Cross-supply codes: adopted, for any simulation that includes a pad cell.**

- A pad-inclusive ngspice run uses 5 process × 3 temperatures × 5 supply codes
  = **75 named corners**, with io-ring's code names (`nn`, `hh`, `ll`, `hl`,
  `lh`; first letter VDDIO, second VDD, `PVT.5`).
- Supply points: VDDIO 2.97 / 3.30 / 3.60 V (decision
  [0010](0010-io-supply-window-bounded-by-device-vccq.md)), VDD 1.62 / 1.80 /
  1.98 V. Temperatures −40 / 27 / 125 °C.
- Core-only simulation has one supply and is unaffected. The 45-corner
  delay-chain record of target-spec open question (b) stands as recorded.

Why:

- **27 °C.** This repo's committed ngspice evidence is at 27 °C and is
  append-only, the ratified sibling samples 27 °C, and io-ring's 25 °C is still
  a proposal. Moving would re-run recorded campaigns to change no verdict.
- **Cross-supply codes.** The pad delay and its spread are what read capture
  consumes (target-spec rows 11, 12 and 19), and both of this controller's
  paths cross the level shifter. Adopting the codes adds corners and removes
  none.

## Consequences

- **A widening.** Pad-inclusive verification owes 75 corners where 0004's
  single-supply reading gives 45. A result records io-ring's code name together
  with this spec's point values, so an `hh` result here is read as VDDIO
  3.60 V, not io-ring's 3.63 V.
- **Two point values still differ from io-ring**: 27 °C against 25 °C, and
  3.60 V against 3.63 V. A figure is compared like with like, or the comparison
  names both points.
- **Core STA and pad-liberty STA are untouched.** Liberty corners are the
  foundry's shipped set.
- **Reopens** if io-ring ratifies a different `PVT.2` or `PVT.3`, or if
  sky130-pll revises `DR-003`.
