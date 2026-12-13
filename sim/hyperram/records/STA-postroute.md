# Post-route multi-corner STA of the routed DEF + SPEF, RWDS strobe clock declared (issue #172)

`make hyperram-sta-postroute` -> [`sta-postroute.json`](sta-postroute.json) (clocks left **related**) and [`sta-postroute-async.json`](sta-postroute-async.json) (the same request with `clk` and `hb_rwds_i` in asynchronous `clock_groups`), the unmodified `klt sta` responses. Requests: [`flow/sta-hyperram-postroute.json`](../../../flow/sta-hyperram-postroute.json) and [`flow/sta-hyperram-postroute-async.json`](../../../flow/sta-hyperram-postroute-async.json) -- `def` + `spef` mode on `layout/records/hyperram_ctrl.def` and `layout/records/hyperram_ctrl.spef`, `constraints.propagated_clock: true`, and `constraints.clocks` declaring `clk` (primary; target-spec row 1) **and** `hb_rwds_i` at the same 20.0 ns, so the strobe propagates through the `hr_tap_delay` chain to the `u_cap/` capture flops; all 16 shipped `sky130_fd_sc_hd` corners in one round trip per reading.

- DEF: `layout/records/hyperram_ctrl.def`, sha256:146c9cc2eb2ca147db8a9598b2ec7e330f83c3605cc7e90428313fa3ca80c8d8.
- SPEF: `layout/records/hyperram_ctrl.spef`, sha256:4b3956e13959fa2dbebfc32eaefcc349b001530fe15a0828b667903b04d935a9.
- Engine: openroad 26Q3-1510-g6cb3f2b704; klt 0.9.2; PDK open_pdks f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7.
- `hyperram_ctrl`, status `ok`, `geometry_source: routed`, `clock_mode: propagated`, and `timing_status: constrained` at every corner of both readings.

## What was assumed

Read out of the responses, not asserted here:

