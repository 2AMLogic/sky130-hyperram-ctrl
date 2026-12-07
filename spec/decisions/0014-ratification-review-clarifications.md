# 0014 Ratification review: timing grading, read-capture budget, C1 acceptance, board requirements

Status: ratified on merge under the reviewer keys, with the target spec
([0013](0013-ratification-with-c1-rider.md)). It settles four points the review
of the ratifying PR (#253) found unspecified. It relaxes no row and changes no
target value. Where it adds a requirement, the requirement is a board or
grading rule, not a new controller feature.

## 1. How the strobe-domain timing is graded

### The clock relationship

`hb_rwds_i` is the read strobe the device launches from CK. Its phase at the
controller is CK plus the device's output delay (tCKDS 1.00–5.50 ns,
[../device-model-params.md](../device-model-params.md)), plus board and pad
delay, none of which static timing knows. It is therefore **not** a clock
synchronous with `clk` at any offset STA can state. **For grading, `clk` and
`hb_rwds_i` are asynchronous clock groups.** This is the decision of the
"relationship unsettled" assumption in
[`sim/hyperram/records/STA-postroute.md`](../../sim/hyperram/records/STA-postroute.md).

The *related* reading of that record, which launches the strobe from an ideal
`clk` edge, gives −6.768 ns setup and −1.069 ns hold at `ss_n40C_1v76`. It
models a relationship the hardware does not have. It stays as recorded
evidence (records are append-only) and **grades nothing**. The *asynchronous*
reading (+8.518 ns setup, +0.559 ns hold at the same corner) is the
clock-domain STA grade. Neither reading says anything about the crossings
below, so STA alone cannot close them, and this decision names how each one is
closed:

| Handoff | Where | Graded by |
|---|---|---|
| H1 data capture | DQ into the capture flops (`u_cap`), clocked by the delayed strobe | the row 12 budget in section 2 (SPICE pad+chain, then arithmetic). STA cannot express a DQ delay relative to the strobe clock (klayout-tools#7399), so no STA number grades H1 until the tool can |
| H2 ring to core | capture ring and gray write pointer into `clk` through the 2-flop synchroniser | CT with the model's skew sweep (pointer never exposes an unsettled entry), plus an STA bounded-delay or multicycle constraint on the ring data and gray pointer bits once the flow commits one. Until it does, the STA side is recorded as ungraded |
| H3 extra-latency sample | RWDS level sampled by `clk` during CA (row 10); the path behind the related reading's −1.069 ns hold | CT of row 10 with the model's tDSV at its maximum (12 ns) and the pad input delay at its maximum. It is a level held through CA, not an edge race, so the related reading does not grade it |

### Which liberty corners decide pass/fail

Decision [0004](0004-pvt-corner-set.md) says core supply 1.8 V ±10 %
(1.62–1.98 V) and also said "all liberty corners". They are reconciled thus:
**every shipped corner is run and recorded; pass/fail is decided by the eight
whose supply lies in 1.62–1.98 V** (`ff_100C_1v65`, `ff_100C_1v95`,
`ff_n40C_1v65`, `ff_n40C_1v76`, `ff_n40C_1v95`, `ss_n40C_1v76`, `tt_025C_1v80`,
`tt_100C_1v80`). The other eight are reported and do not grade, as
[`STA.md`](../../sim/hyperram/records/STA.md) already does. Pad and delay-chain
SPICE is graded at all of its corners (45 core-only, 75 with a pad cell,
decision [0012](0012-corner-set-tie-breaks.md)).

### One grading rule per affected row

| Row | Graded by | Corners that decide it |
|---|---|---|
| 1 bus clock | clk-domain STA (asynchronous groups) at the rate, plus the pin SPICE of rows 11, 12, 14 | 8 in-window liberty corners; 75 SPICE corners |
| 4 latency | clk-domain STA at 25 and 50 MHz, plus CT | 8 in-window liberty corners |
| 11 read capture | H1 budget, section 2 | 75 SPICE corners |
| 12 read-capture margin | H1 budget, section 2 | 75 SPICE corners; 8 in-window liberty corners for flop setup/hold terms |
| 14 write path | pad output SPICE plus clk-domain STA | 75 SPICE corners; 8 in-window liberty corners |
| 19 timing at the pins | H1, H2, H3 above; pad terms from SPICE | as the handoff row |

## 2. The read-path budget, and what it says today

Row 12's denominator is **the half-period**, and M = 20 % of it, as decisions
[0003](0003-read-capture.md) and [0013](0013-ratification-with-c1-rider.md)
ratified. This record fixes the two values that sentence left open:

- **M is a fixed time, 20 % of the nominal half-period**: 2.00 ns at 50 MHz
  and 4.00 ns at 25 MHz, the figures row 12 already quotes. It is not
  recomputed from the minimum half-period, which would shrink the ratified
  margin to 1.80 ns.
- **The hold bound uses the half-period at its minimum.** The cited device
  duty window is `tCKHP` 0.45–0.55 `tCK`
  ([`device-model-params.md`](../device-model-params.md), Table 9.2;
  [`clock-interface.md`](../clock-interface.md) requires the same 45–55 %), so
  the half-cycle can be as short as P_min = 9.00 ns at 50 MHz and 18.00 ns at
  25 MHz. A nominal 10 / 20 ns would overstate the room the strobe has before
  the next data transition. Setup does not depend on P.

The data-valid window tDV is a cross-check on the eye and never a
denominator. The wording in `device-model-params.md` is corrected to say so.

Let d be the delay from the device's RWDS edge to the capture flop's clock pin,
minus the same pin-to-flop delay of DQ. d is the chain plus the tap mux plus
the pad-to-pad mismatch. Over all corners:

- **setup:** d_min ≥ M + tDSS + e_pad + t_su
- **hold:** d_max ≤ P_min − M − tDSH − e_pad − t_h

with tDSS = tDSH = 0.80 ns (100 MHz column, carried as an assumption: no 50 or
25 MHz column exists), e_pad = 0.20 ns (the proposal in
[../pad-interface.md](../pad-interface.md), bounded by nothing upstream), and
t_su, t_h the capture flop's own terms, not yet measured (taken as 0 below, so
every result below is optimistic). From the committed
[`taps.csv`](../../sim/delay-chain/records/taps.csv), minimum and maximum
over rise, fall and all 45 corners, **at the tap node, before the mux and the
pads**, tap 0 to 7 span 0.5090–1.4779, 0.9926–2.9525, 1.4759–4.4270,
1.9614–5.9019, 2.4466–7.3764, 2.9318–8.8503, 3.4159–10.3243 and
3.8938–11.7813 ns (spreads 0.9689, 1.9599, 2.9511, 3.9405, 4.9298, 5.9185,
6.9084, 7.8875 ns). A constant extra strobe-only delay x ≥ 0 (mux and pad
terms) shifts a tap's range; the tap fits when its spread is within the
allowed spread and x lies in the stated interval:

