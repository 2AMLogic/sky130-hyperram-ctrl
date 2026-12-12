# 0011 Row 9 (maximum CS-low time) carries an Industrial Plus thermal basis (C3)

Status: ratified on merge under the reviewer keys, with the target spec
([0013](0013-ratification-with-c1-rider.md)). Judged at: the temperature range
of decision 0004, against the thermal classes the device interface publishes.

Resolves the open item C3 of [0004](0004-pvt-corner-set.md) and the matching
notes in [../target-spec.md](../target-spec.md) row 9,
[0005](0005-protocol-coverage.md) and
[../device-model-params.md](../device-model-params.md). Changes no other row
and no number.

## Context

`tCSM`, the maximum time CS# may stay low, is published for two thermal
classes only: **4.00 µs** for *Industrial* (−40…+85 °C) and **1.00 µs** for
*Industrial Plus* (−40…+105 °C), Table 9.4, p. 36. This spec's corner set is
−40…+125 °C, which §8.3.1 (p. 28) calls *Extended*, and `tCSM` is **not
tabulated there**. Citations are in
[../device-model-params.md](../device-model-params.md).

The bound moves the wrong way for a conservative default. It falls 4× for a
+20 °C step, and Table 3.2 note 1 (p. 10) ties it to a refresh interval, which
shortens as temperature rises. So 1.00 µs at +125 °C would be the **loose**
direction, by an amount the source does not publish.

The operator ruled on 2026-12-06 (issue #2, option `b`) that C3 is settled now
from the evidence already in the draft. This record is that settlement.

## Options

1. Keep the corner set and give row 9 an explicitly *Industrial Plus* thermal
   basis, so the +125 °C point is **not covered for that row**.
2. Narrow decision 0004's temperature range to +105 °C.
3. Obtain or measure an *Extended*-range `tCSM`.

## Decision

Option 1.

- Target-spec row 9 is **covered from −40 °C to +105 °C** and **not covered at
  +125 °C**. Its target is unchanged: the controller ends and re-issues a burst
  so that CS# never stays low longer than the model's `tCSM`.
- The model's `tCSM` default stays **1.00 µs**, the smallest published figure,
  on an explicitly *Industrial Plus* basis.
- Decision 0004's range stays **−40 … +125 °C** for every other row.
- Operation above +105 °C is outside this spec **for row 9** until an
  *Extended* figure is sourced and added by a new decision record.

Why the other two options were rejected:

- **Option 2 narrows the corner set to make one row fully covered.** It costs
  coverage on every other row and departs from the range both siblings use, one
  of them ratified (`2AMLogic/sky130-pll` `DR-003`, see
  [0004](0004-pvt-corner-set.md)). That is a relaxation of the corner set to
  make a conflict go away, which ratification does not do.
- **Option 3 has no source.** The public interface definition publishes no
  *Extended* figure and defers `tCSM` to device datasheets, which this repo
  does not use. Extrapolating the trend would invent a number, and silicon
  measurement is not available to this repo. The operator's ruling records that
  C3 needs no new evidence, so the choice is between options 1 and 2.

## Consequences

- **Not a relaxation.** Row 9's target and its default are untouched. What was
  an open gap is now an explicit coverage limit: the +125 °C point was never
  shown to hold for `tCSM`, and the spec says so instead of leaving it to be
  inferred.
- **Catalog limit.** The v1 row 9 guarantee ends at +105 °C. A deployment
  requiring a +125 °C rating needs its own documented limit. The temperature
  range of the pad and chain simulations supplies no retention evidence.
- **Reset and verification gap.** At 50 MHz, 1.00 µs allows 50 elapsed CK
  periods. The [RTL](../../rtl/hyperram_ctrl/hyperram_ctrl.v) resets
  `cfg_tcsm` to `TCSM_DEFAULT = 64` (1.28 µs of counter ticks). The
  [row 9 bench](../../verification/ctrl/test_row09_max_cs_low.py) programs
  the counter against placeholder model timings. Its rule reserves three
  clocks for transaction overhead, giving 47 programmed clocks for a 50-clock
  limit (22 for 25 clocks at 25 MHz). A single reset setting used at both
  rates must fit the tighter 25-clock limit including overhead. The current
  default exceeds the limit at both rates in the [reset-default burst measurements](0016-power-up-and-host-handshake.md).
  The repair still needs a passing read/write regression measuring complete
  pulses, including the first long transaction and every reissue. A passing test after programming
  the counter establishes burst splitting under that configuration only.
- **One-beat boundary.** The whole first beat must fit at maximum doubled
  latency before the controller can split a burst. Decision
  [0017](0017-latency-within-cs-low-budget.md) sets the transaction latency
  ceiling at each rate and the single-read and single-write proof.
- **A smaller figure is a configuration value, not a redesign.** The
  controller's CS#-low budget is the configuration register `cfg_tcsm`,
  counted in core clocks (`rtl/hyperram_ctrl/hyperram_ctrl.v`, read at
  `64a99ca`). A sourced *Extended* figure, when one exists, is transcribed
  into [../device-model-params.md](../device-model-params.md) and recorded by a
  new decision that amends this one.
- **Reopens** on publication of an *Extended* figure in the public interface
  definition, or on a decision to drop the +125 °C point from 0004.