- **Propagated clock** (`clock_mode: "propagated"`) on both declared clocks: hold/removal includes the clock-tree insertion delay and skew the DEF carries, and, for the strobe, the `hr_tap_delay` chain it propagates through. The latency evidence block reports a worst network latency of 2.35577 ns and a `clock_sinks` field of 5 -- which equals the length of its own `clock_sinks_sample` (u_cap/_933_/CLK, u_cap/_826_/CLK, u_out/_24_/CLK, u_out/_21_/CLK, _436_/CLK), so it is the sample size, **not** the design's sink count (the routed DEF has hundreds of flops), reported as klayout-tools#7417.
- **Routed geometry, real parasitics to the extent the SPEF annotated** (`def_path` and `spef_path` name the committed `layout/records/hyperram_ctrl.def` / `layout/records/hyperram_ctrl.spef`). The SPEF session names 2376 of 2394 design nets (`annotation_complete: false`) -- the gaps are named below.
- **Two clocks, relationship unsettled.** `clk` is primary; `hb_rwds_i` is declared as a second clock at the same period so the capture domain is timed rather than unclocked. Whether the strobe domain is synchronous, asynchronous, or something phase-specific to the read burst is decision **C4 in #2**, not this record's: the two responses are the **related** reading (cross-domain paths timed as synchronous -- conservative) and the **asynchronous** reading (they are not timed at all). **Every number below is provisional on whichever of those two assumptions it sits beside, pending #2.**
- **No I/O delays.** The draft spec states no setup/hold figure for any port relative to `clk` (its boundary figures -- tIS/tIH, tCSS, tCKD -- are HyperBus-pin-to-HyperBus-pin numbers, not core-clock numbers), so none is guessed: every input and output is left unconstrained and counted below. A scalar default is not an option either: the pinned klt applies I/O delays relative to the primary clock only, would land one on `hb_rwds_i` itself, and cannot express a DQ input delay relative to the strobe clock at all (klayout-tools#7399).
- **No false paths.** `constraints.false_path_from` is deliberately absent; hiding the capture path is what this record exists not to do.

## Corners inside the ratified supply window (graded)

Decision 0004 puts the core supply at 1.8 V +/- 10 %, i.e. 1.62-1.98 V. Unlike `make hyperram-sta`, this target does **not** fail on a negative slack at these 8 corners: under an unsettled clock relationship a failing cross-domain path is a finding for the ratifier and a filed design-iteration issue, not a gate to relax the request against. Each negative below is linked. The `fmax (MHz)` column is OpenSTA's own extrapolation over the `clk` domain, reported as the response carries it and graded by nothing here.

**Related-clocks reading** (cross-domain paths timed as synchronous):

| corner | supply (V) | worst setup (ns) | worst hold (ns) | setup viol. endpoints | setup TNS (ns) | hold viol. endpoints | hold TNS (ns) | fmax (MHz) | status |
|---|---|---|---|---|---|---|---|---|---|
| `ff_100C_1v65` | 1.65 | 0.13618 | -0.55683 | 0 | 0 | 1 | -0.55683 | 586.99 | constrained |
| `ff_100C_1v95` | 1.95 | 2.36939 | -0.44861 | 0 | 0 | 1 | -0.44861 | 755.178 | constrained |
| `ff_n40C_1v65` | 1.65 | -0.54873 | -0.60817 | 32 | -9.43937 | 1 | -0.60817 | 533.914 | constrained |
| `ff_n40C_1v76` | 1.76 | 0.99808 | -0.53248 | 0 | 0 | 1 | -0.53248 | 617.328 | constrained |
| `ff_n40C_1v95` | 1.95 | 2.7023 | -0.44635 | 0 | 0 | 1 | -0.44635 | 749.625 | constrained |
| `ss_n40C_1v76` | 1.76 | -6.41108 | -1.06793 | 36 | -206.876 | 1 | -1.06793 | 288.982 | constrained |
| `tt_025C_1v80` | 1.80 | -1.34216 | -0.67265 | 32 | -33.5947 | 1 | -0.67265 | 477.812 | constrained |
| `tt_100C_1v80` | 1.80 | -1.64412 | -0.66344 | 36 | -43.5182 | 1 | -0.66344 | 487.04 | constrained |

**Asynchronous-clock-groups reading** (cross-domain paths not timed):

| corner | supply (V) | worst setup (ns) | worst hold (ns) | setup viol. endpoints | setup TNS (ns) | hold viol. endpoints | hold TNS (ns) | fmax (MHz) | status |
|---|---|---|---|---|---|---|---|---|---|
| `ff_100C_1v65` | 1.65 | 9.0921 | 0.29945 | 0 | 0 | 0 | 0 | 586.99 | constrained |
| `ff_100C_1v95` | 1.95 | 9.34305 | 0.23612 | 0 | 0 | 0 | 0 | 755.178 | constrained |
| `ff_n40C_1v65` | 1.65 | 8.66551 | 0.3031 | 0 | 0 | 0 | 0 | 533.914 | constrained |
| `ff_n40C_1v76` | 1.76 | 8.89102 | 0.26735 | 0 | 0 | 0 | 0 | 617.328 | constrained |
| `ff_n40C_1v95` | 1.95 | 9.13775 | 0.22598 | 0 | 0 | 0 | 0 | 749.625 | constrained |
| `ss_n40C_1v76` | 1.76 | 8.47012 | 0.55903 | 0 | 0 | 0 | 0 | 288.982 | constrained |
| `tt_025C_1v80` | 1.80 | 9.0267 | 0.35904 | 0 | 0 | 0 | 0 | 477.812 | constrained |
| `tt_100C_1v80` | 1.80 | 9.06888 | 0.36639 | 0 | 0 | 0 | 0 | 487.04 | constrained |

### Per-clock worst paths (in-window corners)

The response reports one worst row per path group without naming the group; the split below attributes each row by capture register -- an endpoint under `u_cap/` is the strobe (`hb_rwds_i`) domain, every other endpoint the `clk` domain -- with the related reading's rows before the asynchronous reading's, setup before hold within each:

| corner | clock | side | worst path | slack (ns) |
|---|---|---|---|---|
| `ff_100C_1v65` | `clk` | setup (related) | `u_cap/_854_/Q` -> `_513_/D` | 0.13618 |
| `ff_100C_1v65` | `hb_rwds_i` | setup (related) | `u_cap/_952_/Q` -> `u_cap/_925_/D` | 9.0921 |
| `ff_100C_1v65` | `clk` | hold (related) | `hb_rwds_i` -> `u_fsm/_2208_/D` | -0.55683 |
| `ff_100C_1v65` | `hb_rwds_i` | hold (related) | `u_cap/_944_/Q` -> `u_cap/_920_/DE` | 0.33654 |
| `ff_100C_1v65` | `clk` | setup (async) | `u_out/_40_/Q` -> `u_out/_20_/D` | 9.69633 |
| `ff_100C_1v65` | `hb_rwds_i` | setup (async) | `u_cap/_952_/Q` -> `u_cap/_925_/D` | 9.0921 |
| `ff_100C_1v65` | `hb_rwds_i` | hold (async) | `u_cap/_937_/Q` -> `u_cap/_941_/D` | 0.29945 |
| `ff_100C_1v95` | `clk` | setup (related) | `u_cap/_854_/Q` -> `_513_/D` | 2.36939 |
| `ff_100C_1v95` | `hb_rwds_i` | setup (related) | `u_cap/_952_/Q` -> `u_cap/_925_/D` | 9.34305 |
| `ff_100C_1v95` | `clk` | hold (related) | `hb_rwds_i` -> `u_fsm/_2208_/D` | -0.44861 |
| `ff_100C_1v95` | `hb_rwds_i` | hold (related) | `u_cap/_944_/Q` -> `u_cap/_920_/DE` | 0.23612 |
| `ff_100C_1v95` | `clk` | setup (async) | `u_out/_40_/Q` -> `u_out/_20_/D` | 9.75967 |
| `ff_100C_1v95` | `hb_rwds_i` | setup (async) | `u_cap/_952_/Q` -> `u_cap/_925_/D` | 9.34305 |
| `ff_100C_1v95` | `hb_rwds_i` | hold (async) | `u_cap/_944_/Q` -> `u_cap/_920_/DE` | 0.23612 |
| `ff_n40C_1v65` | `clk` | setup (related) | `u_cap/_854_/Q` -> `_513_/D` | -0.54873 |
| `ff_n40C_1v65` | `hb_rwds_i` | setup (related) | `u_cap/_952_/Q` -> `u_cap/_925_/D` | 8.66551 |
| `ff_n40C_1v65` | `clk` | hold (related) | `hb_rwds_i` -> `u_fsm/_2208_/D` | -0.60817 |
| `ff_n40C_1v65` | `hb_rwds_i` | hold (related) | `u_cap/_945_/Q` -> `u_cap/_881_/DE` | 0.38971 |
| `ff_n40C_1v65` | `clk` | setup (async) | `u_out/_40_/Q` -> `u_out/_20_/D` | 9.68585 |
| `ff_n40C_1v65` | `hb_rwds_i` | setup (async) | `u_cap/_952_/Q` -> `u_cap/_925_/D` | 8.66551 |
| `ff_n40C_1v65` | `hb_rwds_i` | hold (async) | `u_cap/_937_/Q` -> `u_cap/_941_/D` | 0.3031 |
| `ff_n40C_1v76` | `clk` | setup (related) | `u_cap/_854_/Q` -> `_513_/D` | 0.99808 |
| `ff_n40C_1v76` | `hb_rwds_i` | setup (related) | `u_cap/_952_/Q` -> `u_cap/_925_/D` | 8.89102 |
| `ff_n40C_1v76` | `clk` | hold (related) | `hb_rwds_i` -> `u_fsm/_2208_/D` | -0.53247 |
| `ff_n40C_1v76` | `hb_rwds_i` | hold (related) | `u_cap/_946_/Q` -> `u_cap/_920_/DE` | 0.32276 |
| `ff_n40C_1v76` | `clk` | setup (async) | `u_out/_40_/Q` -> `u_out/_20_/D` | 9.72927 |
| `ff_n40C_1v76` | `hb_rwds_i` | setup (async) | `u_cap/_952_/Q` -> `u_cap/_925_/D` | 8.89102 |
| `ff_n40C_1v76` | `hb_rwds_i` | hold (async) | `u_cap/_937_/Q` -> `u_cap/_941_/D` | 0.26735 |
| `ff_n40C_1v95` | `clk` | setup (related) | `u_cap/_854_/Q` -> `_513_/D` | 2.7023 |
| `ff_n40C_1v95` | `hb_rwds_i` | setup (related) | `u_cap/_952_/Q` -> `u_cap/_925_/D` | 9.13775 |
| `ff_n40C_1v95` | `clk` | hold (related) | `hb_rwds_i` -> `u_fsm/_2208_/D` | -0.44635 |
| `ff_n40C_1v95` | `hb_rwds_i` | hold (related) | `u_cap/_944_/Q` -> `u_cap/_920_/DE` | 0.24985 |
| `ff_n40C_1v95` | `clk` | setup (async) | `u_out/_40_/Q` -> `u_out/_20_/D` | 9.77462 |
| `ff_n40C_1v95` | `hb_rwds_i` | setup (async) | `u_cap/_952_/Q` -> `u_cap/_925_/D` | 9.13775 |
| `ff_n40C_1v95` | `hb_rwds_i` | hold (async) | `u_cap/_937_/Q` -> `u_cap/_941_/D` | 0.22598 |
| `ss_n40C_1v76` | `clk` | setup (related) | `u_cap/_854_/Q` -> `_513_/D` | -6.41108 |
| `ss_n40C_1v76` | `hb_rwds_i` | setup (related) | `u_cap/_952_/Q` -> `u_cap/_925_/D` | 8.47012 |
| `ss_n40C_1v76` | `clk` | hold (related) | `hb_rwds_i` -> `u_fsm/_2208_/D` | -1.06793 |
| `ss_n40C_1v76` | `hb_rwds_i` | hold (related) | `u_cap/_945_/Q` -> `u_cap/_881_/DE` | 0.63411 |
| `ss_n40C_1v76` | `clk` | setup (async) | `u_out/_40_/Q` -> `u_out/_20_/D` | 9.42243 |
| `ss_n40C_1v76` | `hb_rwds_i` | setup (async) | `u_cap/_952_/Q` -> `u_cap/_925_/D` | 8.47012 |
| `ss_n40C_1v76` | `hb_rwds_i` | hold (async) | `u_cap/_937_/Q` -> `u_cap/_941_/D` | 0.55903 |
| `tt_025C_1v80` | `clk` | setup (related) | `u_cap/_854_/Q` -> `_513_/D` | -1.34216 |
| `tt_025C_1v80` | `hb_rwds_i` | setup (related) | `u_cap/_952_/Q` -> `u_cap/_925_/D` | 9.0267 |
| `tt_025C_1v80` | `clk` | hold (related) | `hb_rwds_i` -> `u_fsm/_2208_/D` | -0.67265 |
| `tt_025C_1v80` | `hb_rwds_i` | hold (related) | `u_cap/_944_/Q` -> `u_cap/_920_/DE` | 0.38482 |
| `tt_025C_1v80` | `clk` | setup (async) | `u_out/_40_/Q` -> `u_out/_20_/D` | 9.6418 |
| `tt_025C_1v80` | `hb_rwds_i` | setup (async) | `u_cap/_952_/Q` -> `u_cap/_925_/D` | 9.0267 |
| `tt_025C_1v80` | `hb_rwds_i` | hold (async) | `u_cap/_937_/Q` -> `u_cap/_941_/D` | 0.35904 |
| `tt_100C_1v80` | `clk` | setup (related) | `u_cap/_854_/Q` -> `_513_/D` | -1.64412 |
| `tt_100C_1v80` | `hb_rwds_i` | setup (related) | `u_cap/_952_/Q` -> `u_cap/_925_/D` | 9.06888 |
| `tt_100C_1v80` | `clk` | hold (related) | `hb_rwds_i` -> `u_fsm/_2208_/D` | -0.66344 |
| `tt_100C_1v80` | `hb_rwds_i` | hold (related) | `u_cap/_944_/Q` -> `u_cap/_920_/DE` | 0.38534 |
| `tt_100C_1v80` | `clk` | setup (async) | `u_out/_40_/Q` -> `u_out/_20_/D` | 9.63396 |
| `tt_100C_1v80` | `hb_rwds_i` | setup (async) | `u_cap/_952_/Q` -> `u_cap/_925_/D` | 9.06888 |
| `tt_100C_1v80` | `hb_rwds_i` | hold (async) | `u_cap/_937_/Q` -> `u_cap/_941_/D` | 0.36639 |

## Findings (negative in-window slack)

- **hold -1.06793 ns worst** (at `ss_n40C_1v76`), `hb_rwds_i` -> `u_fsm/_2208_/D` -- related reading at `ff_100C_1v65` (-0.55683), `ff_100C_1v95` (-0.44861), `ff_n40C_1v65` (-0.60817), `ff_n40C_1v76` (-0.53247), `ff_n40C_1v95` (-0.44635), `ss_n40C_1v76` (-1.06793), `tt_025C_1v80` (-0.67265), `tt_100C_1v80` (-0.66344). Design-iteration issue: no design-iteration issue filed yet.
- **setup -6.41108 ns worst** (at `ss_n40C_1v76`), `u_cap/_854_/Q` -> `_513_/D` -- related reading at `ff_n40C_1v65` (-0.54873), `ss_n40C_1v76` (-6.41108), `tt_025C_1v80` (-1.34216), `tt_100C_1v80` (-1.64412). Design-iteration issue: no design-iteration issue filed yet.

**Width.** The bullets above name only the *worst row per path group*; the response's per-corner counts (the `viol. endpoints` / `TNS` columns of the tables above) show the setup side is much wider than the named paths. Under the related reading the nominal corners carry tens of violating setup endpoints, not two. **Which endpoints they are is not measured here**: `worst_paths_by_group` is worst-per-group only and the pinned klt emits no violating-endpoint list (klayout-tools#7418). That they are all cross-domain paths into one capture bus is a **hypothesis** (the count is of the order of a 32-bit register bus), not a result of this record.

## Corners outside it (reported, not graded)

The PDK ships liberty at supplies decision 0004's window excludes. These 8 corners are recorded and printed, and the target does not fail on them, exactly as `make hyperram-sta` reports them.

**Related-clocks reading:**

| corner | supply (V) | worst setup (ns) | worst hold (ns) | setup viol. endpoints | setup TNS (ns) | hold viol. endpoints | hold TNS (ns) | fmax (MHz) | status |
|---|---|---|---|---|---|---|---|---|---|
| `ff_n40C_1v56` | 1.56 | -2.35051 | -0.69341 | 36 | -69.8521 | 1 | -0.69341 | 464.105 | constrained |
| `ss_100C_1v40` | 1.40 | -25.1502 | -1.70612 | 36 | -863.233 | 1 | -1.70612 | 170.646 | constrained |
| `ss_100C_1v60` | 1.60 | -13.5462 | -1.21652 | 36 | -457.656 | 1 | -1.21652 | 244.473 | constrained |
| `ss_n40C_1v28` | 1.28 | -71.642 | -4.27381 | 272 | -5041.96 | 1 | -4.27381 | 73.9403 | constrained |
| `ss_n40C_1v35` | 1.35 | -45.5213 | -3.05626 | 190 | -2092.8 | 1 | -3.05626 | 100.707 | constrained |
| `ss_n40C_1v40` | 1.40 | -34.4113 | -2.49663 | 59 | -1203.56 | 1 | -2.49663 | 121.112 | constrained |
| `ss_n40C_1v44` | 1.44 | -27.9283 | -2.17361 | 36 | -958.746 | 1 | -2.17361 | 140.186 | constrained |
| `ss_n40C_1v60` | 1.60 | -13.2934 | -1.427 | 36 | -446.931 | 1 | -1.427 | 211.512 | constrained |

**Asynchronous-clock-groups reading:**

| corner | supply (V) | worst setup (ns) | worst hold (ns) | setup viol. endpoints | setup TNS (ns) | hold viol. endpoints | hold TNS (ns) | fmax (MHz) | status |
|---|---|---|---|---|---|---|---|---|---|
| `ff_n40C_1v56` | 1.56 | 8.40534 | 0.34194 | 0 | 0 | 0 | 0 | 464.105 | constrained |
| `ss_100C_1v40` | 1.40 | 4.4763 | 1.05527 | 0 | 0 | 0 | 0 | 170.646 | constrained |
| `ss_100C_1v60` | 1.60 | 8.41951 | 0.73153 | 0 | 0 | 0 | 0 | 244.473 | constrained |
| `ss_n40C_1v28` | 1.28 | -19.9096 | 2.14307 | 268 | -2669.57 | 0 | 0 | 73.9403 | constrained |
| `ss_n40C_1v35` | 1.35 | -6.79054 | 1.57219 | 154 | -521.519 | 0 | 0 | 100.707 | constrained |
| `ss_n40C_1v40` | 1.40 | -1.6921 | 1.30086 | 23 | -18.6818 | 0 | 0 | 121.112 | constrained |
| `ss_n40C_1v44` | 1.44 | 1.28458 | 1.13736 | 0 | 0 | 0 | 0 | 140.186 | constrained |
| `ss_n40C_1v60` | 1.60 | 7.94254 | 0.75316 | 0 | 0 | 0 | 0 | 211.512 | constrained |

## What was not timed

`constraint_completeness` is `incomplete` and the target does not gate on it. **Unclocked registers: 0 at every corner of both readings** -- declaring `hb_rwds_i` clocks the 143 registers the pre-layout record left unclocked (every flop under `u_cap/`, on `rwds_d`). 137 endpoints remain unconstrained, all boundary-condition gaps, in three classes:

- **Outputs without an output delay** -- `wb_ack`, `wb_stall`, `wb_dat_r[31:0]`, `cfg_rdata[15:0]`, `hb_ck`, `hb_cs_n`, `hb_reset_n`, `hb_dq_o[7:0]`, `hb_dq_oe`, `hb_rwds_o`, `hb_rwds_oe`: the spec states no `clk`-referenced output budget (above).
- **The DQ capture inputs** -- `hb_dq_i[7:0]` and the `u_cap/` data pins they feed: the one constraint that matters for read capture is the DQ-to-RWDS relationship, which the pinned klt cannot express (I/O delays are primary-clock-only, klayout-tools#7399). **The DQ-versus-RWDS capture check itself is therefore not in this record**; no local OpenSTA script or checker stands in for it. Its SPICE halves are the delay-chain campaign (#99) and the pad timing (#98, the I/O ring sibling).
- **Inputs without an input delay** -- `rst_n` and the `wb_*`/`cfg_*` ports: same absence of a stated figure (the Wishbone rows are functional-only in the draft spec).

### SPEF annotation gaps

The SPEF names 2376 of 2394 design nets; `annotation_complete` is `false`. The response's `design_nets_missing_sample` names all 18 uncorrelated nets: `VDD`, `u_fsm/_0952_`, `u_fsm/_0953_`, `u_fsm/_0954_`, `u_fsm/_0955_`, `u_fsm/_0956_`, `u_fsm/_0957_`, `u_fsm/_0958_`, `u_fsm/_0959_`, `u_fsm/_0960_`, `u_fsm/_0961_`, `u_fsm/_0962_`, `u_fsm/_0963_`, `u_fsm/_0964_`, `u_fsm/_0965_`, `u_fsm/_0966_`, `u_fsm/_0967_`, `u_fsm/_0968_`. Inspected against the committed DEF and routed netlist, the class is: `VDD` (a power net, which a signal SPEF does not extract) and 17 nets that are each the output of a `sky130_fd_sc_hd__conb_1` constant tie cell driving **no other pin** (e.g. `u_fsm/_0955_` is `u_fsm/_2216_`'s `HI` and nothing else) -- unrouted, unextracted, on no timed path. That they still force `annotation_complete: false` is klayout-tools#7367. Separately, `read_spef` discarded 1043 records with STA-1650/1648 warnings: every backslash-escaped bus-bracket net name (`clknet_*dly[N]`, `u_cap/mem[N][M]`, ...) is rejected by the reader while klt's own correlation un-escapes it, so those nets' parasitics -- including the CK delay-chain clock nets -- are not in the timing: klayout-tools#7401. The slack numbers above are real-parasitics only to that extent; DEF/SPEF hashes in this note's header pin the inputs.

## What this does not prove

This is the **post-route, all-core, strobe-clocked** timing half of what T1 item 5 asks a ratified spec to cite -- prepared so item 5 is one manifest edit away once #2 closes, and cited by **no** manifest item in this PR: which corners bind is the ratifier's (C4), and the tiers doc makes a verdict against a draft spec provisional. **No spec row is called met here.** Not proven, each for the stated reason: read capture at the pins and its margin (rows 11-12 -- the DQ/RWDS relationship is not expressible here, above), the write path (row 14 -- needs the pads), timing at the pins (row 19 -- pads and the core-to-pad seam are the I/O ring sibling's, compared by name in the repo README). The manifest, `spec/` and decision 0004 are untouched by this target.

Also not here: a settled strobe-domain modelling choice (#2, C4); the SDF-annotated bench run (#171); max-transition/max-capacitance repair (#173, open -- the DEF/SPEF may regenerate under it, and the freshness gate will catch that); any claim about 100 MHz.

<!-- sta-postroute-inputs def=sha256:146c9cc2eb2ca147db8a9598b2ec7e330f83c3605cc7e90428313fa3ca80c8d8 spef=sha256:4b3956e13959fa2dbebfc32eaefcc349b001530fe15a0828b667903b04d935a9 request=sha256:bd55bccbb25afc29d7b260fec3ccdd598c1d7cb7d91b209323e1db061250763a request-async=sha256:eb626c14984b28ecc5543cfeaaa787926fb1e2aa6012dbb1b3dbab69c16325ae -->
