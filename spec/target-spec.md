# Target specification

Status: **ratified on merge under the reviewer keys**, by the operator's ruling
of 2026-12-06 (issue #2, option `b`), with **C1 as its single named rider**:
decision [0013](decisions/0013-ratification-with-c1-rider.md). "Proof" names
the testbench or analysis that
will establish the row. Those proofs are partly in place: pre-layout core
STA ([sim/hyperram/records/STA.md](../sim/hyperram/records/STA.md)), the
ngspice delay-chain campaign
([sim/delay-chain/records/RECORD.md](../sim/delay-chain/records/RECORD.md)),
pad-liberty STA
([sim/pad-sta/records/RECORD.md](../sim/pad-sta/records/RECORD.md)), the CT
benches ([verification/README.md](../verification/README.md)) and the
DRC/LVS/ERC and area records ([layout/records/](../layout/records/)). Each
record states what it establishes and under which assumptions; the open
questions below carry the current answers. CT results are model-relative:
the benches run against the behavioural device model at placeholder
parameters chosen for functional coverage, not the sourced values in
[device-model-params.md](device-model-params.md). Ratification makes no row
met: each row is met by its proof at its corners. Rows 1, 11, 12, 14 and 19 are
conditional on rider C1 at the claimed rate. A 25 MHz fallback pass leaves
C1 open for the 50 MHz target (decision 0013). Row 1 depends on C1 because
its pin SPICE consumes the device AC timings. The pin-level proofs of rows
6 and 10 also depend on C1. Decision
[0014](decisions/0014-ratification-review-clarifications.md) defines that
proof and the grading rules for strobe-domain timing.

## Corner sets (see decision 0004)

- **Core STA**: every `sky130_fd_sc_hd` liberty corner shipped by the pinned
  PDK (tt/ff/ss at the shipped voltage and temperature points) is run and
  recorded; **pass/fail is decided by the eight whose supply is inside
  1.62–1.98 V**, the rest are reported only (decision 0014). Those eight
  leave slow-process hot/low-voltage timing and operation above +100 °C
  ungraded by core STA. `clk` and
  `hb_rwds_i` are graded as asynchronous clock groups (decision 0014).
- **ngspice** (pads, delay element): process tt/ff/ss/fs/sf, temperature
  −40 … +125 °C (proposed in #2; recorded here as a decision, not an
  assumption), sampled −40/27/125 °C (decision
  [0004](decisions/0004-pvt-corner-set.md); mid sample kept by decision
  [0012](decisions/0012-corner-set-tie-breaks.md)). A simulation that includes
  a pad cell also crosses the two supplies, giving 75 named corners (decision
  0012).
- **Supply**: core 1.8 V ±10 % (1.62–1.98 V); I/O supply 2.97–3.60 V, nominal
  3.30 V, one rail shared by controller VDDIO and device VCC/VCCQ (decision 0014; decision
  [0010](decisions/0010-io-supply-window-bounded-by-device-vccq.md), amending
  0002: the upper bound is the device's VCCQ maximum). The I/O ring's own ±10 %
  window (2.97–3.63 V) is still proposed there and contains ours.

Abbreviations: **STA** = static timing, **SPICE** = ngspice campaign,
**CT** = cocotb testbench against the behavioural model, **REV** = review of a
written analysis.

| # | Parameter | Target | Fallback | Stretch | Proof | Corners |
|---|---|---|---|---|---|---|
| 1 | Bus clock | 50 MHz (conditional raw peak 100 MB/s) | 25 MHz (conditional raw peak 50 MB/s) | 100 MHz | STA + SPICE pad timing | all core + all ngspice |
| 1a | Clock output | single-ended CK, CK# not driven (decision 0001) | same | differential CK/CK# | REV + pad table | n/a |
| 2 | I/O voltage class | 3.3 V-class I/O (decision 0002, amended by [0010](decisions/0010-io-supply-window-bounded-by-device-vccq.md)) | — | 1.8 V-class devices | REV of pad cells vs [pad-interface.md](pad-interface.md) | I/O supply 2.97–3.60 V (decision 0010) |
| 3 | Command/address | 48-bit CA over 3 CK cycles (6 bytes, DDR) | same | same | CT checks the six byte values. Row 19 grades their timing at the device | n/a (functional) |
| 4 | Latency | reads and memory-space writes use configurable base counts 3–16 at 50 MHz, with variable or fixed doubled latency (row 10). Counts 3 and 16 remain open implementation gaps ([0017](decisions/0017-latency-within-cs-low-budget.md)) | fixed doubled latency at 25 MHz. Both modes target base counts 3–9. The doubled count-9 read currently exceeds the row 9 budget | same mode choices and rate limits | CT across the configuration range. Check first read launch and write sample from CA1 (0017), and the full row 9 pulse at each rate | functional + STA at 25/50 MHz |
| 5 | Bursts | linear, within the CS#-low limit and, for memory writes, the selected device's qualified word limit on each physical burst including each reissue | single word | wrapped bursts | CT and [device write-length qualification](decisions/0017-latency-within-cs-low-budget.md#write-length-in-the-cs-low-budget) | functional + clock-period corners for the burst budget |
| 6 | Write mask | after device release, controller drives a low RWDS preamble before initial latency ends, then the mask for each memory-write byte | whole-word memory writes with the same preamble | same | CT for mask behavior and [loaded-pin RWDS handoff and mask timing](#row-6-memory-write-rwds) under C1 | functional and all 75 pad corners at each claimed rate |
| 7 | Register space | read ID0 and read/write CR0 via the CA address-space bit. Write CR0 with one full 16-bit word at zero initial latency, with the controller's RWDS output disabled. Odd words ID1 and CR1 are unreachable. See [0015](decisions/0015-v1-register-access-consequences.md) for identification, refresh and low-power consequences of decision 0007 | read only | same | CT and [CR0 write pin check](#row-7-cr0-write) | functional |
| 8 | Reset / power-up | board holds RESET# low and CS# high before core power and releases core reset only with both device rails valid. The controller releases RESET# on the next clock. Keep CS# high for at least `max(configured interval, tVCS)` from the later of valid rails and RESET# high (tVCS = 150 µs, register default ≥ tVCS) | fixed interval | same | CT of earliest CS# fall at reset defaults and programmed intervals ([0016](decisions/0016-power-up-and-host-handshake.md)) | functional |
| 9 | Max CS-low time | controller ends a transaction before CS# exceeds the model's **`tCSM`** and reissues any remaining burst beats. The down-counter is sized from `tCSM`. The budget must fit a whole one-beat read and write at maximum doubled latency, including the device's bounded inter-word pause on reads ([0017](decisions/0017-latency-within-cs-low-budget.md)). The model default is **1.00 µs** (50 CK periods at 50 MHz, 25 at 25 MHz) on the *Industrial Plus* basis. [0011](decisions/0011-tcsm-thermal-basis.md) records the +125 °C coverage gap and reset-default failure | same | same | Review the [selected device's read behavior](decisions/0018-read-error-indication.md). CT measures the full CS#-low pulse and flags violations on single beats at the latency boundary, bursts and reissues, with worst-case permitted read pauses and reset-default coverage | functional + clock period corners; covered to +105 °C on the 0011 basis |
| 10 | RWDS extra latency | for reads and memory-space writes in variable mode, the controller samples device-driven RWDS on the rising core edge that launches CA[15:8] and doubles latency when RWDS is high. Fixed mode always doubles latency within the row 4 envelope. CR0 writes use the zero-latency transfer in row 7 | same | same | CT for latency selection. Check latest valid arrival and earliest change or release against flop setup and hold under C1 ([0014, H3](decisions/0014-ratification-review-clarifications.md#1-how-the-strobe-domain-timing-is-graded)) | functional and 25/50 MHz pin timing across the pad corners |
| 11 | Read capture | fixed, PVT-margined strobe delay; decision 0003 | 25 MHz with wider eye | calibrated delay line | SPICE + STA (see below) | all ngspice |
| 12 | Read-capture margin | ≥ 20 % of the nominal half-period (a fixed 2 ns at 50 MHz) setup and hold at the capturing flop after worst-corner delay spread; the half-period is the only denominator, and the 20 % figure is ratified as proposed (decision [0003](decisions/0003-read-capture.md)). The hold bound takes the half-period at its minimum (9 ns at 50 MHz, 45–55 % duty). The budget, and what it shows on current evidence, is decision [0014](decisions/0014-ratification-review-clarifications.md) | ≥ 20 % at 25 MHz (4 ns) | n/a | SPICE pad+delay sweep, then STA | all ngspice, all liberty |
| 13 | Calibration failure | not applicable in v1 (no calibration). If a later calibrated mode is added: fall back to the fixed tap and raise a status bit | same | status bit + interrupt | CT | functional |
| 14 | Write path | DDR outputs from the core clock; CK output is data-launch clock delayed by a quarter period (90°) for nominal eye centring. Grade each edge against the shortest beat and [the write-phase window](clock-phase-requirement.md) | CK = data launch clock, shift by one inverter chain | n/a | SPICE pad output timing + STA | all |
| 15 | Host interface | 32-bit pipelined Wishbone-class port. Accept one beat on each rising clock with `CYC & STB & !STALL`. Each accepted beat completes with one ACK cycle ([0016](decisions/0016-power-up-and-host-handshake.md)) | same | AXI-class | CT | functional |
| 16 | Host bursts | incrementing addresses. Hold the presented beat stable while STALL is high, advance on acceptance, and return completions in order without dropping beats | single beat | AXI bursts | CT | functional |
| 17 | Area | ≤ 0.10 mm² core (budget, ratified as proposed). [Routed core area](../layout/records/area.json) 0.08029 mm² | none | none | OpenROAD report | typ |
| 18 | Power | first-synthesis budget due. The [synthesis report](../sim/hyperram/records/synth-stat.json) gives 10.48 nW cell leakage at the [typical corner](../flow/synthesize-hyperram.json). Total controller power and a numeric budget remain open | — | — | OpenROAD / ngspice. Record frequency, load, workload and switching activity with internal, switching and leakage power at each corner, then set the budget by decision record | typ + ff hot |
| 19 | Timing at the pins | meet setup and hold including pads, with CA valid on every DQ lane at all six CK edges for reads and writes | — | — | STA and loaded-pin SPICE at the claimed rate ([0014, CA check](decisions/0014-ratification-review-clarifications.md#commandaddress-timing-at-the-device-row-19)) | all |
| 20 | Physical verification | zero DRC violations in the declared deck scope and a matching LVS comparison of the routed core to its reference netlist | — | — | `klt` reports bound to the routed inputs, with coverage exclusions and warning dispositions recorded ([acceptance below](#row-20-physical-verification)) | n/a |

Row 1 assumes two bytes per CK period on the 8-bit DDR bus. The raw peaks
exclude CA, latency and CS# gaps and depend on timing closure at the loaded
pins. The routed trace misses the CK duty limit at the target rate.
[Decision 0014](decisions/0014-ratification-review-clarifications.md)

The v1 interface is intended for linear transfers such as sequential buffer
reads and writes. A host that needs a critical-word-first cache-line fill must
split the fill into linear requests at the wrap boundary. See
[decision 0015](decisions/0015-v1-register-access-consequences.md) for workloads
that require ID1 or CR1.

Before enabling memory reads, verify from the selected device's documentation
that it cannot signal a read error by holding RWDS low in the mode and address
range in use. A device that can signal that error, or whose behavior is
undocumented, is unqualified for v1 reads in that configuration. For a
supported device, establish the maximum normal inter-word pause and check it
at the configured rate, latency and CS# budget, including between the two
halves of a 32-bit beat and on burst reissues. Continuous data requires a
device guarantee. [Device qualification](decisions/0018-read-error-indication.md) · [Pause budget](decisions/0017-latency-within-cs-low-budget.md#read-pauses-in-the-cs-low-budget)

### Row 6 memory-write RWDS

During CA the device drives the latency indication and the controller keeps
`hb_rwds_oe` low. After the device releases RWDS, the controller drives a
valid low at the device **before** the end of initial latency, including
when the first byte is masked. Figure 9.7 allows the preamble during the
final latency clock and Table 9.5 gives tDMV a minimum of 0 ns.
[HyperBus Rev. \*H, §3.3, figs. 9.7–9.8](device-model-params.md#source-and-provenance)

Grade the loaded-pin handoff under [C1](decisions/0014-ratification-review-clarifications.md#3-c1-acceptance)
at each claimed rate across all 75 pad corners and the device conditions
applicable to the board configuration. Use a common time reference at the
device and bound both intervals:

1. From the **final falling CA CK edge** (edge 6 at the device), add the
   applicable maximum tDSZ to find the latest device release. The controller's
   earliest turn-on at its pad, including minimum pad-enable delay, must be
   at or after that release. Include CK propagation and the loaded CK crossing
   at the device when relating the two times.
2. Include maximum pad-enable delay, RWDS propagation and settling at the
   actual board load to find the latest time the actively driven RWDS reaches
   device VIL(max). It must reach valid low before the earliest end of initial
   latency (falling CK edge `4 + 2L` at the device) and meet the applicable
   tDMV setup interval.
   Check both intervals with the applicable voltage, temperature, load,
   loaded CK slew, threshold uncertainty and clock variation. The 6 ns
   maximum tDSZ in the 100 MHz column is subject to the source's AC test
   conditions. Use an applicable device bound for the actual waveform and
   load.

Exercise single and doubled latency (variable RWDS low/high and fixed).
For each, mask and unmask byte A. In CT, check the drive sequence, the
low preamble with controller ownership, and RWDS high for masked bytes
and low for enabled bytes. Initialize the destination and check which
bytes changed. The functional mask test runs independently of C1.
At the loaded pins also check mask setup and hold around the sampling
edges in [0017](decisions/0017-latency-within-cs-low-budget.md#pin-reference-for-the-first-byte).

At 50 MHz, base 6 and `wb_sel = 4'b1101`, the current RTL first enables
RWDS high with byte A on edge 13 (single) or 25 (doubled). It omits the
driven-low preamble in both cases. The existing
[mask bench](../verification/ctrl/test_row06_write_mask.py) checks stored
bytes. [Memory-write preamble repair #258](https://github.com/2AMLogic/sky130-hyperram-ctrl/issues/258)
tracks the RTL and pin regression.

### Row 7 CR0 write

The controller ignores the device's CA latency indication for a CR0 write.
It sends the high and low bytes of the full word on the next rising and
falling CK edges immediately after the six CA bytes. Keep the controller's
RWDS output disabled while CS# is low. The device drives RWDS during CA and
may hold it low or release it during the data transfer. Both bytes are
written unmasked. [HyperBus Rev. \*H, §3.4, p. 16](device-model-params.md#source-and-provenance)

For each CA indication (RWDS low and high), check that the controller drives
exactly two data bytes on the first two CK edges after CA, that they form the
requested 16-bit value, and that `hb_rwds_oe` stays low from CA through both
data bytes. Check register readback as well.

The pin check has an open RTL gap. Zero-delay Icarus traces at 25 and 50 MHz
for a CR0 write of `0x8F17` show `hb_rwds_oe` low for all six CA bytes
and high with RWDS driven low on both data bytes, for either CA indication.
The [write state](../rtl/hyperram_ctrl/hr_cmd_fsm.v#L165-L176) enables the
output for register write data. The [device model](../verification/hyperram_model/model.py#L334-L339)
ignores the mask for register writes, so the
[readback bench](../verification/ctrl/test_row07_register_space.py#L25-L36)
can pass with incorrect RWDS ownership.

### Row 20 physical verification

Grade the routed core with the pinned `klt` flows. Bind the DRC report and LVS
extraction to the GDS being graded and the LVS report to its extracted and
reference netlists. Record the DRC deck scope, layers without rules, and skipped
and unmodeled rules. Explain why each skipped group is inapplicable or what
other evidence covers it. For LVS, require zero comparison errors and matching
power connectivity within the declared extraction scope. Record which cells
were abstracted and justify each warning against the reference and layout.

The committed DRC run records zero violations in the executed SKY130 rules.
It lists 18 stream layers without deck rules and 48 skipped rules, all
tagged `no_applicable_geometry`. The result covers only the rules that ran.
[DRC report](../layout/records/drc.report.json)

The committed LVS run matches signal and checked power connectivity at the
abstracted standard-cell level. Its two topology warnings record the
deliberate pruning of five power-only cell types (fillers and tap cells)
before the signal comparison and the anchoring of 165 top-level pins by
name to detect boundary swaps. The extraction excludes standard-cell
internals and the dropped substrate port.
[LVS report](../layout/lvs/records/report.json) · [Extraction scope and warnings](../manifests/README.md#item-4-lvs)

## Open questions (answers or experiments)

**(a) Does OpenROAD STA see through the pad cells?** *Answered: yes for the
delay arcs — with a corner-coverage gap* ([evidence record](../sim/pad-sta/records/RECORD.md),
2026-11-14). The pinned PDK ships `sky130_fd_io` liberty views
(649 `.lib` files; inventory with sha256 in the record), and OpenROAD's
embedded OpenSTA reports real combinational arcs through the pad instance in
both directions (`OUT -> PAD`, `PAD -> IN`) at the corners tried. But of the
21 `top_gpiov2` corners shipped, exactly two fall inside decision 0002's
3.3 V ±10 % window (a typical and a slow one) and none is a fast corner, so
liberty yields a slow/max pad delay at the ratified supply but no fast/min
counterpart: the min/max spread row 12 needs still requires the ngspice
characterization in rows 11/14. Until that campaign lands, any pad delay
taken from SPICE as a fixed min/max budget applied to STA I/O constraints
must be stated in each timing result. The pinned `klt` 0.8.0 cannot drive
this experiment (it cannot load a second liberty/LEF for a macro cell and
silently ignores the unsupported request field), so the record carries the
committed OpenROAD session driver as its reproduction path and the gap is
filed on `2AMLogic/klayout-tools`.
*Note, as of `klt` 0.9.2, 2026-11-23:* the pin is now 0.9.2, which honours
`macros[]` and completes the probe (`sim/pad-sta/records/klt-0.9.2-attempt/response-probe4-default.json`);
the committed OpenROAD session driver remains the record's reproduction path.
That probe used a fast pad library outside the ratified 3.3 V ±10 % window, so
the fast/min-corner coverage gap above is not closed by it. See
[decision 0009](decisions/0009-pad-sta-tool-support-at-klt-0.9.2.md).

**(b) Delay-chain monotonicity across PVT.** *Answered for the on-chip chain
(schematic level), 2026-11-14.* The ngspice campaign over the 16-cell
`sky130_fd_sc_hd__dlygate4sd3_1` chain with its committed tap loads, across
the full decision-0004 corner set (process tt/ff/ss/fs/sf, −40/27/125 °C,
1.62/1.80/1.98 V; 45 corners, every one simulated) is **monotonic in tap
count at every corner, rise and fall**, with a per-tap min/max spread of
≈2.63–3.03 across corners; tap 7 spans ≈4.1–11.0 ns on rising edges. Row 12
grades capture against the 9 ns minimum beat at 50 MHz. Record:
[sim/delay-chain/records/RECORD.md](../sim/delay-chain/records/RECORD.md)
(raw `klt sim` report committed beside it). The figures are schematic-level:
the cell netlist carries no parasitics of any kind, so layout RC is still
owed a post-layout (`klt pex`) confirmation. Decision 0003's monotonicity
precondition is met for the on-chip chain; the other half of this
experiment — the min/max ratio at the *chosen* tap leaving the row 12
margin — still waits on the pad question (a) and the tap choice, and no row
is marked met here. If a parasitic-inclusive run contradicts this record,
the record is superseded, not the margin relaxed.

**(c) Device timing parameters**: see [device-model-params.md](device-model-params.md).
