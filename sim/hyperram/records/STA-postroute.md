# Post-route multi-corner STA of the routed DEF + SPEF, RWDS strobe clock declared (issue #172)

`make hyperram-sta-postroute` -> [`sta-postroute.json`](sta-postroute.json) (clocks left **related**) and [`sta-postroute-async.json`](sta-postroute-async.json) (the same request with `clk` and `hb_rwds_i` in asynchronous `clock_groups`), the unmodified `klt sta` responses. Requests: [`flow/sta-hyperram-postroute.json`](../../../flow/sta-hyperram-postroute.json) and [`flow/sta-hyperram-postroute-async.json`](../../../flow/sta-hyperram-postroute-async.json) -- `def` + `spef` mode on `layout/records/hyperram_ctrl.def` and `layout/records/hyperram_ctrl.spef`, `constraints.propagated_clock: true`, and `constraints.clocks` declaring `clk` (primary; target-spec row 1) **and** `hb_rwds_i` at the same 20.0 ns, so the strobe propagates through the `hr_tap_delay` chain to the `u_cap/` capture flops; all 16 shipped `sky130_fd_sc_hd` corners in one round trip per reading.

- DEF: `layout/records/hyperram_ctrl.def`, sha256:c9e7e33779bf21bd66b2eb373d0c6d5e4ad79966772e7e95eb816e0f33e7ed33.
- SPEF: `layout/records/hyperram_ctrl.spef`, sha256:d76f8425be517f6246fa34ef3e18b61bab36e7add88ba5f62944a2f43dacf08d.
- Engine: openroad 26Q3-1510-g6cb3f2b704; klt 0.9.2; PDK open_pdks f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7.
- `hyperram_ctrl`, status `ok`, `geometry_source: routed`, `clock_mode: propagated`, and `timing_status: constrained` at every corner of both readings.

## What was assumed

Read out of the responses, not asserted here:

