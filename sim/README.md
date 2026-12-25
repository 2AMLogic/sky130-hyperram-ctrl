# sim

Per-study simulation artifacts. Each study keeps its raw tool response under
`<study>/records/`, committed verbatim, with any derived record beside it:

- `hyperram/` — the controller netlist, its synthesis stat report, the
  gate-level functional-verification report, the SDF-annotated post-route
  bench report (item 7), and the post-route CK/CA pin-waveform trace record
  (`records/CK-TRACE.md`, issue #187).
- `delay-chain/` — the RWDS delay-chain ngspice campaign across the
  decision-0004 corners (spec open question (b); `make delay-chain`).
- `pad-delay/` — ngspice bench for the foundry stand-in pad (issue #275;
  `flow/pad_delay.py`). The two-point cross-check against the timing files
  fails at all 16 points; seven single-corner probes of the discrepancy are
  recorded beside it, and the 60-corner campaign is withheld until a bench
  passes the cross-check.
