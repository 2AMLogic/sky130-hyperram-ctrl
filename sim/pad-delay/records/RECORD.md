# Foundry stand-in pad delay: cross-check failed, no min/max (issue #275)

**The 60-corner campaign has NOT been run. There is no min, max or spread here.** Foundry stand-in pad `sky130_fd_io__top_gpiov2`, not the I/O ring's own cell; PDK schematic SPICE view, without layout parasitics beyond what the cell view contains.

**Cross-check: 0 of 16 points inside the tolerance stated before the run, 16 outside it. It fails at 16 of 16 points.**

The campaign is not run from this bench while the cross-check fails, and `derive` refuses to publish its table: no min, max, spread or `e_pad` figure exists.

7 of 7 probes are recorded. 0 of 4 probe results at cross-check points are inside the tolerance. The largest change from the committed figure among them is -0.0001 ns (probe-plain, out_pad rise, 10 pF). Probes that load the analog-access pins with 5 pF each move the delay by +0.7020 ns (out_pad rise); +1.2469 ns (out_pad fall); -0.0017 ns (pad_in rise); +0.0018 ns (pad_in fall). Schematic minus timing file at the OUT -> PAD table's own load index points: 0.01 pF rise -1.4187 ns; 0.01 pF fall -1.5724 ns; 89.1872 pF rise -2.4856 ns; 89.1872 pF fall -1.9972 ns. No delay could be read for probe-out-load550 at 550 pF, out_pad rise: pad_rise: 0 threshold crossings in 40-70 ns, against 40.4148 ns in the timing file; probe-out-load550 at 550 pF, out_pad fall: pad_fall: 0 threshold crossings in 70-100 ns, against 21.9822 ns in the timing file.

## Conditions and assumptions

- **SPICE view:** `sky130A/libs.ref/sky130_fd_io/spice/sky130_fd_io.spice`, `.SUBCKT
  sky130_fd_io__top_gpiov2` (line 7124), open_pdks
  `f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7` under `~/.ciel` (a `~/.volare` copy
  can differ and was not used), file sha256
  `2d8d0ee868fa7c16c5cb3837ad92ea058ac430716374d2553b8b05e390f7d47f`. Device
  models: `libs.tech/ngspice/sky130.lib.spice` at the corner's process section.
  On the batch fleet the include is resolved on the runner and `klt` 0.9.2 does
  not hash it.
- **Control pins** (as `sim/pad-sta/records/RECORD.md`, assumption 2):

  | pin | output direction | input direction |
  |---|---|---|
  | `OE_N` | 0 (stimulus in the enable/disable decks) | vccd |
  | `INP_DIS` | vccd | 0 |
  | `DM[2:0]` | 110 | 001 |
  | `SLOW`, `IB_MODE_SEL`, `VTRIP_SEL`, `HLD_OVR` | 0 | 0 |
  | `HLD_H_N`, `ENABLE_VDDA_H`, `ENABLE_VSWITCH_H` | vddio | vddio |
  | `ENABLE_H` | ramps 0 to vddio at 5-6 ns | same |
  | `ENABLE_VDDIO` | vccd | vccd |
  | `ENABLE_INP_H`, `ANALOG_EN/SEL/POL`, `AMUXBUS_A/B` | 0 | 0 |

  `VCCD`/`VCCHIB` = vccd; `VDDIO`/`VDDIO_Q`/`VDDA`/`VSWITCH` = vddio; all VSS = 0.
  `ENABLE_H` is ramped, not held, so that the control latches see a power-up
  edge; this is the one difference from the STA ties.
