# layout

Routed layout of the controller core (`hyperram_ctrl`), T1 item 2. It is the
core only: no pad ring and no PLL (sibling repos, see the repo README scope).

## Re-run

```
scripts/setup-env.sh          # once; installs the pinned toolchain
make layout                   # klt place-and-route, then refresh layout/records/ and evidence/item2.json (~25 min)
make layout-check             # cheap: request inputs vs the committed response, GDS vs the item-2 envelope
```

`npm run check:ci` also checks, offline, that the committed netlist is the one
the committed response was routed from. An RTL fix that changes the netlist
ahead of its rebuild must commit `layout/STALE.json`, mark items 2, 3, 4 and 11
stale in `docs/ROADMAP.md` and add the stale banner to the repo README; the
exact format is in `scripts/check_layout_binding.py`. The marker must name
an open rebuild issue that will stay open when the netlist PR merges.
The rebuild removes the marker and updates those lines. CI rejects a marker
left behind after the route matches the netlist.
While a valid marker is present, `characterization.json` records
`layout_route_state: stale`, omits the synthesized-area figure and instance count
(`synth-stat.json` then describes a different netlist) and lists the benches the
routed SDF run predates. `area.json` stays as the older route wrote it.

`make layout` needs OpenROAD and the sky130A PDK (`PDK=sky130A`, the default
the Makefile exports). It reads the item-1 netlist
`sim/hyperram/records/hyperram_ctrl.netlist.v` through
`layout/place-and-route.json`; run `make hyperram-synth` first if the RTL
changed. After a re-run commit `layout/records/` and `evidence/item2.json`,
re-pin `manifests/sky130-hyperram-ctrl.json` (items 2, 3, 4 and 11) to the new
evidence and re-render the signoff record in the same PR.

[`scripts/fleet-regen-layout.sh`](../scripts/fleet-regen-layout.sh) runs netlist
regeneration first (pinned yowasp-yosys synthesis, STA re-run, the
32-chain-cell structural check, the item-1 attestation, whose freshness
command runs the byte-compare check), then place-and-route and its
dependents, checks, manifest re-pin and signoff re-render. The same heavy-image
fleet job runs post-route STA for both the related and asynchronous clock
interpretations and writes the typical-corner SDF. Placement is never edited by
hand.

After collecting the job outputs, run `make post-route-verify` with Icarus
13 or later to bind the controller bench report and checksums to the new routed
netlist and SDF. Re-pin item 7 in the manifest and re-render signoff using
the [manifest instructions](../manifests/README.md).

## Request

`layout/place-and-route.json`: `sky130_fd_sc_hd`, `tt_025C_1v80`, clock port
`clk` at 20 ns (50 MHz, target-spec row 1), 30 % utilisation, `sky130hd` PDN
preset (tapcells and `power.pdn`), seed 1, `target_stage: route`,
`post_route_spef`, `portable_paths`.

**Corner.** The request names one liberty corner, `tt_025C_1v80`. Decision 0004
(still *proposed (unratified)*) sets the core STA corner set to every liberty
corner in the pinned PDK; a P&R run optimises against one deck, and row 17
(area) is graded at `typ`, so typical was used. The response additionally
reports post-route slack at all 16 shipped corners (below). Nothing here closes
timing across the set; that is item 5.

## Records (`layout/records/`)