- **Propagated clock** (`clock_mode: "propagated"`) on both declared clocks: hold/removal includes the clock-tree insertion delay and skew the DEF carries, and, for the strobe, the `hr_tap_delay` chain it propagates through. The latency evidence block reports a worst network latency of 2.064859 ns and a `clock_sinks` field of 5 -- which equals the length of its own `clock_sinks_sample` (u_cap/_934_/CLK, u_cap/_906_/CLK, u_out/_22_/CLK, u_out/_27_/CLK, _405_/CLK), so it is the sample size, **not** the design's sink count (the routed DEF has hundreds of flops), reported as klayout-tools#7417.
- **Routed geometry, real parasitics to the extent the SPEF annotated** (`def_path` and `spef_path` name the committed `layout/records/hyperram_ctrl.def` / `layout/records/hyperram_ctrl.spef`). The SPEF session names 2384 of 2402 design nets (`annotation_complete: false`) -- the gaps are named below.
- **Two clocks, relationship unsettled.** `clk` is primary; `hb_rwds_i` is declared as a second clock at the same period so the capture domain is timed rather than unclocked. Whether the strobe domain is synchronous, asynchronous, or something phase-specific to the read burst is decision **C4 in #2**, not this record's: the two responses are the **related** reading (cross-domain paths timed as synchronous -- conservative) and the **asynchronous** reading (they are not timed at all). **Every number below is provisional on whichever of those two assumptions it sits beside, pending #2.**
- **No I/O delays.** The draft spec states no setup/hold figure for any port relative to `clk` (its boundary figures -- tIS/tIH, tCSS, tCKD -- are HyperBus-pin-to-HyperBus-pin numbers, not core-clock numbers), so none is guessed: every input and output is left unconstrained and counted below. A scalar default is not an option either: the pinned klt applies I/O delays relative to the primary clock only, would land one on `hb_rwds_i` itself, and cannot express a DQ input delay relative to the strobe clock at all (klayout-tools#7399).
- **No false paths.** `constraints.false_path_from` is deliberately absent; hiding the capture path is what this record exists not to do.

## Corners inside the ratified supply window (graded)

Decision 0004 puts the core supply at 1.8 V +/- 10 %, i.e. 1.62-1.98 V. Unlike `make hyperram-sta`, this target does **not** fail on a negative slack at these 8 corners: under an unsettled clock relationship a failing cross-domain path is a finding for the ratifier and a filed design-iteration issue, not a gate to relax the request against. Each negative below is linked. The `fmax (MHz)` column is OpenSTA's own extrapolation over the `clk` domain, reported as the response carries it and graded by nothing here.

**Related-clocks reading** (cross-domain paths timed as synchronous):

| corner | supply (V) | worst setup (ns) | worst hold (ns) | setup viol. endpoints | setup TNS (ns) | hold viol. endpoints | hold TNS (ns) | fmax (MHz) | status |
|---|---|---|---|---|---|---|---|---|---|
| `ff_100C_1v65` | 1.65 | 0.30097 | -0.52909 | 0 | 0 | 1 | -0.52909 | 560.28 | constrained |
| `ff_100C_1v95` | 1.95 | 2.50639 | -0.42827 | 0 | 0 | 1 | -0.42827 | 707.476 | constrained |
| `ff_n40C_1v65` | 1.65 | -0.39077 | -0.57276 | 28 | -6.66536 | 1 | -0.57276 | 515.85 | constrained |
| `ff_n40C_1v76` | 1.76 | 1.14265 | -0.50317 | 0 | 0 | 1 | -0.50317 | 590.697 | constrained |
| `ff_n40C_1v95` | 1.95 | 2.8314 | -0.42363 | 0 | 0 | 1 | -0.42363 | 709.802 | constrained |
| `ss_n40C_1v76` | 1.76 | -6.32002 | -1.00459 | 36 | -204.014 | 1 | -1.00459 | 281.228 | constrained |
| `tt_025C_1v80` | 1.80 | -1.23207 | -0.63631 | 36 | -30.7086 | 1 | -0.63631 | 461.364 | constrained |
| `tt_100C_1v80` | 1.80 | -1.52123 | -0.63012 | 36 | -41.561 | 1 | -0.63012 | 470.08 | constrained |

**Asynchronous-clock-groups reading** (cross-domain paths not timed):

| corner | supply (V) | worst setup (ns) | worst hold (ns) | setup viol. endpoints | setup TNS (ns) | hold viol. endpoints | hold TNS (ns) | fmax (MHz) | status |
|---|---|---|---|---|---|---|---|---|---|
| `ff_100C_1v65` | 1.65 | 9.40407 | 0.29815 | 0 | 0 | 0 | 0 | 560.28 | constrained |
| `ff_100C_1v95` | 1.95 | 9.58883 | 0.23784 | 0 | 0 | 0 | 0 | 707.476 | constrained |
| `ff_n40C_1v65` | 1.65 | 9.01615 | 0.30137 | 0 | 0 | 0 | 0 | 515.85 | constrained |
| `ff_n40C_1v76` | 1.76 | 9.19574 | 0.26581 | 0 | 0 | 0 | 0 | 590.697 | constrained |
| `ff_n40C_1v95` | 1.95 | 9.3906 | 0.22475 | 0 | 0 | 0 | 0 | 709.802 | constrained |
| `ss_n40C_1v76` | 1.76 | 9.08937 | 0.55683 | 0 | 0 | 0 | 0 | 281.228 | constrained |
| `tt_025C_1v80` | 1.80 | 9.40771 | 0.35748 | 0 | 0 | 0 | 0 | 461.364 | constrained |
| `tt_100C_1v80` | 1.80 | 9.44165 | 0.36497 | 0 | 0 | 0 | 0 | 470.08 | constrained |

### Per-clock worst paths (in-window corners)

The response reports one worst row per path group without naming the group; the split below attributes each row by capture register -- an endpoint under `u_cap/` is the strobe (`hb_rwds_i`) domain, every other endpoint the `clk` domain -- with the related reading's rows before the asynchronous reading's, setup before hold within each:

| corner | clock | side | worst path | slack (ns) |
|---|---|---|---|---|
| `ff_100C_1v65` | `clk` | setup (related) | `u_cap/_860_/Q` -> `_524_/D` | 0.30097 |
| `ff_100C_1v65` | `hb_rwds_i` | setup (related) | `u_cap/_953_/Q` -> `u_cap/_862_/D` | 9.40407 |
| `ff_100C_1v65` | `clk` | hold (related) | `hb_rwds_i` -> `u_fsm/_2240_/D` | -0.52908 |
| `ff_100C_1v65` | `hb_rwds_i` | hold (related) | `u_cap/_948_/Q` -> `u_cap/_947_/D` | 0.39028 |
| `ff_100C_1v65` | `clk` | setup (async) | `u_out/_42_/Q` -> `u_out/_22_/D` | 9.71322 |
| `ff_100C_1v65` | `hb_rwds_i` | setup (async) | `u_cap/_953_/Q` -> `u_cap/_862_/D` | 9.40407 |
| `ff_100C_1v65` | `hb_rwds_i` | hold (async) | `u_cap/_934_/Q` -> `u_cap/_938_/D` | 0.29815 |
| `ff_100C_1v95` | `clk` | setup (related) | `u_cap/_860_/Q` -> `_524_/D` | 2.50639 |
| `ff_100C_1v95` | `hb_rwds_i` | setup (related) | `u_cap/_953_/Q` -> `u_cap/_862_/D` | 9.58883 |
| `ff_100C_1v95` | `clk` | hold (related) | `hb_rwds_i` -> `u_fsm/_2240_/D` | -0.42827 |
| `ff_100C_1v95` | `hb_rwds_i` | hold (related) | `u_cap/_948_/Q` -> `u_cap/_947_/D` | 0.31665 |
| `ff_100C_1v95` | `clk` | setup (async) | `u_out/_42_/Q` -> `u_out/_22_/D` | 9.77224 |
| `ff_100C_1v95` | `hb_rwds_i` | setup (async) | `u_cap/_953_/Q` -> `u_cap/_862_/D` | 9.58883 |
| `ff_100C_1v95` | `hb_rwds_i` | hold (async) | `u_cap/_934_/Q` -> `u_cap/_938_/D` | 0.23784 |
| `ff_n40C_1v65` | `clk` | setup (related) | `u_cap/_860_/Q` -> `_524_/D` | -0.39077 |
| `ff_n40C_1v65` | `hb_rwds_i` | setup (related) | `u_cap/_953_/Q` -> `u_cap/_862_/D` | 9.01615 |
| `ff_n40C_1v65` | `clk` | hold (related) | `hb_rwds_i` -> `u_fsm/_2240_/D` | -0.57275 |
| `ff_n40C_1v65` | `hb_rwds_i` | hold (related) | `u_cap/_948_/Q` -> `u_cap/_947_/D` | 0.39421 |
| `ff_n40C_1v65` | `clk` | setup (async) | `u_out/_42_/Q` -> `u_out/_22_/D` | 9.70824 |
| `ff_n40C_1v65` | `hb_rwds_i` | setup (async) | `u_cap/_953_/Q` -> `u_cap/_862_/D` | 9.01615 |
| `ff_n40C_1v65` | `hb_rwds_i` | hold (async) | `u_cap/_934_/Q` -> `u_cap/_938_/D` | 0.30137 |
| `ff_n40C_1v76` | `clk` | setup (related) | `u_cap/_860_/Q` -> `_524_/D` | 1.14265 |
| `ff_n40C_1v76` | `hb_rwds_i` | setup (related) | `u_cap/_953_/Q` -> `u_cap/_862_/D` | 9.19574 |
| `ff_n40C_1v76` | `clk` | hold (related) | `hb_rwds_i` -> `u_fsm/_2240_/D` | -0.50317 |
| `ff_n40C_1v76` | `hb_rwds_i` | hold (related) | `u_cap/_948_/Q` -> `u_cap/_947_/D` | 0.35322 |
| `ff_n40C_1v76` | `clk` | setup (async) | `u_out/_42_/Q` -> `u_out/_22_/D` | 9.74743 |
| `ff_n40C_1v76` | `hb_rwds_i` | setup (async) | `u_cap/_953_/Q` -> `u_cap/_862_/D` | 9.19574 |
| `ff_n40C_1v76` | `hb_rwds_i` | hold (async) | `u_cap/_934_/Q` -> `u_cap/_938_/D` | 0.26581 |
| `ff_n40C_1v95` | `clk` | setup (related) | `u_cap/_860_/Q` -> `_524_/D` | 2.8314 |
| `ff_n40C_1v95` | `hb_rwds_i` | setup (related) | `u_cap/_953_/Q` -> `u_cap/_862_/D` | 9.3906 |
| `ff_n40C_1v95` | `clk` | hold (related) | `hb_rwds_i` -> `u_fsm/_2240_/D` | -0.42363 |
| `ff_n40C_1v95` | `hb_rwds_i` | hold (related) | `u_cap/_948_/Q` -> `u_cap/_947_/D` | 0.30489 |
| `ff_n40C_1v95` | `clk` | setup (async) | `u_out/_42_/Q` -> `u_out/_22_/D` | 9.78883 |
| `ff_n40C_1v95` | `hb_rwds_i` | setup (async) | `u_cap/_953_/Q` -> `u_cap/_862_/D` | 9.3906 |
| `ff_n40C_1v95` | `hb_rwds_i` | hold (async) | `u_cap/_934_/Q` -> `u_cap/_938_/D` | 0.22475 |
| `ss_n40C_1v76` | `clk` | setup (related) | `u_cap/_844_/Q` -> `_524_/D` | -6.32002 |
| `ss_n40C_1v76` | `hb_rwds_i` | setup (related) | `u_cap/_953_/Q` -> `u_cap/_862_/D` | 9.08937 |
| `ss_n40C_1v76` | `clk` | hold (related) | `hb_rwds_i` -> `u_fsm/_2240_/D` | -1.00459 |
| `ss_n40C_1v76` | `hb_rwds_i` | hold (related) | `u_cap/_948_/Q` -> `u_cap/_947_/D` | 0.71612 |
| `ss_n40C_1v76` | `clk` | setup (async) | `u_out/_42_/Q` -> `u_out/_22_/D` | 9.46284 |
| `ss_n40C_1v76` | `hb_rwds_i` | setup (async) | `u_cap/_953_/Q` -> `u_cap/_862_/D` | 9.08937 |
| `ss_n40C_1v76` | `hb_rwds_i` | hold (async) | `u_cap/_934_/Q` -> `u_cap/_938_/D` | 0.55683 |
| `tt_025C_1v80` | `clk` | setup (related) | `u_cap/_844_/Q` -> `_524_/D` | -1.23207 |
| `tt_025C_1v80` | `hb_rwds_i` | setup (related) | `u_cap/_953_/Q` -> `u_cap/_862_/D` | 9.40771 |
| `tt_025C_1v80` | `clk` | hold (related) | `hb_rwds_i` -> `u_fsm/_2240_/D` | -0.63631 |
| `tt_025C_1v80` | `hb_rwds_i` | hold (related) | `u_cap/_948_/Q` -> `u_cap/_947_/D` | 0.46864 |
| `tt_025C_1v80` | `clk` | setup (async) | `u_out/_42_/Q` -> `u_out/_22_/D` | 9.66454 |
| `tt_025C_1v80` | `hb_rwds_i` | setup (async) | `u_cap/_953_/Q` -> `u_cap/_862_/D` | 9.40771 |
| `tt_025C_1v80` | `hb_rwds_i` | hold (async) | `u_cap/_934_/Q` -> `u_cap/_938_/D` | 0.35748 |
| `tt_100C_1v80` | `clk` | setup (related) | `u_cap/_844_/Q` -> `_524_/D` | -1.52123 |
| `tt_100C_1v80` | `hb_rwds_i` | setup (related) | `u_cap/_953_/Q` -> `u_cap/_862_/D` | 9.44165 |
| `tt_100C_1v80` | `clk` | hold (related) | `hb_rwds_i` -> `u_fsm/_2240_/D` | -0.63012 |
| `tt_100C_1v80` | `hb_rwds_i` | hold (related) | `u_cap/_948_/Q` -> `u_cap/_947_/D` | 0.47966 |
| `tt_100C_1v80` | `clk` | setup (async) | `u_out/_42_/Q` -> `u_out/_22_/D` | 9.65473 |
| `tt_100C_1v80` | `hb_rwds_i` | setup (async) | `u_cap/_953_/Q` -> `u_cap/_862_/D` | 9.44165 |
| `tt_100C_1v80` | `hb_rwds_i` | hold (async) | `u_cap/_934_/Q` -> `u_cap/_938_/D` | 0.36497 |

## Findings (negative in-window slack)

- **hold -1.00459 ns worst** (at `ss_n40C_1v76`), `hb_rwds_i` -> `u_fsm/_2240_/D` -- related reading at `ff_100C_1v65` (-0.52908), `ff_100C_1v95` (-0.42827), `ff_n40C_1v65` (-0.57275), `ff_n40C_1v76` (-0.50317), `ff_n40C_1v95` (-0.42363), `ss_n40C_1v76` (-1.00459), `tt_025C_1v80` (-0.63631), `tt_100C_1v80` (-0.63012). Design-iteration issue: no design-iteration issue filed yet.
- **setup -6.32002 ns worst** (at `ss_n40C_1v76`), `u_cap/_844_/Q` -> `_524_/D` -- related reading at `ss_n40C_1v76` (-6.32002), `tt_025C_1v80` (-1.23207), `tt_100C_1v80` (-1.52123). Design-iteration issue: no design-iteration issue filed yet.
- **setup -0.39077 ns worst** (at `ff_n40C_1v65`), `u_cap/_860_/Q` -> `_524_/D` -- related reading at `ff_n40C_1v65` (-0.39077). Design-iteration issue: no design-iteration issue filed yet.

**Width.** The bullets above name only the *worst row per path group*; the response's per-corner counts (the `viol. endpoints` / `TNS` columns of the tables above) show the setup side is much wider than the named paths. Under the related reading the nominal corners carry tens of violating setup endpoints, not two. **Which endpoints they are is not measured here**: `worst_paths_by_group` is worst-per-group only and the pinned klt emits no violating-endpoint list (klayout-tools#7418). That they are all cross-domain paths into one capture bus is a **hypothesis** (the count is of the order of a 32-bit register bus), not a result of this record.

## Corners outside it (reported, not graded)

The PDK ships liberty at supplies decision 0004's window excludes. These 8 corners are recorded and printed, and the target does not fail on them, exactly as `make hyperram-sta` reports them.

**Related-clocks reading:**

| corner | supply (V) | worst setup (ns) | worst hold (ns) | setup viol. endpoints | setup TNS (ns) | hold viol. endpoints | hold TNS (ns) | fmax (MHz) | status |
|---|---|---|---|---|---|---|---|---|---|
| `ff_n40C_1v56` | 1.56 | -2.1802 | -0.65124 | 36 | -67.973 | 1 | -0.65124 | 452.001 | constrained |
| `ss_100C_1v40` | 1.40 | -24.934 | -1.60966 | 36 | -858.487 | 1 | -1.60966 | 172.313 | constrained |
| `ss_100C_1v60` | 1.60 | -13.3564 | -1.15086 | 36 | -453.998 | 1 | -1.15086 | 246.601 | constrained |
| `ss_n40C_1v28` | 1.28 | -71.7521 | -3.94825 | 269 | -4416.96 | 1 | -3.94825 | 70.6793 | constrained |
| `ss_n40C_1v35` | 1.35 | -45.6038 | -2.83263 | 144 | -1848.94 | 1 | -2.83263 | 101.382 | constrained |
| `ss_n40C_1v40` | 1.40 | -34.4801 | -2.31861 | 53 | -1197.29 | 1 | -2.31861 | 121.964 | constrained |
| `ss_n40C_1v44` | 1.44 | -27.9761 | -2.02516 | 36 | -954.226 | 1 | -2.02516 | 134.473 | constrained |
| `ss_n40C_1v60` | 1.60 | -13.2315 | -1.33294 | 36 | -443.37 | 1 | -1.33294 | 212.846 | constrained |

**Asynchronous-clock-groups reading:**

| corner | supply (V) | worst setup (ns) | worst hold (ns) | setup viol. endpoints | setup TNS (ns) | hold viol. endpoints | hold TNS (ns) | fmax (MHz) | status |
|---|---|---|---|---|---|---|---|---|---|
| `ff_n40C_1v56` | 1.56 | 8.8073 | 0.34012 | 0 | 0 | 0 | 0 | 452.001 | constrained |
| `ss_100C_1v40` | 1.40 | 4.7554 | 1.05148 | 0 | 0 | 0 | 0 | 172.313 | constrained |
| `ss_100C_1v60` | 1.60 | 9.1217 | 0.7288 | 0 | 0 | 0 | 0 | 246.601 | constrained |
| `ss_n40C_1v28` | 1.28 | -20.321 | 2.13556 | 265 | -2238.2 | 0 | 0 | 70.6793 | constrained |
| `ss_n40C_1v35` | 1.35 | -7.54437 | 1.56475 | 110 | -283.891 | 0 | 0 | 101.382 | constrained |
| `ss_n40C_1v40` | 1.40 | -2.16516 | 1.29493 | 17 | -17.8272 | 0 | 0 | 121.964 | constrained |
| `ss_n40C_1v44` | 1.44 | 0.93561 | 1.13292 | 0 | 0 | 0 | 0 | 134.473 | constrained |
| `ss_n40C_1v60` | 1.60 | 8.14816 | 0.74965 | 0 | 0 | 0 | 0 | 212.846 | constrained |

## What was not timed

`constraint_completeness` is `incomplete` and the target does not gate on it. **Unclocked registers: 0 at every corner of both readings** -- declaring `hb_rwds_i` clocks the 143 registers the pre-layout record left unclocked (every flop under `u_cap/`, on `rwds_d`). 137 endpoints remain unconstrained, all boundary-condition gaps, in three classes:

- **Outputs without an output delay** -- `wb_ack`, `wb_stall`, `wb_dat_r[31:0]`, `cfg_rdata[15:0]`, `hb_ck`, `hb_cs_n`, `hb_reset_n`, `hb_dq_o[7:0]`, `hb_dq_oe`, `hb_rwds_o`, `hb_rwds_oe`: the spec states no `clk`-referenced output budget (above).
- **The DQ capture inputs** -- `hb_dq_i[7:0]` and the `u_cap/` data pins they feed: the one constraint that matters for read capture is the DQ-to-RWDS relationship, which the pinned klt cannot express (I/O delays are primary-clock-only, klayout-tools#7399). **The DQ-versus-RWDS capture check itself is therefore not in this record**; no local OpenSTA script or checker stands in for it. Its SPICE halves are the delay-chain campaign (#99) and the pad timing (#98, the I/O ring sibling).
- **Inputs without an input delay** -- `rst_n` and the `wb_*`/`cfg_*` ports: same absence of a stated figure (the Wishbone rows are functional-only in the draft spec).

### SPEF annotation gaps

The SPEF names 2384 of 2402 design nets; `annotation_complete` is `false`. The response's `design_nets_missing_sample` names all 18 uncorrelated nets: `VDD`, `u_fsm/_0968_`, `u_fsm/_0969_`, `u_fsm/_0970_`, `u_fsm/_0971_`, `u_fsm/_0972_`, `u_fsm/_0973_`, `u_fsm/_0974_`, `u_fsm/_0975_`, `u_fsm/_0976_`, `u_fsm/_0977_`, `u_fsm/_0978_`, `u_fsm/_0979_`, `u_fsm/_0980_`, `u_fsm/_0981_`, `u_fsm/_0982_`, `u_fsm/_0983_`, `u_fsm/_0984_`. Inspected against the committed DEF and routed netlist, the class is: `VDD` (a power net, which a signal SPEF does not extract) and 17 nets that are each the output of a `sky130_fd_sc_hd__conb_1` constant tie cell driving **no other pin** -- unrouted, unextracted, on no timed path. That they still force `annotation_complete: false` is klayout-tools#7367. Separately, `read_spef` discarded 1043 records with STA-1650/1648 warnings: every backslash-escaped bus-bracket net name (`clknet_*dly[N]`, `u_cap/mem[N][M]`, ...) is rejected by the reader while klt's own correlation un-escapes it, so those nets' parasitics -- including the CK delay-chain clock nets -- are not in the timing: klayout-tools#7401. The slack numbers above are real-parasitics only to that extent; DEF/SPEF hashes in this note's header pin the inputs.

## What this does not prove

This is the **post-route, all-core, strobe-clocked** timing half of what T1 item 5 asks a ratified spec to cite -- prepared so item 5 is one manifest edit away once #2 closes, and cited by **no** manifest item in this PR: which corners bind is the ratifier's (C4), and the tiers doc makes a verdict against a draft spec provisional. **No spec row is called met here.** Not proven, each for the stated reason: read capture at the pins and its margin (rows 11-12 -- the DQ/RWDS relationship is not expressible here, above), the write path (row 14 -- needs the pads), timing at the pins (row 19 -- pads and the core-to-pad seam are the I/O ring sibling's, compared by name in the repo README). The manifest, `spec/` and decision 0004 are untouched by this target.

Also not here: a settled strobe-domain modelling choice (#2, C4); the SDF-annotated bench run (#171); max-transition/max-capacitance repair (#173, open -- the DEF/SPEF may regenerate under it, and the freshness gate will catch that); any claim about 100 MHz.

<!-- sta-postroute-inputs def=sha256:c9e7e33779bf21bd66b2eb373d0c6d5e4ad79966772e7e95eb816e0f33e7ed33 spef=sha256:d76f8425be517f6246fa34ef3e18b61bab36e7add88ba5f62944a2f43dacf08d request=sha256:bd55bccbb25afc29d7b260fec3ccdd598c1d7cb7d91b209323e1db061250763a request-async=sha256:eb626c14984b28ecc5543cfeaaa787926fb1e2aa6012dbb1b3dbab69c16325ae -->