- **Delay:** 50 % of the input's rail to 50 % of the output's rail (the timing
  files' thresholds). `OUT` 20-80 % time 0.26 ns, `PAD` input 1.0 ns, `IN` load
  0.0519797 pF.
- **Enable / disable:** 1 kohm from `PAD` to the rail opposite the driven level.
  Enable ends at 50 % of vddio. Disable ends when `PAD` passes 80 % (was driving
  1) or 20 % (was driving 0) of vddio. The disable figure includes the RC of the
  termination and the load; it is a bench figure and is not comparable with the
  timing files' three-state arcs, which were not cross-checked. "rise"/"fall"
  name the direction `PAD` moves.
- **Corners:** `../corners.json`, 60 points: tt/ff/ss/fs/sf x -40/27/125 C x
  vccd 1.62/1.98 V x vddio 2.97/3.63 V. Nominal supplies are not sampled.
- **One pad per deck.** A deck with four pad instances on shared rails aborted
  at tt with `Transient op failed, timestep too small` (ngspice 47); single-pad
  decks all found an operating point.
- **Probes** (below): the same bench, one corner (`xcheck_tt`) and one pad per
  deck, run locally with `--backend local`; the timing file's figures at its
  own load index points are read from the same file as the cross-check's.

## Cross-check: tolerance and reading

The tolerance, `max(0.30 ns, 15 %)` per point, was committed with the corner list
in `43a343d`, before the cross-check and the campaign ran (one typical-corner
`OUT -> PAD` probe at 10 pF had been seen). The eight cross-check runs were
single-corner `--backend local` runs.

**The SPICE view does not reproduce the timing files.** It is faster at every
point: `OUT -> PAD` by 1.2-1.6 ns at tt and 1.8-2.2 ns at ss, `PAD -> IN` by
0.33-0.40 ns at tt and 0.59-0.67 ns at ss. The load index rule (external load
plus the pad's own 1.117 pF pin capacitance) does not decide the result: indexing
by external load alone moves the `OUT -> PAD` references by about 0.11 ns.

The cause is not established. The probes below rule out the bench and the
unconnected analog-access pins, and place the difference in the cell's own
delay; whether the timing files were characterized from a netlist with layout
parasitics that this schematic view does not carry stays untested, because the
public PDK has no such view. Until it is explained:

- no figure here is a pad delay to budget with, in particular not a minimum or
  a maximum;
- a spread taken from these figures may be too small or too large by an unknown
  amount, so it does not grade rows 11 or 12;
- the timing files remain the only figures for the slow and typical points;
- the 60-corner campaign is not run from this bench: `derive` refuses to
  publish its table while the cross-check fails.

## Probes: what was tested and what was not (2026-12-25)

Seven single-corner local runs at the `xcheck_tt` point (tt / 25 C / 1.80 V /
3.30 V), each with the timing file's figure for the same arc, edge and load
beside it (RECORD.md, "Probes of the discrepancy"; circuits in `../probes/`,
reports in `probe-*.report.json`). They are generated with the decks, run one
at a time with `python3 flow/pad_delay.py sim <probe>`, and recorded under
their own names: nothing here replaces a cross-check figure, and `sim` refuses
to run over a recorded report.

- **Standalone deck, `probe-plain`.** A complete deck with the model section,
  the temperature, the supplies, the analysis and the 50 % thresholds written
  out, run verbatim, so that none of klt's corner wrapper or crossing
  extraction stands between the circuit and ngspice (ngspice's own output is
  `probe-plain.ngspice.txt`). It reproduces the committed `OUT -> PAD` figures
  at 10 pF to 0.0001 ns.
- **Table reading, no run.** Read from
  `sky130_fd_io__top_gpiov2_tt_tt_025C_1v80_3v30.lib` itself: input and
  output thresholds 50 % and slew thresholds 20-80 %, as the bench assumes;
  `index_2` of `OUT -> PAD` starts at 1.12721 pF, the lowest load (0.01 pF)
  plus the file's 1.117215 pF PAD pin capacitance, as the committed load index
  rule assumes; one `PAD -> IN` table under `!IB_MODE_SEL & !VTRIP_SEL` and
  one `OUT -> PAD` table under `!OE_N & DM[2] & DM[1] & !DM[0] & !SLOW`, the
  bench's ties. The file names HSPICE as its simulator and does not say which
  netlist it was characterized from.
- **Analog-access pins, `probe-analog-tie`, `probe-analog-load`,
  `probe-analog-load-in`.** Inside the cell `PAD_A_NOESD_H` is a short to PAD
  and `PAD_A_ESD_0_H`/`PAD_A_ESD_1_H` sit behind two `res75only_small`
  resistors each. Shorting all three to PAD changes nothing. 5 pF from each to
  ground, far more than an unconnected pin carries, moves `OUT -> PAD` by less
  than 15 pF directly on PAD would (two of the three loads sit behind
  resistors), leaves it still below the timing file's figure at 10 pF, and
  leaves `PAD -> IN` unchanged, because there PAD is driven by a source. The
  timing file lists no capacitance on these pins.
- **Load index points, `probe-out-load0p01`, `probe-out-load89`,
  `probe-out-load550`.** The timing file's own lowest, second-highest and
  highest load index points, outside the cross-check and without its
  tolerance. At the lowest (0.01 pF) the schematic view is faster by about
  what it is at 5-20 pF, so the difference is not a load effect. At the
  second-highest (89.2 pF) the timing file's rise is slower than its fall,
  and at the highest (550 pF) it puts rise at 40.4 ns and fall at 22.0 ns,
  where the schematic view has rise and fall nearly equal at 89.2 pF and, at
  550 pF, no 50 % crossing inside the committed 30 ns stimulus; that point is
  recorded as `no delay`, not as a figure.

**Ruled out:** an error in the bench (corner wrapper, crossing extraction,
port order, control ties, thresholds, index semantics); the unconnected
analog-access pins; the PAD load as the origin of the difference.

**Not tested, still candidates:** the netlist the timing file was
characterized from, and with it the layout parasitics of the driver and its
pre-driver (the PDK ships the schematic SPICE view and the wrapper's CDL only,
and `sky130_fd_io__com_pad` is an empty subcircuit, so an extracted view would
have to be made first); the device models the foundry used; the other `DM` and
`SLOW` drive modes, which the cross-check does not cover; the same probes at
`xcheck_ss`.

A bench that passes the cross-check at all 16 points under the committed
tolerance is what would let the campaign run; none of these probes is one.

## Cross-check against the timing files

| point | arc | edge | load_pf | liberty_slew_ns | liberty_load_index_pf | spice_ns | liberty_ns | diff_ns | limit_ns | result |
|---|---|---|---|---|---|---|---|---|---|---|
| xcheck_tt | out_pad | rise | 5 | 0.2600 | 6.1172 | 2.7970 | 4.0779 | -1.2808 | 0.6117 | FAIL |
| xcheck_tt | out_pad | fall | 5 | 0.2600 | 6.1172 | 2.9306 | 4.2422 | -1.3115 | 0.6363 | FAIL |
| xcheck_tt | out_pad | rise | 10 | 0.2600 | 11.1172 | 3.1837 | 4.5623 | -1.3787 | 0.6843 | FAIL |
| xcheck_tt | out_pad | fall | 10 | 0.2600 | 11.1172 | 3.4874 | 4.8596 | -1.3721 | 0.7289 | FAIL |
| xcheck_tt | out_pad | rise | 20 | 0.2600 | 21.1172 | 3.8201 | 5.3981 | -1.5780 | 0.8097 | FAIL |
| xcheck_tt | out_pad | fall | 20 | 0.2600 | 21.1172 | 4.5307 | 5.7395 | -1.2087 | 0.8609 | FAIL |
| xcheck_tt | pad_in | rise | n/a | 1.0000 | 0.0520 | 1.0897 | 1.4240 | -0.3342 | 0.3000 | FAIL |
| xcheck_tt | pad_in | fall | n/a | 1.0000 | 0.0520 | 1.2311 | 1.6277 | -0.3966 | 0.3000 | FAIL |
| xcheck_ss | out_pad | rise | 5 | 0.2600 | 6.1630 | 4.4591 | 6.2499 | -1.7909 | 0.9375 | FAIL |
| xcheck_ss | out_pad | fall | 5 | 0.2600 | 6.1630 | 4.4953 | 6.3929 | -1.8976 | 0.9589 | FAIL |
| xcheck_ss | out_pad | rise | 10 | 0.2600 | 11.1630 | 5.0551 | 7.0077 | -1.9527 | 1.0512 | FAIL |
| xcheck_ss | out_pad | fall | 10 | 0.2600 | 11.1630 | 5.2597 | 7.2349 | -1.9752 | 1.0852 | FAIL |
| xcheck_ss | out_pad | rise | 20 | 0.2600 | 21.1630 | 5.9587 | 8.1784 | -2.2197 | 1.2268 | FAIL |
| xcheck_ss | out_pad | fall | 20 | 0.2600 | 21.1630 | 6.7064 | 8.5082 | -1.8018 | 1.2762 | FAIL |
| xcheck_ss | pad_in | rise | n/a | 1.0000 | 0.0520 | 1.5671 | 2.1525 | -0.5854 | 0.3229 | FAIL |
| xcheck_ss | pad_in | fall | n/a | 1.0000 | 0.0520 | 1.7889 | 2.4557 | -0.6669 | 0.3684 | FAIL |

## Probes of the discrepancy

Single-corner local runs at `xcheck_tt`. `spice_ns` is the probe's delay; `baseline_ns` is the committed cross-check figure at the same point and `shift_ns` the probe minus it; `liberty_ns` is the timing file's figure and `diff_ns` the probe minus it. Only a probe that leaves the PAD load as the cross-check lists it gets the committed tolerance; a probe at one of the timing file's own load index points, or one that puts capacitance on the analog-access pins and so changes the PAD load, carries the timing file's figure as information only. Each probe's circuit is in `../probes/`, its report in `probe-*.report.json` and, for the standalone deck, ngspice's own output in `probe-plain.ngspice.txt`.

| probe | tests | arc | edge | load_pf | spice_ns | baseline_ns | shift_ns | liberty_ns | diff_ns | limit_ns | result |
|---|---|---|---|---|---|---|---|---|---|---|---|
| probe-analog-tie | analog-access pins shorted to PAD | out_pad | rise | 10 | 3.1837 | 3.1837 | 0.0000 | 4.5623 | -1.3787 | 0.6843 | FAIL |
| probe-analog-tie | analog-access pins shorted to PAD | out_pad | fall | 10 | 3.4875 | 3.4874 | 0.0000 | 4.8596 | -1.3721 | 0.7289 | FAIL |
| probe-analog-load | 5 pF from each analog-access pin to ground | out_pad | rise | 10 | 3.8856 | 3.1837 | 0.7020 | 4.5623 | -0.6767 | n/a | PAD load changed |
| probe-analog-load | 5 pF from each analog-access pin to ground | out_pad | fall | 10 | 4.7344 | 3.4874 | 1.2469 | 4.8596 | -0.1252 | n/a | PAD load changed |
| probe-analog-load-in | 5 pF from each analog-access pin to ground | pad_in | rise | n/a | 1.0880 | 1.0897 | -0.0017 | 1.4240 | -0.3359 | n/a | PAD load changed |
| probe-analog-load-in | 5 pF from each analog-access pin to ground | pad_in | fall | n/a | 1.2330 | 1.2311 | 0.0018 | 1.6277 | -0.3947 | n/a | PAD load changed |
| probe-out-load0p01 | the timing file's lowest load index point (1.12721 pF) | out_pad | rise | 0.0100 | 1.7744 | n/a | n/a | 3.1931 | -1.4187 | n/a | not a cross-check point |
| probe-out-load0p01 | the timing file's lowest load index point (1.12721 pF) | out_pad | fall | 0.0100 | 1.8830 | n/a | n/a | 3.4554 | -1.5724 | n/a | not a cross-check point |
| probe-out-load550 | the timing file's highest load index point (551.117 pF) | out_pad | rise | 550 | n/a | n/a | n/a | 40.4148 | n/a | n/a | no delay: pad_rise: 0 threshold crossings in 40-70 ns |
| probe-out-load550 | the timing file's highest load index point (551.117 pF) | out_pad | fall | 550 | n/a | n/a | n/a | 21.9822 | n/a | n/a | no delay: pad_fall: 0 threshold crossings in 70-100 ns |
| probe-out-load89 | the timing file's second-highest load index point (90.3044 pF) | out_pad | rise | 89.1872 | 7.9530 | n/a | n/a | 10.4386 | -2.4856 | n/a | not a cross-check point |
| probe-out-load89 | the timing file's second-highest load index point (90.3044 pF) | out_pad | fall | 89.1872 | 7.8514 | n/a | n/a | 9.8486 | -1.9972 | n/a | not a cross-check point |
| probe-plain | complete standalone deck, run verbatim | out_pad | rise | 10 | 3.1836 | 3.1837 | -0.0001 | 4.5623 | -1.3787 | 0.6843 | FAIL |
| probe-plain | complete standalone deck, run verbatim | out_pad | fall | 10 | 3.4874 | 3.4874 | 0.0000 | 4.8596 | -1.3722 | 0.7289 | FAIL |
