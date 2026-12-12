# 0006 CLK90 / write-path clock requirement

Status: ratified on merge under the reviewer keys, with the target spec
([0013](0013-ratification-with-c1-rider.md)). Issue #39.

## Decision
Record the write-path tolerance as [clock-phase-requirement.md](../clock-phase-requirement.md):
the CK-to-data phase window, the write setup/hold it protects (tIS/tIH,
transcribed from the cited interface definition into `device-model-params.md`),
and the CK/CLK90 jitter allowance, at 25, 50 and 100 MHz. For each DDR edge,
`tIS + U ≤ d ≤ 0.45T − tIH − U`, where U is the combined uncertainty.
At 50 MHz this permits 18°–144° before uncertainty, with 3.0 ns left at
90° and 2.5 ns at 99°.

## Consequences
- tIS/tIH are carried from the 100 MHz column to 50 and 25 MHz because the
  source tabulates no lower column; that is a stated assumption.
- The pad, skew and relative-jitter terms are unmeasured. The requirement is
  not a claim that any corner passes; it is the tolerance a clock source and
  the pad characterization are judged against.
- No ratified row is changed or relaxed. The separate 20 % margin in target-spec row 12
  is recorded in [0003](0003-read-capture.md).
- Rejected: simulating a PLL or pad here (no `consumes:` edge). Rejected:
  filling values from memory where the source could not be read.
- Source revision (Rev. \*H) differs from the Rev. \*C cited earlier; a
  reviewer should confirm Rev. \*C agrees before ratifying. At ratification
  ([0013](0013-ratification-with-c1-rider.md)) the spec cites Rev. \*H alone:
  Rev. \*C is unread and the two were not diffed.
