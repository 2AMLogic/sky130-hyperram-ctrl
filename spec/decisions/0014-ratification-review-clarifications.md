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
| H2 ring to core | ring data cross directly into the core. Only the Gray write pointer passes through two synchronizer flops | Use the CT skew sweep to check that the pointer exposes only settled entries. Bound Gray-bit skew at the first synchronizer inputs below the minimum interval between pointer increments. Bound ring-data arrival, including setup, before the earliest core capture that can use the synchronized pointer. Report both checks on routed paths while the asynchronous clock cut is active. These bounds are unverified |
| H3 extra-latency sample | Device-driven RWDS to the core `rwds_s` flop during CA (row 10) | Check setup and hold against the indication window below for variable-latency reads and memory writes at both 25 and 50 MHz |

### H3 sampling window

The [command FSM](../../rtl/hyperram_ctrl/hr_cmd_fsm.v) captures the
deciding RWDS level on the rising **core** clock edge with pre-edge
`st == ST_CA` and `cnt == 2`. This edge also launches CA[15:8] toward
device CK edge 5. The first `ST_LAT` edge one period later consumes the
registered value. Use the clock arrival at the sampling flop for the
following checks. Put the core clock, the loaded CS# falling edge and the
loaded CK edges at the device on the same time axis.

- **Setup.** Start at the latest CS# fall at the device. Add the maximum
  tDSV and the maximum RWDS return delay through the board, input pad and
  routed core path to the flop D pin. This latest valid arrival must precede
  the earliest sampling clock arrival by at least the flop setup time.
- **Hold.** Start at the earliest time the device can change the indication
  on a read or change or release it on a memory write. Conservatively end
  the guaranteed window at the last CA falling CK edge (edge 6) at the
  device. Figure 9.5 shows the read-high indication dropping after this
  edge. Figures 9.7–9.8 show write turnaround there. Table 9.5 gives only
  a **maximum** tDSZ, so credit zero additional write hold after edge 6.
  Add the **minimum** RWDS return delay to the D pin. The earliest loss of
  validity must follow the latest sampling clock arrival by at least the
  flop hold time. A released pin can retain its previous voltage in a
  simulation. Treat release as loss of validity.

