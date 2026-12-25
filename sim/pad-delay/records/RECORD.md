# Foundry stand-in pad delay: cross-check only (issue #275)

**The 60-corner campaign has NOT been run. There is no min, max or spread here.** Foundry stand-in pad `sky130_fd_io__top_gpiov2`, not the I/O ring's own cell; PDK schematic SPICE view, without layout parasitics beyond what the cell view contains.

**Cross-check: 0 of 16 points inside the tolerance stated before the run, 16 outside it.**

To finish: submit every `../requests/<deck>.json` (the ten names without `xcheck-`) with `python3 flow/pad_delay.py sim <deck>`, then `python3 flow/pad_delay.py derive`.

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

The cause was not established. A likely one is that the timing files were
characterized with layout parasitics that this schematic view does not carry;
that was not tested. Until it is explained:

- no figure here is a pad delay to budget with, in particular not a minimum or
  a maximum;
- a spread taken from these figures may be too small or too large by an unknown
  amount, so it does not grade rows 11 or 12;
- the timing files remain the only figures for the slow and typical points.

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
