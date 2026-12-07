# 0010 I/O supply window is bounded by the device's VCCQ maximum (C2)

Status: ratified on merge under the reviewer keys, with the target spec
([0013](0013-ratification-with-c1-rider.md)). Judged at: the I/O supply
window, against the device's 3.0 V supply class.

Amends the I/O supply figure of [0002](0002-io-voltage-class.md) and the
supply line of [0004](0004-pvt-corner-set.md). Changes no other row.

## Context

The device interface's 3.0 V supply range is **2.70–3.60 V** for VCC and VCCQ
(§8.3.3, p. 28, transcribed in
[../device-model-params.md](../device-model-params.md)). This spec and
`2AMLogic/sky130-io-ring` both wrote the I/O supply as 3.3 V **±10 %**, i.e.
2.97–**3.63 V**. On the shared rail that decision 0002 implies, the high corner
sits **0.03 V outside what the device permits**. The device's range is 3.30 V
**+9.1 % / −18.2 %**. Found 2026-11-14 and recorded as conflict C2 in
[../pad-interface.md](../pad-interface.md).

The operator ruled on 2026-12-06 (issue #2, option `b`) that C2 is settled now
from the evidence already in the draft. This record is that settlement.

Pad and device figures, read at `2AMLogic/sky130-io-ring` commit
`1aecfa749b69da677fb47570ab910ffffcefbe3c` and from the interface definition:

- io-ring `SUP.1` operating window 2.97 / 3.30 / 3.63 V; `PVT.3` VDDIO supply
  points 2.97, 3.30, 3.63 V.
- io-ring states every slow-corner target (`GE.1`–`GE.3`, `GE.7`–`GE.9`) at
  the low supplies, VDDIO 2.97 V.
- Device input levels: VIH max `VCC + 0.30 V` (Table 8.2, p. 28).

The io-ring rows were re-read at that repo's HEAD,
`b55fa65c59e046ded078473300875b3face56323`, on 2026-12-07 and are identical
there.

## Options

1. **Tighten the shared rail.** One I/O rail for controller and device; its
   upper bound is the device's VCCQ maximum.
2. **Lower the I/O nominal** to 3.15 V ±10 % (2.835–3.465 V).
3. **Separate rails.** The device on its own rail, with the level relationship
   across the two rails specified.

## Decision

Option 1. The I/O supply is a single rail, nominal 3.30 V, with an operating
window of **2.97 V to 3.60 V inclusive** (−10 % / +9.1 %). The upper bound is
the device's VCCQ maximum rather than a round tolerance. The `hh` I/O supply
corner of this spec is **3.60 V**, not io-ring's 3.63 V. The low corner is
unchanged at 2.97 V, which is 0.27 V inside the device's 2.70 V minimum.

| Point | This spec | io-ring `PVT.3` | Device §8.3.3 |
|---|---|---|---|
| low | 2.97 V | 2.97 V | ≥ 2.70 V |
| nominal | 3.30 V | 3.30 V | — |
| high | **3.60 V** | 3.63 V | ≤ 3.60 V |

On one shared rail (device VCC, device VCCQ and controller VDDIO the same net) the controller's output high cannot exceed the device's own VCC, so the device's input-level limit is met by construction. That holds only on one rail; decision [0014](0014-ratification-review-clarifications.md) requires it.

Why the other two options were rejected, from the same evidence:

- **Option 2 moves the conflict instead of removing it.** Its low corner,
  **2.835 V, is below io-ring's lowest supply point** (2.97 V) and below the
  `SUP.1` window's lower bound. Every slow-corner io-ring target would need
  restating at a new corner, and the minimum of the device rail would be
  uncharacterized. (The C2 text in [../pad-interface.md](../pad-interface.md)
  called this option "still inside io-ring's SUP.1 operating window". That was
  wrong at the low end and is corrected there.) It also moves the nominal away
  from both siblings'.
- **Option 3 does not meet the device's input levels across the corner space
  without a further specification.** The controller's output high follows its
  own VDDIO, up to 3.63 V; the device permits VIH up to `VCC + 0.30 V`, which
  is 3.00 V at its own 2.70 V minimum. Two independent rails would need a
  stated tracking and sequencing relationship, and a second regulator, to reach
  what one bounded rail gives directly.

## Consequences

- **A tightening, not a relaxation.** The window this spec verifies over
  shrinks at the top by 0.03 V. No other figure moves. Decision 0002's
  "3.3 V-class" is unchanged: the nominal stays 3.30 V and the pad cells are
  the same family.
- **A requirement on the board supply**, which this repo does not own: the I/O
  rail at the controller and device pins must stay at or below 3.60 V, and
  device VCC, VCCQ and controller VDDIO must be that one rail, so VDDIO 3.60 V
  with VCC 2.70 V (limit 3.00 V) cannot occur. This
  spec states it and cannot verify it.
- **io-ring figures remain usable.** This spec's window is a subset of
  `SUP.1`. Figures stated at the low supplies or at 3.30 V apply unchanged.
  Figures stated at 3.63 V (`GE.4`, `GE.6`) are used as bounds on the
  understanding that the quantity they bound is monotonic in VDDIO over
  3.60–3.63 V; where such a figure decides a verdict, it is to be re-derived at
  3.60 V.
- **Nothing is asked of io-ring for this row.** Its own ±10 % window is its to
  ratify. The device is this repo's consumer to protect.
- **Corners.** Target-spec row 2 and decision 0004 cite this window.
  Pad-inclusive simulation uses the supply codes of decision
  [0012](0012-corner-set-tie-breaks.md) with the I/O points 2.97 / 3.30 /
  3.60 V.
- **Reopens** on a device-class change (the 1.8 V-class stretch row) or on an
  io-ring ratification that narrows `SUP.1`.
