# Post-route multi-corner STA of the routed DEF + SPEF, RWDS strobe clock declared (issue #172)

`make hyperram-sta-postroute` -> [`sta-postroute.json`](sta-postroute.json) (clocks left **related**) and [`sta-postroute-async.json`](sta-postroute-async.json) (the same request with `clk` and `hb_rwds_i` in asynchronous `clock_groups`), the unmodified `klt sta` responses. Requests: [`flow/sta-hyperram-postroute.json`](../../../flow/sta-hyperram-postroute.json) and [`flow/sta-hyperram-postroute-async.json`](../../../flow/sta-hyperram-postroute-async.json) -- `def` + `spef` mode on `layout/records/hyperram_ctrl.def` and `layout/records/hyperram_ctrl.spef`, `constraints.propagated_clock: true`, and `constraints.clocks` declaring `clk` (primary; target-spec row 1) **and** `hb_rwds_i` at the same 20.0 ns, so the strobe propagates through the `hr_tap_delay` chain to the `u_cap/` capture flops; all 16 shipped `sky130_fd_sc_hd` corners in one round trip per reading.

- DEF: `layout/records/hyperram_ctrl.def`, sha256:4e411f02ef1317f3b2f025a4ee8b0ae95c75e932f8d91f96e7e952e93a3d6e0f.
- SPEF: `layout/records/hyperram_ctrl.spef`, sha256:01ff0233809e69a8ca8ebcd9d0a617d6223431e1372751a4b7eb2a350b7fa101.
- Engine: openroad 26Q4-1310-g98c6045c72; klt 0.9.2; PDK open_pdks f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7.
- `hyperram_ctrl`, status `ok`, `geometry_source: routed`, `clock_mode: propagated`, and `timing_status: constrained` at every corner of both readings.

## What was assumed

Read out of the responses, not asserted here:

