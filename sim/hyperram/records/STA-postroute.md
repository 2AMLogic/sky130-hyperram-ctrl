# Post-route multi-corner STA of the routed DEF + SPEF, RWDS strobe clock declared (issue #172)

`make hyperram-sta-postroute` -> [`sta-postroute.json`](sta-postroute.json) (clocks left **related**) and [`sta-postroute-async.json`](sta-postroute-async.json) (the same request with `clk` and `hb_rwds_i` in asynchronous `clock_groups`), the unmodified `klt sta` responses. Requests: [`flow/sta-hyperram-postroute.json`](../../../flow/sta-hyperram-postroute.json) and [`flow/sta-hyperram-postroute-async.json`](../../../flow/sta-hyperram-postroute-async.json) -- `def` + `spef` mode on `layout/records/hyperram_ctrl.def` and `layout/records/hyperram_ctrl.spef`, `constraints.propagated_clock: true`, and `constraints.clocks` declaring `clk` (primary; target-spec row 1) **and** `hb_rwds_i` at the same 20.0 ns, so the strobe propagates through the `hr_tap_delay` chain to the `u_cap/` capture flops; all 16 shipped `sky130_fd_sc_hd` corners in one round trip per reading.

- DEF: `layout/records/hyperram_ctrl.def`, sha256:189b98f03543f8dccfcc1019df2e8664f4fe81ada1fb175c08d30b2c46ad64f9.
- SPEF: `layout/records/hyperram_ctrl.spef`, sha256:c2328ef979e35faa0036106118fb0ff50d7f5582c068bbfd1968f96825139c33.
- Engine: openroad 26Q3-1510-g6cb3f2b704; klt 0.9.2; PDK open_pdks f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7.
- `hyperram_ctrl`, status `ok`, `geometry_source: routed`, `clock_mode: propagated`, and `timing_status: constrained` at every corner of both readings.

## What was assumed

Read out of the responses, not asserted here:

- **OpenROAD builds.** The [place-and-route response](../../../layout/records/place-and-route.response.json) records `openroad 26Q4-1310-g98c6045c72` for the route. The standalone post-route STA used `openroad 26Q3-1510-g6cb3f2b704`. Corner-by-corner comparisons with earlier STA run on `openroad 26Q4-1310-g98c6045c72` combine layout and timer changes.
- **Propagated clock** (`clock_mode: "propagated"`) on both declared clocks: hold/removal includes the clock-tree insertion delay and skew the DEF carries, and, for the strobe, the `hr_tap_delay` chain it propagates through. The latency evidence block reports a worst network latency of 2.397974 ns and a `clock_sinks` field of 5 -- which equals the length of its own `clock_sinks_sample` (u_cap/_937_/CLK, u_cap/_929_/CLK, u_out/_20_/CLK, u_out/_28_/CLK, _475_/CLK), so it is the sample size, **not** the design's sink count (the routed DEF has hundreds of flops), reported as klayout-tools#7417.
- **Routed geometry, real parasitics to the extent the SPEF annotated** (`def_path` and `spef_path` name the committed `layout/records/hyperram_ctrl.def` / `layout/records/hyperram_ctrl.spef`). The SPEF session names 2423 of 2441 design nets (`annotation_complete: false`) -- the gaps are named below.
- **Two clocks, relationship unsettled.** `clk` is primary; `hb_rwds_i` is declared as a second clock at the same period so the capture domain is timed rather than unclocked. Whether the strobe domain is synchronous, asynchronous, or something phase-specific to the read burst is decision **C4 in #2**, not this record's: the two responses are the **related** reading (cross-domain paths timed as synchronous -- conservative) and the **asynchronous** reading (they are not timed at all). **Every number below is provisional on whichever of those two assumptions it sits beside, pending #2.**
- **No I/O delays.** The draft spec states no setup/hold figure for any port relative to `clk` (its boundary figures -- tIS/tIH, tCSS, tCKD -- are HyperBus-pin-to-HyperBus-pin numbers, not core-clock numbers), so none is guessed: every input and output is left unconstrained and counted below. A scalar default is not an option either: the pinned klt applies I/O delays relative to the primary clock only, would land one on `hb_rwds_i` itself, and cannot express a DQ input delay relative to the strobe clock at all (klayout-tools#7399).
- **No false paths.** `constraints.false_path_from` is deliberately absent; hiding the capture path is what this record exists not to do.

## Corners inside the ratified supply window (graded)

Decision 0004 puts the core supply at 1.8 V +/- 10 %, i.e. 1.62-1.98 V. Unlike `make hyperram-sta`, this target does **not** fail on a negative slack at these 8 corners: under an unsettled clock relationship a failing cross-domain path is a finding for the ratifier and a filed design-iteration issue, not a gate to relax the request against. Each negative below is linked. The `fmax (MHz)` column is OpenSTA's own extrapolation over the `clk` domain, reported as the response carries it and graded by nothing here.

**Related-clocks reading** (cross-domain paths timed as synchronous):

| corner | supply (V) | worst setup (ns) | worst hold (ns) | setup viol. endpoints | setup TNS (ns) | hold viol. endpoints | hold TNS (ns) | fmax (MHz) | status |
|---|---|---|---|---|---|---|---|---|---|
| `ff_100C_1v65` | 1.65 | -0.07257 | -0.50343 | 3 | -0.1646 | 1 | -0.50343 | 513.01 | constrained |
| `ff_100C_1v95` | 1.95 | 2.19748 | -0.40939 | 0 | 0 | 1 | -0.40939 | 634.476 | constrained |
| `ff_n40C_1v65` | 1.65 | -0.7562 | -0.53975 | 32 | -11.9842 | 1 | -0.53975 | 484.834 | constrained |
| `ff_n40C_1v76` | 1.76 | 0.81115 | -0.47599 | 0 | 0 | 1 | -0.47599 | 550.83 | constrained |
| `ff_n40C_1v95` | 1.95 | 2.5438 | -0.40267 | 0 | 0 | 1 | -0.40267 | 651.106 | constrained |
| `ss_n40C_1v76` | 1.76 | -6.91822 | -0.94628 | 36 | -213.206 | 1 | -0.94628 | 266.689 | constrained |
| `tt_025C_1v80` | 1.80 | -1.65987 | -0.60319 | 36 | -37.475 | 1 | -0.60319 | 426.636 | constrained |
| `tt_100C_1v80` | 1.80 | -1.95926 | -0.59995 | 36 | -48.4204 | 1 | -0.59995 | 427.387 | constrained |

**Asynchronous-clock-groups reading** (cross-domain paths not timed):

| corner | supply (V) | worst setup (ns) | worst hold (ns) | setup viol. endpoints | setup TNS (ns) | hold viol. endpoints | hold TNS (ns) | fmax (MHz) | status |
|---|---|---|---|---|---|---|---|---|---|
| `ff_100C_1v65` | 1.65 | 9.15252 | 0.28913 | 0 | 0 | 0 | 0 | 513.01 | constrained |
| `ff_100C_1v95` | 1.95 | 9.38565 | 0.2309 | 0 | 0 | 0 | 0 | 634.476 | constrained |
| `ff_n40C_1v65` | 1.65 | 8.76367 | 0.29007 | 0 | 0 | 0 | 0 | 484.834 | constrained |
| `ff_n40C_1v76` | 1.76 | 8.96761 | 0.25633 | 0 | 0 | 0 | 0 | 550.83 | constrained |
| `ff_n40C_1v95` | 1.95 | 9.19616 | 0.21726 | 0 | 0 | 0 | 0 | 651.106 | constrained |
| `ss_n40C_1v76` | 1.76 | 8.66866 | 0.53755 | 0 | 0 | 0 | 0 | 266.689 | constrained |
| `tt_025C_1v80` | 1.80 | 9.10929 | 0.34647 | 0 | 0 | 0 | 0 | 426.636 | constrained |
| `tt_100C_1v80` | 1.80 | 9.13391 | 0.35478 | 0 | 0 | 0 | 0 | 427.387 | constrained |

### Per-clock worst paths (in-window corners)

The response reports one worst row per path group without naming the group; the split below attributes each row by capture register -- an endpoint under `u_cap/` is the strobe (`hb_rwds_i`) domain, every other endpoint the `clk` domain -- with the related reading's rows before the asynchronous reading's, setup before hold within each:

| corner | clock | side | worst path | slack (ns) |
|---|---|---|---|---|
| `ff_100C_1v65` | `clk` | setup (related) | `u_cap/_864_/Q` -> `_526_/D` | -0.07257 |
| `ff_100C_1v65` | `hb_rwds_i` | setup (related) | `u_cap/_957_/Q` -> `u_cap/_882_/D` | 9.15252 |
| `ff_100C_1v65` | `clk` | hold (related) | `hb_rwds_i` -> `u_fsm/_2307_/D` | -0.50343 |
| `ff_100C_1v65` | `hb_rwds_i` | hold (related) | `u_cap/_950_/Q` -> `u_cap/_949_/D` | 0.38525 |
| `ff_100C_1v65` | `clk` | setup (async) | `u_out/_45_/Q` -> `u_out/_25_/D` | 9.71158 |
| `ff_100C_1v65` | `hb_rwds_i` | setup (async) | `u_cap/_957_/Q` -> `u_cap/_882_/D` | 9.15252 |
| `ff_100C_1v65` | `hb_rwds_i` | hold (async) | `u_cap/_939_/Q` -> `u_cap/_943_/D` | 0.28913 |
| `ff_100C_1v95` | `clk` | setup (related) | `u_cap/_864_/Q` -> `_526_/D` | 2.19748 |
| `ff_100C_1v95` | `hb_rwds_i` | setup (related) | `u_cap/_957_/Q` -> `u_cap/_882_/D` | 9.38565 |
| `ff_100C_1v95` | `clk` | hold (related) | `hb_rwds_i` -> `u_fsm/_2307_/D` | -0.40939 |
| `ff_100C_1v95` | `hb_rwds_i` | hold (related) | `u_cap/_950_/Q` -> `u_cap/_949_/D` | 0.31267 |
| `ff_100C_1v95` | `clk` | setup (async) | `u_out/_45_/Q` -> `u_out/_25_/D` | 9.77052 |
| `ff_100C_1v95` | `hb_rwds_i` | setup (async) | `u_cap/_957_/Q` -> `u_cap/_882_/D` | 9.38565 |
| `ff_100C_1v95` | `hb_rwds_i` | hold (async) | `u_cap/_939_/Q` -> `u_cap/_943_/D` | 0.2309 |
| `ff_n40C_1v65` | `clk` | setup (related) | `u_cap/_864_/Q` -> `_526_/D` | -0.7562 |
| `ff_n40C_1v65` | `hb_rwds_i` | setup (related) | `u_cap/_957_/Q` -> `u_cap/_882_/D` | 8.76367 |
| `ff_n40C_1v65` | `clk` | hold (related) | `hb_rwds_i` -> `u_fsm/_2307_/D` | -0.53975 |
| `ff_n40C_1v65` | `hb_rwds_i` | hold (related) | `u_cap/_950_/Q` -> `u_cap/_949_/D` | 0.38937 |
| `ff_n40C_1v65` | `clk` | setup (async) | `u_out/_45_/Q` -> `u_out/_25_/D` | 9.70741 |
| `ff_n40C_1v65` | `hb_rwds_i` | setup (async) | `u_cap/_957_/Q` -> `u_cap/_882_/D` | 8.76367 |
| `ff_n40C_1v65` | `hb_rwds_i` | hold (async) | `u_cap/_939_/Q` -> `u_cap/_943_/D` | 0.29007 |
| `ff_n40C_1v76` | `clk` | setup (related) | `u_cap/_864_/Q` -> `_526_/D` | 0.81115 |
| `ff_n40C_1v76` | `hb_rwds_i` | setup (related) | `u_cap/_957_/Q` -> `u_cap/_882_/D` | 8.96761 |
| `ff_n40C_1v76` | `clk` | hold (related) | `hb_rwds_i` -> `u_fsm/_2307_/D` | -0.47599 |
| `ff_n40C_1v76` | `hb_rwds_i` | hold (related) | `u_cap/_950_/Q` -> `u_cap/_949_/D` | 0.34873 |
| `ff_n40C_1v76` | `clk` | setup (async) | `u_out/_45_/Q` -> `u_out/_25_/D` | 9.7465 |
| `ff_n40C_1v76` | `hb_rwds_i` | setup (async) | `u_cap/_957_/Q` -> `u_cap/_882_/D` | 8.96761 |
| `ff_n40C_1v76` | `hb_rwds_i` | hold (async) | `u_cap/_939_/Q` -> `u_cap/_943_/D` | 0.25633 |
| `ff_n40C_1v95` | `clk` | setup (related) | `u_cap/_864_/Q` -> `_526_/D` | 2.5438 |
| `ff_n40C_1v95` | `hb_rwds_i` | setup (related) | `u_cap/_957_/Q` -> `u_cap/_882_/D` | 9.19616 |
| `ff_n40C_1v95` | `clk` | hold (related) | `hb_rwds_i` -> `u_fsm/_2307_/D` | -0.40267 |
| `ff_n40C_1v95` | `hb_rwds_i` | hold (related) | `u_cap/_950_/Q` -> `u_cap/_949_/D` | 0.30075 |
| `ff_n40C_1v95` | `clk` | setup (async) | `u_out/_45_/Q` -> `u_out/_25_/D` | 9.78769 |
| `ff_n40C_1v95` | `hb_rwds_i` | setup (async) | `u_cap/_957_/Q` -> `u_cap/_882_/D` | 9.19616 |
| `ff_n40C_1v95` | `hb_rwds_i` | hold (async) | `u_cap/_939_/Q` -> `u_cap/_943_/D` | 0.21726 |
| `ss_n40C_1v76` | `clk` | setup (related) | `u_cap/_846_/Q` -> `_524_/D` | -6.91822 |
| `ss_n40C_1v76` | `hb_rwds_i` | setup (related) | `u_cap/_957_/Q` -> `u_cap/_882_/D` | 8.66866 |
| `ss_n40C_1v76` | `clk` | hold (related) | `hb_rwds_i` -> `u_fsm/_2307_/D` | -0.94628 |
| `ss_n40C_1v76` | `hb_rwds_i` | hold (related) | `u_cap/_950_/Q` -> `u_cap/_949_/D` | 0.70821 |
| `ss_n40C_1v76` | `clk` | setup (async) | `u_out/_45_/Q` -> `u_out/_25_/D` | 9.4628 |
| `ss_n40C_1v76` | `hb_rwds_i` | setup (async) | `u_cap/_957_/Q` -> `u_cap/_882_/D` | 8.66866 |
| `ss_n40C_1v76` | `hb_rwds_i` | hold (async) | `u_cap/_939_/Q` -> `u_cap/_943_/D` | 0.53755 |
| `tt_025C_1v80` | `clk` | setup (related) | `u_cap/_846_/Q` -> `_524_/D` | -1.65987 |
| `tt_025C_1v80` | `hb_rwds_i` | setup (related) | `u_cap/_957_/Q` -> `u_cap/_882_/D` | 9.10929 |
| `tt_025C_1v80` | `clk` | hold (related) | `hb_rwds_i` -> `u_fsm/_2307_/D` | -0.60319 |
| `tt_025C_1v80` | `hb_rwds_i` | hold (related) | `u_cap/_950_/Q` -> `u_cap/_949_/D` | 0.46281 |
| `tt_025C_1v80` | `clk` | setup (async) | `u_out/_45_/Q` -> `u_out/_25_/D` | 9.66331 |
| `tt_025C_1v80` | `hb_rwds_i` | setup (async) | `u_cap/_957_/Q` -> `u_cap/_882_/D` | 9.10929 |
| `tt_025C_1v80` | `hb_rwds_i` | hold (async) | `u_cap/_939_/Q` -> `u_cap/_943_/D` | 0.34647 |
| `tt_100C_1v80` | `clk` | setup (related) | `u_cap/_846_/Q` -> `_524_/D` | -1.95926 |
| `tt_100C_1v80` | `hb_rwds_i` | setup (related) | `u_cap/_957_/Q` -> `u_cap/_882_/D` | 9.13391 |
| `tt_100C_1v80` | `clk` | hold (related) | `hb_rwds_i` -> `u_fsm/_2307_/D` | -0.59995 |
| `tt_100C_1v80` | `hb_rwds_i` | hold (related) | `u_cap/_950_/Q` -> `u_cap/_949_/D` | 0.47345 |
| `tt_100C_1v80` | `clk` | setup (async) | `u_out/_45_/Q` -> `u_out/_25_/D` | 9.65293 |
| `tt_100C_1v80` | `hb_rwds_i` | setup (async) | `u_cap/_957_/Q` -> `u_cap/_882_/D` | 9.13391 |
| `tt_100C_1v80` | `hb_rwds_i` | hold (async) | `u_cap/_939_/Q` -> `u_cap/_943_/D` | 0.35478 |

## Findings (negative in-window slack)

- **hold -0.94628 ns worst** (at `ss_n40C_1v76`), `hb_rwds_i` -> `u_fsm/_2307_/D` -- related reading at `ff_100C_1v65` (-0.50343), `ff_100C_1v95` (-0.40939), `ff_n40C_1v65` (-0.53975), `ff_n40C_1v76` (-0.47599), `ff_n40C_1v95` (-0.40267), `ss_n40C_1v76` (-0.94628), `tt_025C_1v80` (-0.60319), `tt_100C_1v80` (-0.59995). Design-iteration issue: no design-iteration issue filed yet.
- **setup -6.91822 ns worst** (at `ss_n40C_1v76`), `u_cap/_846_/Q` -> `_524_/D` -- related reading at `ss_n40C_1v76` (-6.91822), `tt_025C_1v80` (-1.65987), `tt_100C_1v80` (-1.95926). Design-iteration issue: no design-iteration issue filed yet.
- **setup -0.7562 ns worst** (at `ff_n40C_1v65`), `u_cap/_864_/Q` -> `_526_/D` -- related reading at `ff_100C_1v65` (-0.07257), `ff_n40C_1v65` (-0.7562). Design-iteration issue: no design-iteration issue filed yet.

**Width.** The bullets above name only the *worst row per path group*; the response's per-corner counts (the `viol. endpoints` / `TNS` columns of the tables above) show the setup side is much wider than the named paths. Under the related reading the nominal corners carry tens of violating setup endpoints, not two. **Which endpoints they are is not measured here**: `worst_paths_by_group` is worst-per-group only and the pinned klt emits no violating-endpoint list (klayout-tools#7418). That they are all cross-domain paths into one capture bus is a **hypothesis** (the count is of the order of a 32-bit register bus), not a result of this record.

## Corners outside it (reported, not graded)

The PDK ships liberty at supplies decision 0004's window excludes. These 8 corners are recorded and printed, and the target does not fail on them, exactly as `make hyperram-sta` reports them.

**Related-clocks reading:**

| corner | supply (V) | worst setup (ns) | worst hold (ns) | setup viol. endpoints | setup TNS (ns) | hold viol. endpoints | hold TNS (ns) | fmax (MHz) | status |
|---|---|---|---|---|---|---|---|---|---|
| `ff_n40C_1v56` | 1.56 | -2.58139 | -0.61145 | 36 | -74.357 | 1 | -0.61145 | 427.737 | constrained |
| `ss_100C_1v40` | 1.40 | -26.007 | -1.5234 | 36 | -875.508 | 1 | -1.5234 | 160.961 | constrained |
| `ss_100C_1v60` | 1.60 | -14.1379 | -1.09292 | 36 | -466.481 | 1 | -1.09292 | 229.045 | constrained |
| `ss_n40C_1v28` | 1.28 | -73.6926 | -3.64401 | 279 | -5664.46 | 1 | -3.64401 | 68.5419 | constrained |
| `ss_n40C_1v35` | 1.35 | -47.0791 | -2.62236 | 193 | -2441.25 | 1 | -2.62236 | 97.4599 | constrained |
| `ss_n40C_1v40` | 1.40 | -35.7155 | -2.153 | 126 | -1374.82 | 1 | -2.153 | 117.279 | constrained |
| `ss_n40C_1v44` | 1.44 | -29.1054 | -1.88297 | 37 | -971.563 | 1 | -1.88297 | 129.371 | constrained |
| `ss_n40C_1v60` | 1.60 | -14.005 | -1.24762 | 36 | -455.323 | 1 | -1.24762 | 202.082 | constrained |

**Asynchronous-clock-groups reading:**

| corner | supply (V) | worst setup (ns) | worst hold (ns) | setup viol. endpoints | setup TNS (ns) | hold viol. endpoints | hold TNS (ns) | fmax (MHz) | status |
|---|---|---|---|---|---|---|---|---|---|
| `ff_n40C_1v56` | 1.56 | 8.52528 | 0.32675 | 0 | 0 | 0 | 0 | 427.737 | constrained |
| `ss_100C_1v40` | 1.40 | 4.84451 | 1.02569 | 0 | 0 | 0 | 0 | 160.961 | constrained |
| `ss_100C_1v60` | 1.60 | 8.57741 | 0.71031 | 0 | 0 | 0 | 0 | 229.045 | constrained |
| `ss_n40C_1v28` | 1.28 | -23.4515 | 2.04287 | 275 | -3395.8 | 0 | 0 | 68.5419 | constrained |
| `ss_n40C_1v35` | 1.35 | -9.5498 | 1.50053 | 157 | -853.899 | 0 | 0 | 97.4599 | constrained |
| `ss_n40C_1v40` | 1.40 | -3.70779 | 1.24687 | 90 | -176.6 | 0 | 0 | 117.279 | constrained |
| `ss_n40C_1v44` | 1.44 | -0.17546 | 1.09276 | 1 | -0.17546 | 0 | 0 | 129.371 | constrained |
| `ss_n40C_1v60` | 1.60 | 7.598 | 0.72486 | 0 | 0 | 0 | 0 | 202.082 | constrained |

## What was not timed

`constraint_completeness` is `incomplete` and the target does not gate on it. **Unclocked registers: 0 at every corner of both readings** -- declaring `hb_rwds_i` clocks the 143 registers the pre-layout record left unclocked (every flop under `u_cap/`, on `rwds_d`). 137 endpoints remain unconstrained, all boundary-condition gaps, in three classes:

- **Outputs without an output delay** -- `wb_ack`, `wb_stall`, `wb_dat_r[31:0]`, `cfg_rdata[15:0]`, `hb_ck`, `hb_cs_n`, `hb_reset_n`, `hb_dq_o[7:0]`, `hb_dq_oe`, `hb_rwds_o`, `hb_rwds_oe`: the spec states no `clk`-referenced output budget (above).
- **The DQ capture inputs** -- `hb_dq_i[7:0]` and the `u_cap/` data pins they feed: the one constraint that matters for read capture is the DQ-to-RWDS relationship, which the pinned klt cannot express (I/O delays are primary-clock-only, klayout-tools#7399). **The DQ-versus-RWDS capture check itself is therefore not in this record**; no local OpenSTA script or checker stands in for it. Its SPICE halves are the delay-chain campaign (#99) and the pad timing (#98, the I/O ring sibling).
- **Inputs without an input delay** -- `rst_n` and the `wb_*`/`cfg_*` ports: same absence of a stated figure (the Wishbone rows are functional-only in the draft spec).

### SPEF annotation gaps

The SPEF names 2423 of 2441 design nets; `annotation_complete` is `false`. The response's `design_nets_missing_sample` names all 18 uncorrelated nets: `VDD`, `u_fsm/_1001_`, `u_fsm/_1002_`, `u_fsm/_1003_`, `u_fsm/_1004_`, `u_fsm/_1005_`, `u_fsm/_1006_`, `u_fsm/_1007_`, `u_fsm/_1008_`, `u_fsm/_1009_`, `u_fsm/_1010_`, `u_fsm/_1011_`, `u_fsm/_1012_`, `u_fsm/_1013_`, `u_fsm/_1014_`, `u_fsm/_1015_`, `u_fsm/_1016_`, `u_fsm/_1017_`. Inspected against the committed DEF and routed netlist, the class is: `VDD` (a power net, which a signal SPEF does not extract) and 17 nets that are each the output of a `sky130_fd_sc_hd__conb_1` constant tie cell driving **no other pin** -- unrouted, unextracted, on no timed path. That they still force `annotation_complete: false` is klayout-tools#7367. Separately, `read_spef` discarded 1022 records with STA-1650/1648 warnings: every backslash-escaped bus-bracket net name (`clknet_*dly[N]`, `u_cap/mem[N][M]`, ...) is rejected by the reader while klt's own correlation un-escapes it, so those nets' parasitics -- including the CK delay-chain clock nets -- are not in the timing: klayout-tools#7401. The slack numbers above are real-parasitics only to that extent; DEF/SPEF hashes in this note's header pin the inputs.

## What this does not prove

This is the **post-route, all-core, strobe-clocked** timing half of what T1 item 5 asks a ratified spec to cite -- prepared so item 5 is one manifest edit away once #2 closes, and cited by **no** manifest item in this PR: which corners bind is the ratifier's (C4), and the tiers doc makes a verdict against a draft spec provisional. **No spec row is called met here.** Not proven, each for the stated reason: read capture at the pins and its margin (rows 11-12 -- the DQ/RWDS relationship is not expressible here, above), the write path (row 14 -- needs the pads), timing at the pins (row 19 -- pads and the core-to-pad seam are the I/O ring sibling's, compared by name in the repo README). The manifest, `spec/` and decision 0004 are untouched by this target.

Also not here: a settled strobe-domain modelling choice (#2, C4); the SDF-annotated bench run (#171); max-transition/max-capacitance repair (#173, open -- the DEF/SPEF may regenerate under it, and the freshness gate will catch that); any claim about 100 MHz.

<!-- sta-postroute-inputs def=sha256:189b98f03543f8dccfcc1019df2e8664f4fe81ada1fb175c08d30b2c46ad64f9 spef=sha256:c2328ef979e35faa0036106118fb0ff50d7f5582c068bbfd1968f96825139c33 request=sha256:bd55bccbb25afc29d7b260fec3ccdd598c1d7cb7d91b209323e1db061250763a request-async=sha256:eb626c14984b28ecc5543cfeaaa787926fb1e2aa6012dbb1b3dbab69c16325ae -->