The committed #257 route used RTL from `c02e4fa`. Batch-fleet job
`rs-20261229T090835Z-c02e4faf-s00` ran `scripts/fleet-regen-layout.sh` on
2026-12-29 with klt 0.9.2 and OpenROAD `26Q4-1310-g98c6045c72`. The
[place-and-route response](records/place-and-route.response.json) binds the
netlist `sha256:04b1c2c48fb28524ac87c5674d550268643a7cdf6aa75c891fa01e85b95af679`.
The [synthesis record for that route](https://github.com/2AMLogic/sky130-hyperram-ctrl/blob/308686a7de74c46bda2f8c95d9077ed6904262fc/sim/hyperram/records/synth-stat.json) reports 2339
cells and 24 455.9552 µm² of synthesized cell area. The [area record](records/area.json)
reports a core area of 80 677.4 µm². DRC and ERC are clean, and LVS matches.
The read-completion repair and the #258 write preamble are awaiting a fleet rebuild, tracked in [STALE.json](STALE.json).

The standalone post-route STA was run on a dispatch worker with OpenROAD
`26Q3-1510-g6cb3f2b704`. At `tt_025C_1v80`, worst setup slack is −1.65987 ns
with [related clocks](../sim/hyperram/records/sta-postroute.json) and +9.10929 ns
with [asynchronous clock groups](../sim/hyperram/records/sta-postroute-async.json).
Both readings are provisional pending C4 in #2. See the
[STA note](../sim/hyperram/records/STA-postroute.md) for the corner tables.

> Earlier #257 run from `22126b6` (2026-12-29, batch-fleet job
> `rs-20261229T044825Z-22126b6c-s00`, records at `79dc6e4`). It routed
> `sha256:c7f796d9123a64998df713b34d4f85b607ac84142760184033b7b061cc254aab`
> (2304 cells, 24 722.5 µm²) to a core area of 81 847.2 µm². Its P&R
> response estimated +9.54683 ns setup slack at `tt_025C_1v80`.

> Regenerated for #170 on a batch-fleet heavy instance (2026-11-21,
> `scripts/fleet-regen-layout.sh`, pinned klt 0.9.2 + OpenROAD 26Q4-1310 +
> ciel-provisioned sky130A at open_pdks `f6eeac7dad085`): same RTL and the same
> pinned YoWASP Yosys, but klt 0.9.2 drives synthesis differently than the
> 0.8.0 pin did, so the re-synthesized netlist is a different mapping of the
> same design (2290 cells, 24 228.2 µm²) at
> `sha256:0f03005ab04a2fc45365680d543d13e1742a8e4288228c28eb279b0b94e463d7`,
> in `sim/hyperram/records/hyperram_ctrl.netlist.v`. The regeneration verified
> byte-for-byte synthesis at 0.9.2, re-minted `evidence/item1.json` before
> place-and-route, and passed the gate-level bench suite 43/43. Those records
> superseded the #101 records (netlist
> `sha256:5ea579ba0640d6d73dc84e04e410a889b0588b313785f2697c4f4cfbc38a9f64`,
> core 80 417.1 µm², worst setup slack -18.75 ns at `ss_n40C_1v28`, route DRC 0,
> antenna 1, tapcells 1060), which are not edited in place — the superseded
> numbers are quoted here and in the #101 records' commit (`2ff11a6`).
>
> The earlier regeneration banner, for #101 (2026-11-18, the same script at
> klt 0.8.0), recorded the post-tap-delay-refactor netlist (issue #101)
> superseding the #52 records (netlist
> `sha256:038c7e9a13aff7062aa1a0e5303707865c423f28995dc347cf0189c206409ca3`,
> core 82 372.8 µm², worst setup slack -27.28 ns at `ss_n40C_1v28`, route DRC 0,
> antenna 0, tapcells 1070), which in turn superseded the pre-#51 records
> (netlist `sha256:c0f912a10e0dcc2d73e673b4bcf9a76fdac99a705e9dea63bffc3a5dd3d40d0f`,
> core 83 687.8 µm², worst setup slack -24.29 ns at `ss_n40C_1v28`).

| File | What |
|---|---|
| `hyperram_ctrl.gds` | routed GDS, bound by `evidence/item2.json` |
| `hyperram_ctrl.def` | routed DEF |
| `hyperram_ctrl.routed.v` | as-built gate-level netlist (CTS buffers, antenna diodes); this one, not the pre-CTS netlist, goes to LVS (`layout/lvs/`) |
| `hyperram_ctrl.spef` | post-route parasitics |
| `place-and-route.response.json` | the `klt place-and-route --format json` response |
| `area.json` | core area against row 17 |

The response is klt's own, with two edits by `flow/hyperram.py`: artifact paths
point at `layout/records/` instead of the untracked scratch dir `layout/.klt/`,
and the per-stage log/script paths are dropped (the logs stay in the scratch
dir; their hashes stay in the response).

