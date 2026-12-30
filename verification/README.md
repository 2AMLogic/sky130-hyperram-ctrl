# verification

Cold start, from a fresh checkout:

```
scripts/setup-env.sh        # pinned toolchain, see docs/environment.md
make -C verification        # model self-test + controller benches
                            # + pin-edge sampling suite
```

## Contents

- `hyperram_model/` - behavioural HyperBus-class device model (`model.py`)
  and its self-test (`test_model.py`, plain `unittest`, no simulator).
- `ctrl/` - cocotb + Icarus benches on `rtl/hyperram_ctrl` (zero-delay
  stand-ins for the sky130 cells): `hrbench.py` (pad-level model driver,
  Wishbone host, config port), one module per CT row, `test_random_traffic.py`
  (scoreboard) and `test_all.py` (aggregate for `klt functional-verification`).
  One module: `make -C verification/ctrl COCOTB_TEST_MODULES=test_row09_max_cs_low`.
  `make -C verification/ctrl pin-edge` runs the same aggregate with the pad
  driver sampling on the CK pin edge itself (`HRBENCH_SAMPLE_NS=0`, the SDF
  request's mode) on the zero-delay RTL, where DQ/RWDS change in the CK
  edge's own timestep (issue #205).
  **To add a bench, drop a `test_*.py` in `ctrl/` and add it to
  `../attest/item9.json`** - that inventory is the only list of bench names
  left. `ctrl/Makefile` and `ctrl/test_all.py` both glob `ctrl/test_*.py`
  (excluding `test_all.py`), so the two runners cannot select different
  modules, and `scripts/check_bench_coverage.py` (CI step 4c) fails if the
  inventory does not declare a file the glob can see - without it a bench could
  ship hashed-as-absent and never execute (#93).
- `pin_edge_sample/` - the bench's pin-edge pad sample (issue #205):
  `pin_edge_host.v` is a stand-in HyperBus host that moves DQ, RWDS and
  their output enables at a selectable offset from its own CK edge (in the
  edge's timestep with either update order, 1 ps before, 1 ps after), and
  `test_pin_edge_sample.py` runs the real `hrbench.Bench` pad monitor over
  it at `HRBENCH_SAMPLE_NS=0`. Claim: what the monitor hands the device
  model is the pins' settled value at the end of the CK edge's timestep
  (the read-phase sync in `_ck_mon`), and the model's outputs keep their
  edge-relative delays - no time offset was reintroduced. Not a controller
  or device claim; the host is a fixture.
- `../flow/functional-verification-ctrl.json` - the same benches as a
  `klt functional-verification` request (needs the `functional-verification`
  extra: `uvx --from "klayout-tools[functional-verification]==0.9.2" klt
  functional-verification flow/functional-verification-ctrl.json -o <dir>`),
  so item 5 can reuse them.
- `../attest/item9.json` / `../evidence/item9.json` - the T1 item-9
  inventory and its tool-produced envelope. The envelope hashes the raw bytes
  of every file in the inventory: after editing ANY listed file, regenerate it
  last with `klt signoff --attest 9 --inventory attest/item9.json -o
  evidence/item9.json` (and refresh the manifest hash and signoff record).

## Device model

Written here from the public interface definition cited in
`spec/device-model-params.md`; no vendor model is imported and no part is
named. It implements CA decode, variable latency with RWDS-signalled doubling,
fixed latency (CR0[3]), linear bursts, RWDS write masking, the register space
(ID0/ID1 read-only, CR0/CR1 writable), reset/power-up, and records a named
violation for tCSM, tCSHI, tCSS, tCSH, tCK, power-up, array bounds and CK
phase (`ck_phase`: CA must be launched on a rising CK edge and the level
alternate from there, once per transaction -- #86; both bench suites are
clean, so the controller's gated CK does hold that phase).
Skew knobs (`dq_skew_ns`, `rwds_skew_ns`) support the read-capture margin
sweep. Not modelled: wrapped bursts, the CR0 latency-field encoding, tIS/tIH.

**Parameters are placeholders, defined in one place.** The rows of
`spec/device-model-params.md` are sourced (value plus table and printed page,
since PR #94), but `ModelParams` has no defaults and callers pass values
chosen for functional coverage, printing them on every run: `PLACEHOLDER` is
a deliberate stand-in that does not match the sourced rows yet, left for #2.
There is one such set,
`hyperram_model.model.PLACEHOLDER`, used by the self-test and (as
`hrbench.BENCH_PARAMS`) by every controller bench; a value ratified by #2 is
entered there once and reaches both. Anything that needs a variant derives it
with `dataclasses.replace`. They are not datasheet numbers, and tCKD/tCKDS are
currently 6.0 ns, above the sourced 1.00-5.50 ns row — picking the real value
is #2's call. Results are model-relative until #2 lands.

## Controller benches: what each module claims

| Row | Module | Claim |
|---|---|---|
| 3 | `test_row03_command_address` | CA is 6 bytes over 3 CK cycles; every host address bit and the register-space bit reach the device |
| 4 | `test_row04_latency` | CA1-referenced first read/write bytes and masks at base counts 3–16 (50 MHz) and 3–9 (25 MHz), both variable RWDS indications and fixed mode. Checks host completion and the full CS# pulse on each burst reissue |
| 5 | `test_row05_bursts` | linear bursts of 1..16 beats, one transaction when it fits |
| 6 | `test_row06_write_mask` | all 16 byte-lane patterns, inside a burst, register writes unmasked; memory-write RWDS handoff at 50 and 25 MHz (device release, low preamble, first mask on edge `5 + 2L`) |
| 7 | `test_row07_register_space` | ID0/CR0 read, CR0 write/readback, read-only ID0. ID1/CR1 are unreachable from the host (#48) |
| 8 | `test_row08_power_up` | CS# high and pads quiet for the programmed interval, interval is a register, short interval flagged by the model |
| 9 | `test_row09_max_cs_low` | bursts are split and re-issued, CS# low never exceeds tCSM across tCSM x latency, negative control (limit disabled) is flagged |
| 10 | `test_row10_rwds_extra_latency` | extra latency decided on the controller clock (insensitive to CA-phase RWDS skew); doubled-latency write correct. Doubled-latency read data is checked (was `expect_fail`, fixed in #48) |
| 13 | `test_row13_no_calibration` | absence check: no calibration port or status bit (spec: not applicable in v1); and no spare config bit holds state -- all-ones written to every `cfg_adr`, every bit outside the documented field reads back 0 |
| 15 | `test_row15_host_interface` | one ack per accepted beat, stall, pipelining, cyc drop does not cancel |
| 16 | `test_row16_host_bursts` | long bursts with random host gaps lose nothing, split bursts |
| - | `test_random_traffic` | 120 random ops against a reference memory (seed printed, `RANDOM_SEED` / `RANDOM_OPS`). Device RWDS extra latency is randomized on reads as well as writes; the run asserts it really carried extra-latency read data (19 such reads at the default seed) |

The TCSM register excludes the three CA clocks. Programming
`cfg_tcsm = floor(tCSM / T) - 3` keeps CS# low within tCSM in the row 9
tests at 50 MHz for limits of 30..64 clocks and latency 4..10. The
row 4 pin tests also enforce the 1.00 µs limit at 25 and 50 MHz with the
programmed budgets of 22 and 47 clocks, including doubled latency.
Three standalone row 4 tests exercise the routed boundaries even when a
matrix test fails earlier. They check the doubled base-9 single read with
both the usual bench strobe and matched 5.5 ns DQ/RWDS delays, and every
reissue of a 32-beat doubled base-16 write. Each run checks the programmed
budget, first data edge, payload, ACKs, sticky status, and CS# widths in ps.

## Gate-level run (`GL=1`)

`make -C verification/ctrl GL=1` runs the same controller tests (same 5 ns
sampling emulation), on the committed synthesized netlist
`sim/hyperram/records/hyperram_ctrl.netlist.v` with the PDK's own
`sky130_fd_sc_hd` functional models (`primitives.v`, `sky130_fd_sc_hd.v`, from
`$PDK_ROOT`, default `~/.ciel`, `-DFUNCTIONAL -DUNIT_DELAY=#0`). It does not
use `sky130_cells_behav.v`, so it also checks the hand stand-ins against the
real cell functions. Zero delay: no timing claim (SDF re-run is item 7).

- **Freshness guard**: before building, `flow/hyperram.py check` re-synthesizes
  (about 4 s) and aborts with `STALE` if the netlist differs. It runs klt
  through `scripts/klt.sh` (the pin), but takes yosys from `$PATH`, so put
  `.venv/bin` first — `make -C verification/ctrl` needs it there anyway to find
  `cocotb-config`. If an off-pin yosys answers, `check` stops with a `WRONG
  TOOL` identity error (exit 4) naming the expected and actual version instead
  of comparing: a netlist minted by one yosys and compared against another is
  not a freshness result (#81).
- **Negative control**: `make GL=1 GL_NETLIST=/tmp/bad.v` runs a substituted
  netlist and skips the guard. With `nand2_1` rewritten to `nor2_1` in a temp
  copy, tests fail from the first CA test on (run on this PR: failures, rc 2).
- **Internal names**: no test needs RTL-internal signals; they touch only
  top-level ports, which the netlist keeps.
- **Record**: `flow/functional-verification-ctrl-gl.json` is the klt request
  (absolute PDK model paths, since klt expands no variables; edit them if the
  PDK lives elsewhere). Its report is
  `sim/hyperram/records/functional-verification-ctrl-gl.report.json`, with the exact
  netlist and PDK model hashes recorded in the `inputs` block.
  Neither file is in `attest/item9.json`.

## What these benches do and do not claim

- **Model values are placeholders.** `hrbench.BENCH_PARAMS` (printed at the
  start of every bench) is `hyperram_model.model.PLACEHOLDER` — the one
  placeholder set, shared with the model self-test — plus the RWDS bench
  stimulus below. It is chosen for functional coverage, not taken from a
  datasheet: the `spec/device-model-params.md` rows are sourced (PR #94), so
  this set is a deliberate stand-in that does not match them yet, left for
  #2. Results are model-relative until #2 lands. tCSM is
  1000 ns here.
- **No pad or CK timing.** The RTL runs with zero-delay cells, so the CK
  quarter-period shift (row 14) and the RWDS capture delay (rows 11, 12) are
  emulated by the bench: DQ/RWDS are sampled 5 ns after each CK edge and the
  model's RWDS is placed 5 ns after its DQ. Those rows are proved by SPICE and
  STA, not here.
- **Pin-edge sampling (offset 0) is a settled-timestep read, not a timing
  claim.** The SDF request selects `HRBENCH_SAMPLE_NS=0`; `_ck_mon` then
  samples in the read-only phase of the CK edge's timestep, so a
  DQ/RWDS/OE change inside that timestep is taken at its settled value and
  one arriving 1 ps later at its old value — order-independent, and with no
  simulation time added (issue #205; `pin_edge_sample/` proves it for both
  same-timestep orders and the 1 ps-before/after cases, and
  `make -C verification/ctrl pin-edge` runs the whole aggregate at the pin
  edge on the zero-delay RTL, where the coincidence is real). A pin the
  device does not drive is parked at 0 one timestep after the edge, the
  earliest a read-only sample allows.
- **Initial latency.** Count from CA[23:16] on the second falling CK edge.
  With the first rise numbered 1 and an effective latency of L clocks, the
  first data byte uses rising edge `5 + 2L`. LAT stores a five-bit base
  count, clamped to 3..16 for timing. Variable latency uses one base
  count when CA RWDS is low and two when it is high. Fixed mode always uses
  two counts. Register writes transfer their first byte on edge 7.
- **RWDS handoff on a memory write.** The bench device holds its CA
  indication through the final CA falling edge (edge 6) and releases RWDS 6 ns
  later (`tDSZ` max). The controller enables RWDS low from the second latency
  clock. The first latency clock's launch edge is only a half period less the
  CK shift after edge 6 at the pins (about 5 ns at 50 MHz with a quarter-period
  shift), inside that release window. RTL and gates are zero delay, so the
  pin-level turnaround margin (pad OE timing, CK tap delay) is not verified.
- **RWDS after CA.** The model drops RWDS low after CA when it signalled extra
  latency (public interface definition). The capture ring starts accepting
  words at the first read-data clock. It stays enabled through the quiet
  tail and freezes at deselect while the core retires complete beats.
  The core-clocked `capture_en` must meet setup and hold at the falling
  delayed RWDS edge so the ring write, binary pointer and Gray pointer
  advance together. This core-to-strobe timing assumption still needs
  verification on the rebuilt route.
- Wrapped bursts, the CR0 latency-field encoding and tIS/tIH are not modelled.