- **Propagated clock** (`clock_mode: "propagated"`) on both declared clocks: hold/removal includes the clock-tree insertion delay and skew the DEF carries, and, for the strobe, the `hr_tap_delay` chain it propagates through. The latency evidence block reports a worst network latency of 2.34191 ns and a `clock_sinks` field of 5 -- which equals the length of its own `clock_sinks_sample` (u_cap/_932_/CLK, u_cap/_915_/CLK, u_out/_23_/CLK, u_out/_21_/CLK, _397_/CLK), so it is the sample size, **not** the design's sink count (the routed DEF has hundreds of flops), reported as klayout-tools#7417.
- **Routed geometry, real parasitics to the extent the SPEF annotated** (`def_path` and `spef_path` name the committed `layout/records/hyperram_ctrl.def` / `layout/records/hyperram_ctrl.spef`). The SPEF session names 2440 of 2458 design nets (`annotation_complete: false`) -- the gaps are named below.
- **Two clocks, relationship unsettled.** `clk` is primary; `hb_rwds_i` is declared as a second clock at the same period so the capture domain is timed rather than unclocked. Whether the strobe domain is synchronous, asynchronous, or something phase-specific to the read burst is decision **C4 in #2**, not this record's: the two responses are the **related** reading (cross-domain paths timed as synchronous -- conservative) and the **asynchronous** reading (they are not timed at all). **Every number below is provisional on whichever of those two assumptions it sits beside, pending #2.**
- **No I/O delays.** The draft spec states no setup/hold figure for any port relative to `clk` (its boundary figures -- tIS/tIH, tCSS, tCKD -- are HyperBus-pin-to-HyperBus-pin numbers, not core-clock numbers), so none is guessed: every input and output is left unconstrained and counted below. A scalar default is not an option either: the pinned klt applies I/O delays relative to the primary clock only, would land one on `hb_rwds_i` itself, and cannot express a DQ input delay relative to the strobe clock at all (klayout-tools#7399).
- **No false paths.** `constraints.false_path_from` is deliberately absent; hiding the capture path is what this record exists not to do.

## Corners inside the ratified supply window (graded)

Decision 0004 puts the core supply at 1.8 V +/- 10 %, i.e. 1.62-1.98 V. Unlike `make hyperram-sta`, this target does **not** fail on a negative slack at these 8 corners: under an unsettled clock relationship a failing cross-domain path is a finding for the ratifier and a filed design-iteration issue, not a gate to relax the request against. Each negative below is linked. The `fmax (MHz)` column is OpenSTA's own extrapolation over the `clk` domain, reported as the response carries it and graded by nothing here.

**Related-clocks reading** (cross-domain paths timed as synchronous):

| corner | supply (V) | worst setup (ns) | worst hold (ns) | setup viol. endpoints | setup TNS (ns) | hold viol. endpoints | hold TNS (ns) | fmax (MHz) | status |
|---|---|---|---|---|---|---|---|---|---|
| `ff_100C_1v65` | 1.65 | -0.04422 | -0.51568 | 2 | -0.06583 | 1 | -0.51568 | 505.455 | constrained |
| `ff_100C_1v95` | 1.95 | 2.224 | -0.41849 | 0 | 0 | 1 | -0.41849 | 633.408 | constrained |
| `ff_n40C_1v65` | 1.65 | -0.72715 | -0.55524 | 31 | -14.158 | 1 | -0.55524 | 470.804 | constrained |
| `ff_n40C_1v76` | 1.76 | 0.8378 | -0.4889 | 0 | 0 | 1 | -0.4889 | 536.484 | constrained |
| `ff_n40C_1v95` | 1.95 | 2.5667 | -0.41279 | 0 | 0 | 1 | -0.41279 | 640.769 | constrained |
| `ss_n40C_1v76` | 1.76 | -6.84937 | -0.9739 | 36 | -217.637 | 1 | -0.9739 | 258.816 | constrained |
| `tt_025C_1v80` | 1.80 | -1.60738 | -0.61863 | 36 | -40.7715 | 1 | -0.61863 | 418.094 | constrained |
| `tt_100C_1v80` | 1.80 | -1.912 | -0.61404 | 36 | -52.0357 | 1 | -0.61404 | 423.387 | constrained |

**Asynchronous-clock-groups reading** (cross-domain paths not timed):

| corner | supply (V) | worst setup (ns) | worst hold (ns) | setup viol. endpoints | setup TNS (ns) | hold viol. endpoints | hold TNS (ns) | fmax (MHz) | status |
|---|---|---|---|---|---|---|---|---|---|
| `ff_100C_1v65` | 1.65 | 9.20042 | 0.30126 | 0 | 0 | 0 | 0 | 505.455 | constrained |
| `ff_100C_1v95` | 1.95 | 9.41887 | 0.24024 | 0 | 0 | 0 | 0 | 633.408 | constrained |
| `ff_n40C_1v65` | 1.65 | 8.82615 | 0.30496 | 0 | 0 | 0 | 0 | 470.804 | constrained |
| `ff_n40C_1v76` | 1.76 | 9.02071 | 0.26895 | 0 | 0 | 0 | 0 | 536.484 | constrained |
| `ff_n40C_1v95` | 1.95 | 9.2364 | 0.22728 | 0 | 0 | 0 | 0 | 640.769 | constrained |
| `ss_n40C_1v76` | 1.76 | 8.78678 | 0.56253 | 0 | 0 | 0 | 0 | 258.816 | constrained |
| `tt_025C_1v80` | 1.80 | 9.17244 | 0.36122 | 0 | 0 | 0 | 0 | 418.094 | constrained |
| `tt_100C_1v80` | 1.80 | 9.19286 | 0.36859 | 0 | 0 | 0 | 0 | 423.387 | constrained |

### Per-clock worst paths (in-window corners)

The response reports one worst row per path group without naming the group; the split below attributes each row by capture register -- an endpoint under `u_cap/` is the strobe (`hb_rwds_i`) domain, every other endpoint the `clk` domain -- with the related reading's rows before the asynchronous reading's, setup before hold within each:

| corner | clock | side | worst path | slack (ns) |
|---|---|---|---|---|
| `ff_100C_1v65` | `clk` | setup (related) | `u_cap/_867_/Q` -> `_526_/D` | -0.04422 |
| `ff_100C_1v65` | `hb_rwds_i` | setup (related) | `u_cap/_954_/Q` -> `u_cap/_895_/D` | 9.20042 |
| `ff_100C_1v65` | `clk` | hold (related) | `hb_rwds_i` -> `u_fsm/_2338_/D` | -0.51568 |
| `ff_100C_1v65` | `hb_rwds_i` | hold (related) | `u_cap/_950_/Q` -> `u_cap/_949_/D` | 0.38903 |
| `ff_100C_1v65` | `clk` | setup (async) | `u_out/_45_/Q` -> `u_out/_25_/D` | 9.70765 |
| `ff_100C_1v65` | `hb_rwds_i` | setup (async) | `u_cap/_954_/Q` -> `u_cap/_895_/D` | 9.20042 |
| `ff_100C_1v65` | `hb_rwds_i` | hold (async) | `u_cap/_937_/Q` -> `u_cap/_941_/D` | 0.30126 |
| `ff_100C_1v95` | `clk` | setup (related) | `u_cap/_867_/Q` -> `_526_/D` | 2.224 |
| `ff_100C_1v95` | `hb_rwds_i` | setup (related) | `u_cap/_954_/Q` -> `u_cap/_895_/D` | 9.41887 |
| `ff_100C_1v95` | `clk` | hold (related) | `hb_rwds_i` -> `u_fsm/_2338_/D` | -0.41849 |
| `ff_100C_1v95` | `hb_rwds_i` | hold (related) | `u_cap/_950_/Q` -> `u_cap/_949_/D` | 0.31521 |
| `ff_100C_1v95` | `clk` | setup (async) | `u_out/_45_/Q` -> `u_out/_25_/D` | 9.76781 |
| `ff_100C_1v95` | `hb_rwds_i` | setup (async) | `u_cap/_954_/Q` -> `u_cap/_895_/D` | 9.41887 |
| `ff_100C_1v95` | `hb_rwds_i` | hold (async) | `u_cap/_937_/Q` -> `u_cap/_941_/D` | 0.24024 |
| `ff_n40C_1v65` | `clk` | setup (related) | `u_cap/_867_/Q` -> `_526_/D` | -0.72715 |
| `ff_n40C_1v65` | `hb_rwds_i` | setup (related) | `u_cap/_954_/Q` -> `u_cap/_895_/D` | 8.82615 |
| `ff_n40C_1v65` | `clk` | hold (related) | `hb_rwds_i` -> `u_fsm/_2338_/D` | -0.55524 |
| `ff_n40C_1v65` | `hb_rwds_i` | hold (related) | `u_cap/_950_/Q` -> `u_cap/_949_/D` | 0.39409 |
| `ff_n40C_1v65` | `clk` | setup (async) | `u_out/_47_/Q` -> `u_out/_27_/D` | 9.70221 |
| `ff_n40C_1v65` | `hb_rwds_i` | setup (async) | `u_cap/_954_/Q` -> `u_cap/_895_/D` | 8.82615 |
| `ff_n40C_1v65` | `hb_rwds_i` | hold (async) | `u_cap/_937_/Q` -> `u_cap/_941_/D` | 0.30496 |
| `ff_n40C_1v76` | `clk` | setup (related) | `u_cap/_867_/Q` -> `_526_/D` | 0.8378 |
| `ff_n40C_1v76` | `hb_rwds_i` | setup (related) | `u_cap/_954_/Q` -> `u_cap/_895_/D` | 9.02071 |
| `ff_n40C_1v76` | `clk` | hold (related) | `hb_rwds_i` -> `u_fsm/_2338_/D` | -0.4889 |
| `ff_n40C_1v76` | `hb_rwds_i` | hold (related) | `u_cap/_950_/Q` -> `u_cap/_949_/D` | 0.35264 |
| `ff_n40C_1v76` | `clk` | setup (async) | `u_out/_47_/Q` -> `u_out/_27_/D` | 9.7423 |
| `ff_n40C_1v76` | `hb_rwds_i` | setup (async) | `u_cap/_954_/Q` -> `u_cap/_895_/D` | 9.02071 |
| `ff_n40C_1v76` | `hb_rwds_i` | hold (async) | `u_cap/_937_/Q` -> `u_cap/_941_/D` | 0.26895 |
| `ff_n40C_1v95` | `clk` | setup (related) | `u_cap/_867_/Q` -> `_526_/D` | 2.5667 |
| `ff_n40C_1v95` | `hb_rwds_i` | setup (related) | `u_cap/_954_/Q` -> `u_cap/_895_/D` | 9.2364 |
| `ff_n40C_1v95` | `clk` | hold (related) | `hb_rwds_i` -> `u_fsm/_2338_/D` | -0.41279 |
| `ff_n40C_1v95` | `hb_rwds_i` | hold (related) | `u_cap/_950_/Q` -> `u_cap/_949_/D` | 0.30349 |
| `ff_n40C_1v95` | `clk` | setup (async) | `u_out/_45_/Q` -> `u_out/_25_/D` | 9.78448 |
| `ff_n40C_1v95` | `hb_rwds_i` | setup (async) | `u_cap/_954_/Q` -> `u_cap/_895_/D` | 9.2364 |
| `ff_n40C_1v95` | `hb_rwds_i` | hold (async) | `u_cap/_937_/Q` -> `u_cap/_941_/D` | 0.22728 |
| `ss_n40C_1v76` | `clk` | setup (related) | `u_cap/_846_/Q` -> `_521_/D` | -6.84937 |
| `ss_n40C_1v76` | `hb_rwds_i` | setup (related) | `u_cap/_954_/Q` -> `u_cap/_895_/D` | 8.78678 |
| `ss_n40C_1v76` | `clk` | hold (related) | `hb_rwds_i` -> `u_fsm/_2338_/D` | -0.9739 |
| `ss_n40C_1v76` | `hb_rwds_i` | hold (related) | `u_cap/_950_/Q` -> `u_cap/_949_/D` | 0.71753 |
| `ss_n40C_1v76` | `clk` | setup (async) | `u_out/_47_/Q` -> `u_out/_27_/D` | 9.4522 |
| `ss_n40C_1v76` | `hb_rwds_i` | setup (async) | `u_cap/_954_/Q` -> `u_cap/_895_/D` | 8.78678 |
| `ss_n40C_1v76` | `hb_rwds_i` | hold (async) | `u_cap/_937_/Q` -> `u_cap/_941_/D` | 0.56253 |
| `tt_025C_1v80` | `clk` | setup (related) | `u_cap/_862_/Q` -> `_521_/D` | -1.60738 |
| `tt_025C_1v80` | `hb_rwds_i` | setup (related) | `u_cap/_954_/Q` -> `u_cap/_895_/D` | 9.17244 |
| `tt_025C_1v80` | `clk` | hold (related) | `hb_rwds_i` -> `u_fsm/_2338_/D` | -0.61863 |
| `tt_025C_1v80` | `hb_rwds_i` | hold (related) | `u_cap/_950_/Q` -> `u_cap/_949_/D` | 0.46784 |
| `tt_025C_1v80` | `clk` | setup (async) | `u_out/_45_/Q` -> `u_out/_25_/D` | 9.65765 |
| `tt_025C_1v80` | `hb_rwds_i` | setup (async) | `u_cap/_954_/Q` -> `u_cap/_895_/D` | 9.17244 |
| `tt_025C_1v80` | `hb_rwds_i` | hold (async) | `u_cap/_937_/Q` -> `u_cap/_941_/D` | 0.36122 |
| `tt_100C_1v80` | `clk` | setup (related) | `u_cap/_862_/Q` -> `_521_/D` | -1.912 |
| `tt_100C_1v80` | `hb_rwds_i` | setup (related) | `u_cap/_954_/Q` -> `u_cap/_895_/D` | 9.19286 |
| `tt_100C_1v80` | `clk` | hold (related) | `hb_rwds_i` -> `u_fsm/_2338_/D` | -0.61404 |
| `tt_100C_1v80` | `hb_rwds_i` | hold (related) | `u_cap/_950_/Q` -> `u_cap/_949_/D` | 0.47806 |
| `tt_100C_1v80` | `clk` | setup (async) | `u_out/_45_/Q` -> `u_out/_25_/D` | 9.64774 |
| `tt_100C_1v80` | `hb_rwds_i` | setup (async) | `u_cap/_954_/Q` -> `u_cap/_895_/D` | 9.19286 |
| `tt_100C_1v80` | `hb_rwds_i` | hold (async) | `u_cap/_937_/Q` -> `u_cap/_941_/D` | 0.36859 |

## Findings (negative in-window slack)

- **hold -0.9739 ns worst** (at `ss_n40C_1v76`), `hb_rwds_i` -> `u_fsm/_2338_/D` -- related reading at `ff_100C_1v65` (-0.51568), `ff_100C_1v95` (-0.41849), `ff_n40C_1v65` (-0.55524), `ff_n40C_1v76` (-0.4889), `ff_n40C_1v95` (-0.41279), `ss_n40C_1v76` (-0.9739), `tt_025C_1v80` (-0.61863), `tt_100C_1v80` (-0.61404). Design-iteration issue: no design-iteration issue filed yet.
- **setup -6.84937 ns worst** (at `ss_n40C_1v76`), `u_cap/_846_/Q` -> `_521_/D` -- related reading at `ss_n40C_1v76` (-6.84937). Design-iteration issue: no design-iteration issue filed yet.
- **setup -1.912 ns worst** (at `tt_100C_1v80`), `u_cap/_862_/Q` -> `_521_/D` -- related reading at `tt_025C_1v80` (-1.60738), `tt_100C_1v80` (-1.912). Design-iteration issue: no design-iteration issue filed yet.
- **setup -0.72715 ns worst** (at `ff_n40C_1v65`), `u_cap/_867_/Q` -> `_526_/D` -- related reading at `ff_100C_1v65` (-0.04422), `ff_n40C_1v65` (-0.72715). Design-iteration issue: no design-iteration issue filed yet.

**Width.** The bullets above name only the *worst row per path group*; the response's per-corner counts (the `viol. endpoints` / `TNS` columns of the tables above) show the setup side is much wider than the named paths. Under the related reading the nominal corners carry tens of violating setup endpoints, not two. **Which endpoints they are is not measured here**: `worst_paths_by_group` is worst-per-group only and the pinned klt emits no violating-endpoint list (klayout-tools#7418). That they are all cross-domain paths into one capture bus is a **hypothesis** (the count is of the order of a 32-bit register bus), not a result of this record.

## Corners outside it (reported, not graded)

The PDK ships liberty at supplies decision 0004's window excludes. These 8 corners are recorded and printed, and the target does not fail on them, exactly as `make hyperram-sta` reports them.

**Related-clocks reading:**

| corner | supply (V) | worst setup (ns) | worst hold (ns) | setup viol. endpoints | setup TNS (ns) | hold viol. endpoints | hold TNS (ns) | fmax (MHz) | status |
|---|---|---|---|---|---|---|---|---|---|
| `ff_n40C_1v56` | 1.56 | -2.54604 | -0.62998 | 36 | -77.6321 | 1 | -0.62998 | 414.279 | constrained |
| `ss_100C_1v40` | 1.40 | -25.8894 | -1.56085 | 36 | -883.71 | 1 | -1.56085 | 164.124 | constrained |
| `ss_100C_1v60` | 1.60 | -14.0541 | -1.11939 | 36 | -472.719 | 1 | -1.11939 | 229.778 | constrained |
| `ss_n40C_1v28` | 1.28 | -73.5132 | -3.77942 | 273 | -4959.16 | 1 | -3.77942 | 66.2508 | constrained |
| `ss_n40C_1v35` | 1.35 | -46.9273 | -2.71362 | 186 | -2114.51 | 1 | -2.71362 | 100.323 | constrained |
| `ss_n40C_1v40` | 1.40 | -35.5896 | -2.22689 | 87 | -1242.93 | 1 | -2.22689 | 120.239 | constrained |
| `ss_n40C_1v44` | 1.44 | -28.9858 | -1.94798 | 36 | -979.345 | 1 | -1.94798 | 125.206 | constrained |
| `ss_n40C_1v60` | 1.60 | -13.9204 | -1.28669 | 36 | -461.011 | 1 | -1.28669 | 202.693 | constrained |

**Asynchronous-clock-groups reading:**

| corner | supply (V) | worst setup (ns) | worst hold (ns) | setup viol. endpoints | setup TNS (ns) | hold viol. endpoints | hold TNS (ns) | fmax (MHz) | status |
|---|---|---|---|---|---|---|---|---|---|
| `ff_n40C_1v56` | 1.56 | 8.60339 | 0.3441 | 0 | 0 | 0 | 0 | 414.279 | constrained |
| `ss_100C_1v40` | 1.40 | 4.22186 | 1.06005 | 0 | 0 | 0 | 0 | 164.124 | constrained |
| `ss_100C_1v60` | 1.60 | 8.70098 | 0.73515 | 0 | 0 | 0 | 0 | 229.778 | constrained |
| `ss_n40C_1v28` | 1.28 | -20.7324 | 2.15591 | 269 | -2646.75 | 0 | 0 | 66.2508 | constrained |
| `ss_n40C_1v35` | 1.35 | -7.93746 | 1.58046 | 150 | -516.911 | 0 | 0 | 100.323 | constrained |
| `ss_n40C_1v40` | 1.40 | -2.50176 | 1.3078 | 51 | -35.8532 | 0 | 0 | 120.239 | constrained |
| `ss_n40C_1v44` | 1.44 | 0.65723 | 1.14408 | 0 | 0 | 0 | 0 | 125.206 | constrained |
| `ss_n40C_1v60` | 1.60 | 7.99203 | 0.75734 | 0 | 0 | 0 | 0 | 202.693 | constrained |

## What was not timed

`constraint_completeness` is `incomplete` and the target does not gate on it. **Unclocked registers: 0 at every corner of both readings** -- declaring `hb_rwds_i` clocks the 143 registers the pre-layout record left unclocked (every flop under `u_cap/`, on `rwds_d`). 137 endpoints remain unconstrained, all boundary-condition gaps, in three classes:

- **Outputs without an output delay** -- `wb_ack`, `wb_stall`, `wb_dat_r[31:0]`, `cfg_rdata[15:0]`, `hb_ck`, `hb_cs_n`, `hb_reset_n`, `hb_dq_o[7:0]`, `hb_dq_oe`, `hb_rwds_o`, `hb_rwds_oe`: the spec states no `clk`-referenced output budget (above).
- **The DQ capture inputs** -- `hb_dq_i[7:0]` and the `u_cap/` data pins they feed: the one constraint that matters for read capture is the DQ-to-RWDS relationship, which the pinned klt cannot express (I/O delays are primary-clock-only, klayout-tools#7399). **The DQ-versus-RWDS capture check itself is therefore not in this record**; no local OpenSTA script or checker stands in for it. Its SPICE halves are the delay-chain campaign (#99) and the pad timing (#98, the I/O ring sibling).
- **Inputs without an input delay** -- `rst_n` and the `wb_*`/`cfg_*` ports: same absence of a stated figure (the Wishbone rows are functional-only in the draft spec).

### SPEF annotation gaps

The SPEF names 2440 of 2458 design nets; `annotation_complete` is `false`. The response's `design_nets_missing_sample` names all 18 uncorrelated nets: `VDD`, `u_fsm/_1017_`, `u_fsm/_1018_`, `u_fsm/_1019_`, `u_fsm/_1020_`, `u_fsm/_1021_`, `u_fsm/_1022_`, `u_fsm/_1023_`, `u_fsm/_1024_`, `u_fsm/_1025_`, `u_fsm/_1026_`, `u_fsm/_1027_`, `u_fsm/_1028_`, `u_fsm/_1029_`, `u_fsm/_1030_`, `u_fsm/_1031_`, `u_fsm/_1032_`, `u_fsm/_1033_`. Inspected against the committed DEF and routed netlist, the class is: `VDD` (a power net, which a signal SPEF does not extract) and 17 nets that are each the output of a `sky130_fd_sc_hd__conb_1` constant tie cell driving **no other pin** -- unrouted, unextracted, on no timed path. That they still force `annotation_complete: false` is klayout-tools#7367. Separately, `read_spef` discarded 966 records with STA-1650/1648 warnings: every backslash-escaped bus-bracket net name (`clknet_*dly[N]`, `u_cap/mem[N][M]`, ...) is rejected by the reader while klt's own correlation un-escapes it, so those nets' parasitics -- including the CK delay-chain clock nets -- are not in the timing: klayout-tools#7401. The slack numbers above are real-parasitics only to that extent; DEF/SPEF hashes in this note's header pin the inputs.

## What this does not prove

This is the **post-route, all-core, strobe-clocked** timing half of what T1 item 5 asks a ratified spec to cite -- prepared so item 5 is one manifest edit away once #2 closes, and cited by **no** manifest item in this PR: which corners bind is the ratifier's (C4), and the tiers doc makes a verdict against a draft spec provisional. **No spec row is called met here.** Not proven, each for the stated reason: read capture at the pins and its margin (rows 11-12 -- the DQ/RWDS relationship is not expressible here, above), the write path (row 14 -- needs the pads), timing at the pins (row 19 -- pads and the core-to-pad seam are the I/O ring sibling's, compared by name in the repo README). The manifest, `spec/` and decision 0004 are untouched by this target.

Also not here: a settled strobe-domain modelling choice (#2, C4); the SDF-annotated bench run (#171); max-transition/max-capacitance repair (#173, open -- the DEF/SPEF may regenerate under it, and the freshness gate will catch that); any claim about 100 MHz.

<!-- sta-postroute-inputs def=sha256:4e411f02ef1317f3b2f025a4ee8b0ae95c75e932f8d91f96e7e952e93a3d6e0f spef=sha256:01ff0233809e69a8ca8ebcd9d0a617d6223431e1372751a4b7eb2a350b7fa101 request=sha256:bd55bccbb25afc29d7b260fec3ccdd598c1d7cb7d91b209323e1db061250763a request-async=sha256:eb626c14984b28ecc5543cfeaaa787926fb1e2aa6012dbb1b3dbab69c16325ae -->