Table 9.1 specifies a **20 pF device output load** for the carried
100 MHz column. Document the load seen by the device on RWDS, including
package, board and controller input. Use the 12 ns tDSV assumption only
where the load is covered and the CS# slew meets §3. For a different
load, establish a device timing bound at that load before grading and
use the later of 12 ns and the characterized maximum. Apply §3 case 2
to below-floor slew. [Rev. \*H, Tables 9.1, 9.4–9.5 and transaction diagrams](../device-model-params.md#source-and-provenance)

At each rate exercise both RWDS levels for reads and memory writes. Drive
the latest valid arrival and earliest legal change or release, include
relative jitter and path variation, and report setup and hold slack with
the limiting corners. Require nonnegative slack on both sides and the
correct single or doubled latency. The [row 10 bench](../../verification/ctrl/test_row10_rwds_extra_latency.py)
checks functional selection with up to 8 ns of added skew. A zero-delay
Icarus probe toggled RWDS at the controller input 1 ns before or after
the specified core edge. At both rates, reads and memory writes selected
6 or 12 clocks according to the level on that edge. The loaded timing
window remains unverified.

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

**Core coverage limit.** The only in-window slow-process library is
`ss_n40C_1v76`. The hottest shipped Liberty temperature is +100 °C.
For rows 1, 4, 12, 14 and 19, passing the eight corners leaves the
slow/hot/low-voltage core paths and the +125 °C core endpoint ungraded.
The pre-layout `ss_100C_1v60` result is useful stress evidence at 20 mV
below the core supply floor. It cannot establish setup and hold at
+125 °C or bound every path at 1.62 V without a demonstrated dependence
on supply and temperature. Full-range closure needs characterized libraries
or validated bounds for the missing combinations.

### One grading rule per affected row

| Row | Graded by | Corners that decide it |
|---|---|---|
| 1 bus clock | clk-domain STA (asynchronous groups) at the rate, plus the pin SPICE of rows 11, 12, 14 | 8 in-window liberty corners; 75 SPICE corners |
| 4 latency | clk-domain STA at 25 and 50 MHz, plus CT | 8 in-window liberty corners |
| 10 RWDS extra latency | CT for selection and the H3 sampling window under C1 | both rates, 75 pad corners, routed core timing with the coverage limits above |
| 11 read capture | H1 budget, section 2 | 75 SPICE corners |
| 12 read-capture margin | H1 budget, section 2 | 75 SPICE corners; 8 in-window liberty corners for flop setup/hold terms |
| 14 write path | pad output SPICE plus clk-domain STA | 75 SPICE corners; 8 in-window liberty corners |
| 19 timing at the pins | H1–H3, the row 14 write path and the six CA sampling edges below | each handoff's corners, plus 75 pad corners and the applicable routed core bounds for CA |

### Command/address timing at the device (row 19)

On reads and writes to memory and register space, grade all eight DQ lanes
on each of the six CA edges at the loaded device pins. The first rising CK
samples CA[47:40]. Five alternating edges sample the remaining bytes
through CA[7:0] on the third falling CK. Include output-enable arrival for
the first byte and the earliest change or release after the last byte.
[Rev. \*H, figs. 9.4 and 9.7](../device-model-params.md#source-and-provenance)

For each lane and edge measure from latest DQ valid to earliest CK sample
(setup), and from latest CK sample to earliest DQ invalid (hold). Use
patterns covering both DQ transitions where the encoding permits and check
driven validity for constant bits. Include routed launch and clock delays,
pad delay and slew, board skew, duty variation and relative jitter at the
claimed rate across the grading corners. Under §3 case 1 both intervals
must be at least 1.00 ns. Under case 2 use the measured waveforms and any
stricter characterized device limits. Report the worst setup and hold
slack, lane, edge and corner for each rate claimed. Row 3's functional
decode checks byte values. The loaded CA timing remains open.

### Limits of the routed evidence

At 50 MHz each CK half-cycle must be 9–11 ns. The routed tap-3 trace at
`tt_025C_1v80` shows 11.006 ns high and 8.994 ns low on one register write.
Both miss the limit by 6 ps at the core output, before pad and board loading.
The annotated suite reports 4 passes and 39 failures in 43 tests. Its model
uses a 10 ns minimum half-cycle. Rerun the annotated suite with the
45–55 % duty window (9–11 ns at 50 MHz and 18–22 ns at 25 MHz at nominal
period), and resolve any remaining functional failures. Measure high and
low intervals independently at the routed CK output and at the loaded
device pin across all 75 pad corners. Rows 1, 14 and 19 require passing
duty and functional checks at the rate being qualified.
[CK trace](../../sim/hyperram/records/CK-TRACE.md) · [Annotated run](../../sim/hyperram/records/functional-verification-ctrl-sdf.report.json)

The post-route STA reader discarded 1,043 SPEF records, including delay-chain
clock nets and capture-ring data nets with escaped bus indices. Clock-domain
slack above applies only to the parasitics the reader retained. Grading
requires verified annotation of the clock and data nets on each checked path,
in addition to the missing corner bounds above.
[STA annotation gaps](../../sim/hyperram/records/STA-postroute.md)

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

For each RWDS edge let `a_min, a_max` be its tap-node delay extrema across
the 45 core SPICE corners in [taps.csv](../../sim/delay-chain/records/taps.csv).
For a first calculation, let `x ≥ 0` be a constant additional strobe delay
relative to DQ after the tap. Reserve a separate one-sided `e_pad = 0.20 ns`
for RWDS/DQ pad mismatch, the proposal in [pad-interface.md](../pad-interface.md).
With `tDSS = tDSH = 0.80 ns` carried from the 100 MHz column, the **same x**
must meet both inequalities on each edge:

```
x ≥ M + tDSS + e_pad + t_su − a_min
x ≤ P_min − M − tDSH − e_pad − t_h − a_max
```

The [routed netlist](../../layout/records/hyperram_ctrl.routed.v) maps rising
RWDS to the resettable first-byte flops (e.g. `u_cap/_951_`) and falling RWDS
through an inverter to the enabled ring flops (e.g. `u_cap/_916_`). Both
cells sample on a rising CLK pin. In the pinned open_pdks
`f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7` library, take the largest entry
of the D-pin `rise_constraint` and `fall_constraint` tables across both data
polarities, all tabulated CLK/D transition pairs and the eight grading
corners, separately for `setup_rising` and `hold_rising`. The four maxima
occur at `ss_n40C_1v76`; the numbers below are in ns.

| RWDS edge | Capture cell in sky130_fd_sc_hd | Setup | Hold |
|---|---|---:|---:|
| Rising | dfrtp_1 | 1.0027650 | 0.3191712 |
| Falling | edfxtp_1 | 1.1748841 | 0.1177552 |

Intersect the two edge intervals per tap. For example, tap 5 at 25 MHz has
rise extrema 3.0999 and 8.2602 ns, and fall extrema 2.9318 and 8.8503 ns.
The falling edge sets both bounds: `5 + 1.1748841 − 2.9318` and
`13 − 0.1177552 − 8.8503`. The table gives the surviving common-delay
intervals in ns, rounded inward to 0.001 ns. A dash means the lower bound
exceeds the upper bound.

| Tap | 50 MHz | 25 MHz |
|---:|---:|---:|
| 0 | 3.666–4.299 | 5.666–11.299 |
| 1 | — | 5.183–9.922 |
| 2 | — | 4.699–8.455 |
| 3 | — | 4.214–6.980 |
| 4 | — | 3.729–5.505 |
| 5 | — | 3.244–4.031 |
| 6 | — | — |
| 7 | — | — |

**Pin timing is open at both rates.** At 50 MHz only tap 0 admits a common
delay. At 25 MHz taps 0–5 admit one. Tap 7 would need at least 2.281 ns
and at most 1.101 ns. None of the candidates works with zero added delay.

For signoff at 50 and 25 MHz, grade both edges with extracted delays for
the mux, clock buffers, falling-edge inverter, chain and DQ paths at each
corner. Include board skew and loaded pad mismatch. Count each mismatch once. Apply the corresponding
flop constraints at the measured pin slews, checking they lie within the
characterized tables. The independent table extrema above are conservative
within that grid. A constant-delay calculation cannot establish that real
paths track across corners or rule out a solution with different delays on
the two edges. The carried device timings and C1 also remain assumptions.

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

Rows **1, 11, 12, 14 and 19** depend on device AC timings and are conditional
on C1. **The pin proofs of rows 6 and 10 are also conditional on C1**. Row 6
uses the clock-to-RWDS release bound for the loaded handoff and row 10 (H3)
uses tDSV from CS# falling at the device. The functional checks of write
masking and latency selection can run while C1 is open.

**Required pad evidence.** For each driven DQ, write RWDS, single-ended CK
and CS#, characterize both output transitions at the selected drive setting
and actual board load across all 75 corners. Report the minimum achieved
rise and fall slew, limiting corners and loaded waveforms at the device
pins. Use `0.6 × VDDIO / t(20–80 %)` in V/ns. The 3.0 V-class comparison
sets the 2.06 V/ns data floor. CK and CS# both use the 2 V/ns AC test
condition (Table 9.1 note 1). The 1 V/ns single-ended CK input minimum
(Table 9.3 note 1) is the electrical minimum. GE.3 and GE.4 give one-sided
limits at different corners and cannot establish the achieved minima.
[Pad comparison and measurement request for io-ring#7](../pad-interface.md)

1. **Measured floors met.** With DQ/write RWDS ≥ 2.06 V/ns and both CK and
   CS# ≥ 2 V/ns on both transitions at every corner, check setup and hold
   at the rate being qualified, 50 MHz or the 25 MHz fallback, against the
   carried 100 MHz tIS/tIH (1.00 ns each).
   Run both sides of H3 at 25 and 50 MHz with the RWDS load bound above.
2. **Below-floor slew.** A CK edge from 1 to below 2 V/ns requires
   receiver timing characterized at that slew. A CK edge below 1 V/ns
   also fails the electrical minimum. Use the loaded waveforms to bound the
   external stable DQ and mask interval around both CK edges.
   A valid low is at or below VIL(max) = 0.30 × VCC and a valid high at or
   above VIH(min) = 0.70 × VCC. Allow the earliest CK crossing for setup
   and the latest for hold over the possible input threshold range. Threshold
   crossings bound the time available at the pins. The receiver's internal
   setup and hold requirements can change with slew. Closing C1 on this path
   requires device timing characterized over the applicable loads and corners
   for the measured waveforms. For data, mask and CK, check both edges at
   the rate being qualified using at least 1.00 ns on each side and any
   stricter characterized setup and hold limit. Include the six CA edges
   in the DQ checks. For below-floor CS#, obtain
   a device CS#-to-RWDS bound that covers the measured falling waveform.
   Run H3 at both rates using the later of 12 ns and that bound, with the
   corresponding CS# timing reference. For row 6, obtain a clock-to-RWDS
   release bound that covers the actual final falling CA clock waveform
   and RWDS load when the source's AC conditions do not apply. Record the
   characterization and timing results for the operator decision. Missing
   slew or receiver evidence keeps C1 open.
3. **Timing miss.** Evaluate the 25 MHz fallback or request a pad change
   from io-ring and record the choice in a new decision record. The same
   slew evidence is required at either rate.

**Rate qualification for cases 1 and 2.** Both rates require the evidence
for the applicable slew case, the operator decision for case 2, and an H3
pass at **both 25 and 50 MHz**. Grade write setup and hold on both CK edges
for every DQ lane and the write mask at the device across all 75 pad corners.
If write timing passes only at 25 MHz, record C1 as satisfied for the
fallback. The rider stays open for the 50 MHz target until write setup
and hold also pass at 50 MHz. Each row still requires its own proof.
Apply the same slew case to the
[row 6 loaded-pin handoff](../target-spec.md#row-6-memory-write-rwds)
at each rate being qualified.
[Write-phase budget](../clock-phase-requirement.md)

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
high during power-up. The device-pin timing origin and register minimum
are specified in [0016](0016-power-up-and-host-handshake.md).

1. **Before the core supply is up** the pad is high-Z (io-ring `SUP.6`). The
   **board holds RESET# low and CS# high** with pulls. These are board-owned
   levels from supply ramp to core-reset release.
2. **Handoff.** At core-reset release the controller drives RESET# low until
   its first clock, then high, and drives CS# high throughout. The pull level
   and the driven level are equal, so no glitch occurs at the handoff. The
   core reset must be held at least tRP (200 ns) after the core supply is
   stable.
3. **First access.** The board guarantees device VCC and VCCQ ≥ 2.70 V
   by core-reset release. Measure the wait from the later of valid rails
   and RESET# high at the device. The 150 µs minimum also covers tRH
   (200 ns), tRPH (400 ns) and tCSHI (10 ns). Decision 0016 gives the
   earliest-access test and the observed reset-default shortfall.

## Consequences

- `spec/` edits: target-spec (ratification note, corner sets, rows 1, 8, 12),
  the README rider, pad-interface (C1 floor wording, the sequencing row, C2
  board requirement), decisions 0003, 0004, 0010 and 0013, and
  device-model-params (denominator).
- The recorded STA evidence is untouched. What changes is which reading
  grades.
- **Reopens** decision 0003 if neither rate closes (section 2), and decision
  0010 on a device-class change.