| Rate | Window for d (min / max) | Allowed spread | Best candidates | Result on committed evidence |
|---|---|---|---|---|
| 50 MHz | ≥ 3.00 ns / ≤ 6.00 ns | 3.00 ns | tap 2: x in 1.524–1.573 ns. Tap 1: x in 2.007–3.047 ns. Tap 0: x in 2.491–4.522 ns | **does not close on committed evidence.** Tap 3 (spread 3.9405) and every higher tap exceed the allowed 3.00 ns by spread alone, so no added delay rescues them. Taps 0–2 fit by spread only if the mux and pads add 1.5–2.5 ns or more of strobe-only delay that tracks the chain across PVT within 0.05 ns (tap 2), 1.04 ns (tap 1) or 2.03 ns (tap 0). That is unmeasured, and the tap-node chain alone is far short of it |
| 25 MHz | ≥ 5.00 ns / ≤ 13.00 ns | 8.00 ns | tap 6: x in 1.584–2.676 ns. Tap 7: x in 1.106–1.219 ns | **closes only with extra delay.** Every tap fits by spread, but each needs strobe-only delay beyond the tap node (tap 6 at least 1.58 ns; tap 7, the longest, only a 0.11 ns window). Shorter taps need more added delay (tap 5 at least 2.07 ns, tap 4 2.55 ns) but have wider windows (2.08, 3.07 ns), so the choice is set by how much mux and pad delay is measured. That is unmeasured |

Without e_pad the 50 MHz window is 2.80–6.20 ns (allowed spread 3.40 ns): tap
2 then needs x in 1.324–1.773 ns, and tap 3 still exceeds the spread, so the
conclusion is the same. A previous revision of this record used P = 10 / 20 ns
in the hold bound, which gave windows of 3.00–7.00 and 5.00–15.00 ns and made
tap 3 (50 MHz) and tap 7 (25 MHz) the candidates; that was the nominal
half-period, not the minimum, and is withdrawn.

**Assumptions awaiting measurement**, each named by what would supply it:
the tap-mux delay (taps.csv is at the tap node); layout RC of the chain (no
`klt pex` of it yet); pad input delay minimum and maximum and RWDS-to-DQ
matching (io-ring `GE.8` is one-sided, nothing bounds matching; the ask is
`2AMLogic/sky130-io-ring#7`); the capture flop's setup and hold; tDSS and tDSH
and tCKD at 50 and 25 MHz (carried from the 100 MHz column); board trace skew
between RWDS and DQ; the C1 slew.