### Per-pin library rows are not retained (#179)

The `*_violation_count_vs_library` integers are all that is committed of the
per-corner library-limit electrical check. The per-pin rows behind each count
exist only in the OpenROAD engine stdout of the per-corner route sessions
(klt scrapes the counts from marker-delimited `report_check_types` blocks
there and keeps only the integer), and that stdout is retained nowhere:
`flow/hyperram.py` drops the per-stage log paths when publishing, the next
layout run clears the scratch dir, and the batch-fleet archive collects only
the declared outputs plus the step console (`fleet-regen.log` and
`harness.log`; `make layout` prints one summary line to the former; the spot instance's disk, where the
scratch logs lived, is destroyed at poweroff).

Checked against the archive (2026-11-23, `aws --profile batch-runner-submit
s3 ls --recursive s3://2am-batch-jobs-221082181346/jobs/<job>/outputs/` plus
the collected `fleet-regen.log` / `harness.log`) for all three sweeps: the
#101 baseline (job `rs-20261118T091157Z-9ab73754-s00`, whose archived
response does bind the `ss_n40C_1v60` route invocation
`e280ce93038343a19f5276b151e89a72` to its 609/21 counts), the #173 repair
group (`rs-20261122T033123Z-7b4f3dda-s00`) and the #170 regen
(`rs-20261121T010947Z-25ca98ae-s00`). In every case the archived response is
there and the engine stdout is not: **the historical per-pin rows are
unavailable and are not back-filled**; the committed counts stand as the
recorded evidence (append-only). The #170 regeneration recorded 619/22 at
`ss_n40C_1v60`. The #101 baseline recorded 609/21, and the repair run
recorded 0/0. A row-level reconciliation of any of these against the responses
cannot be re-derived from any committed artifact. The upstream gap is
2AMLogic/klayout-tools#7588 (closed as completed): it asks for a per-corner
verbatim text report file whose path is exposed in the response, not for
structured per-pin rows in the response (klt 0.9.2, the repo pin, verified
count-only). A future sweep that needs row-level evidence needs a klt release
past 0.9.2 that carries it, and should carry its own run ID.

## Place-and-route diagnostics

From the committed response (`tt_025C_1v80` unless a corner is named):

- `power.pdn: true`, `power.tapcell_master: sky130_fd_sc_hd__tapvpwrvgnd_1`
  (1060 tapcells at a 14 µm distance; the #52 records had 1070).
- Core area 80 677.4 µm² (0.08068 mm²). Row 17 proposes a ≤ 0.10 mm² budget.
- The router reports zero route DRC violations and zero antenna violations.
- The router estimates +9.54 ns setup slack and +0.33 ns hold slack at tt.
  Across the 16 corners, the worst estimated setup slack is **−19.77 ns at
  `ss_n40C_1v28`**. Setup slack is also negative at `ss_n40C_1v35` and
  `ss_n40C_1v40`. All three corners are below decision 0004's 1.62 V lower limit.
- The maximum counts against library limits are 571 transition violations
  and 19 capacitance violations, both at `ss_n40C_1v60`.
- The router's SPEF session reports +9.54 ns slack with partial annotation.
  The SPEF names 2423 of 2441 design nets.
- Pins are placed by the tool on arbitrary edges; no pad-facing pin plan exists
  (the pads belong to the I/O ring sibling).
- Not looked at: whether the CK-output and RWDS-capture delay-chain instances
  sit together. `klt place-and-route` offers no grouping or region control
  (2AMLogic/klayout-tools#4344), so placement of that path is
  whatever the tool chose.

## LVS (T1 item 4)

`layout/lvs/`: `extract.json` and `request.json` (the `klt extract` and
`klt lvs` requests), `run.sh` (re-run, or `check` to re-hash), and `records/`
(abstracted gate-level SPICE, extract response, LVS report). The extract
response is klt's own with `dead_metal` emptied by `run.sh` (the count stays in
the klt warning; the full list needs the ~8 min re-run). Details and
warnings in `manifests/README.md` § "Item-4 LVS".