**What reopens.** Decision 0003 already says the response to a 50 MHz miss is
the 25 MHz fallback, not a calibrated line, and this table says 50 MHz does not
close with the fixed tap on committed evidence. If **neither** rate closes once the
terms above are measured, **decision 0003 reopens** (fixed tap from a standard
cell chain), by a new decision record that needs an operator ruling, because
the alternatives are 0003's options 2 (custom delay cell) and 3 (calibrated
line, currently a stretch) and row 11 names neither as a v1 choice. Row 12's
20 % is not relaxed to absorb it. A request to io-ring for a bounded pad
mismatch is the other lever, filed on the sibling.

## 3. C1 acceptance

Row 1 (bus clock, 50 MHz target) is graded by "STA + SPICE pad timing", and
that SPICE consumes the same device AC timings. **Row 1 is conditional on C1
with rows 11, 12, 14 and 19**, and is not met while C1 is open. Every list of
conditional rows in `spec/` now reads **1, 11, 12, 14 and 19**.

**What a closing measurement must show.** Slew is measured on the simulated pad
output into the real load at all 75 corners, 20–80 % of VDDIO, converted as
0.6·VDDIO ÷ t(20–80). Then:

1. If every corner gives ≥ 2 V/ns (≥ 1 V/ns for CK, Table 9.3 note 1), the
   published tIS and tIH apply as written and C1 closes on the write-path
   setup and hold at 50 MHz against them.
2. If any corner is below 2 V/ns, the published constants are **not**
   validated by a simulation that merely passes with them. The write path is
   checked instead at the device's input thresholds (VIL max 0.30 × VCC,
   VIH min 0.70 × VCC, Table 8.2) on the simulated waveform: DQ settled across
   the threshold at least tIS before and tIH after the CK crossing, with tIS
   and tIH at the 100 MHz-column 1.00 ns, so a slower edge costs time directly
   and no derating is invented. Passing at all 75 corners narrows C1 but the
   residual assumption, that the device meets its published setup and hold at
   a slew below the stated 2 V/ns, is not in the public definition at 50 MHz.
   The closing record names it, and accepting it is an operator decision
   record.
3. If the check fails at 50 MHz, the response is the 25 MHz fallback or a pad
   change requested from io-ring, each by a new decision record, as 0013 says.

**What the cited io-ring limit tells us.** `GE.3` (tr/tf ≤ 3 ns at
ss / 125 °C / 2.97 V) is a **bound**: it implies a slew of **at least
0.59 V/ns** there, and `GE.4` (≥ 0.8 ns at ff / −40 °C / 3.63 V) implies at most
2.72 V/ns. The actual slew lies between and is **not measured**. It is not
"about 0.59 V/ns".

## 4. Board supply and reset requirements

These are requirements on the board, which this repo does not own, and are
stated so that the spec's own claims hold.

**Supply.** Device VCC, device VCCQ and the controller's VDDIO are **one rail**
at 2.97–3.60 V (decision [0010](0010-io-supply-window-bounded-by-device-vccq.md)).
The device's input-high limit is VCC + 0.30 V, and the controller's output high
follows VDDIO. The combination VDDIO 3.60 V with VCC 2.70 V (limit 3.00 V) is
therefore excluded: a board that separates the rails must keep
VCC ≥ VDDIO − 0.30 V at all times, including ramp, and is outside this spec's
v1 verification, which is run on the shared rail only.

**Power-up and reset (row 8).** RTL behaviour: RESET# is low while the core
reset is asserted, and is released on the first clock after it; CS# is held
high for the whole power-up interval; the interval is a register counted from
core-reset release.

1. **Before the core supply is up** the pad is high-Z (io-ring `SUP.6`). The
   **board holds RESET# low and CS# high** with pulls. These are board-owned
   levels from supply ramp to core-reset release.
2. **Handoff.** At core-reset release the controller drives RESET# low until
   its first clock, then high, and drives CS# high throughout. The pull level
   and the driven level are equal, so no glitch occurs at the handoff. The
   core reset must be held at least tRP (200 ns) after the core supply is
   stable.
3. **The wait starts** at core-reset release, and is valid only if device
   VCC and VCCQ are at or above 2.70 V by then. The controller cannot observe
   the device supply. The board must guarantee that condition, for example by
   releasing the core reset from a supervisor on the same rail. If it cannot,
   the interval register must be set to cover the ramp as well.
4. **No access before** `max(interval, tVCS 150 µs)` has elapsed since that
   condition. tRH (200 ns, RESET# high to CS# low), tRPH (400 ns) and tCSHI
   (10 ns) are covered by the 150 µs minimum.

Row 8's proof is CT from the core-reset release. The span from device supply
good to core-reset release is the board's, and no claim here covers it.

## Consequences

- `spec/` edits: target-spec (ratification note, corner sets, rows 1, 8, 12),
  the README rider, pad-interface (C1 floor wording, the sequencing row, C2
  board requirement), decisions 0003, 0004, 0010 and 0013, and
  device-model-params (denominator).
- The recorded STA evidence is untouched. What changes is which reading
  grades.
- **Reopens** decision 0003 if neither rate closes (section 2), and decision
  0010 on a device-class change.
