# CLK90 / write-path clock requirement

Status: **ratified with the target spec** (issue #39, decision
[0006](decisions/0006-clk90-requirement.md); ratification
[0013](decisions/0013-ratification-with-c1-rider.md)).
It states how far the clock that launches the write-path CK may sit from a
quarter period behind the data-launch clock, and how much jitter is allowed. It
does not design a clock source, and it does not touch any ratified row. The
read-capture margin of [target-spec.md](target-spec.md) row 12 (20 %) is a
separate figure (decision [0003](decisions/0003-read-capture.md)) and is not
used here.

## Source values (from [device-model-params.md](device-model-params.md))

Document 001-99253, **Rev. \*H** — now the revision this spec cites throughout,
with a recorded locator (see that file; Rev. \*C is no longer cited anywhere).
tIS = tIH = **1.00 ns** minimum, taken from the 100 MHz column of
Table 9.5, **p. 39**. The source tabulates no 50 or 25 MHz column for tIS/tIH, so
**1.00 ns is an assumption at 50 and 25 MHz**: it is the slowest tabulated
column, the tabulated minima grow as the clock slows (0.40, 0.60, 0.80, 1.00 ns
at 200, 166, 133, 100 MHz), and nothing read says a slower clock needs more. If
a device datasheet lists a larger 50 MHz value, the numbers below shrink by
that difference. tCK min is 10.00 ns (100 MHz) and 20.00 ns (50 MHz), Table 9.2,
**p. 33** (note 2 there restricts the 50 MHz column's relevance to a HyperFlash
burst-write program case, so the 20.00 ns is citable but its surrounding row set
is not); 40 ns at 25 MHz is the nominal period. Jitter: Table 9.2 note 1 says
"Clock jitter of ±5 percent is permitted"; the text read does not define
whether this is period, cycle-to-cycle or absolute jitter, so the reading below
is an assumption.

## Definitions

Let `d` be the nominal time from a data-launch edge to its sampling CK edge
at the device. Each DDR beat ends at the next data launch. For either
polarity, the shortest permitted beat is `P_min = 0.45T` from tCKHP.
Let `U = e_pad + e_skew + e_jit` bound the one-sided uncertainty in `d`.
The first term covers CK/DQ output-pad mismatch, the second core clock-tree
and clk-to-Q skew, and the third peak relative CK-to-data jitter. All three
are unmeasured. Add them in the worst direction on each side:

```
tIS + U ≤ d ≤ P_min − tIH − U
B(d) = min(d − tIS, P_min − d − tIH)
U ≤ B(d)
```

Row 14 targets `d = T/4` (90°). At this phase hold is the tighter bound.
A source with a static phase offset is graded at its actual `d`.

## (a) Allowed phase window and (b) the setup/hold it protects

With zero uncertainty, both edges must meet the following limits at the
pins. The 25 MHz calculation carries the same 45–55 % duty assumption.

| Bus clock | T | Shortest beat | Allowed d | Allowed phase | B at 90° |
|---|---:|---:|---:|---:|---:|
| 25 MHz | 40 ns | 18 ns | 1–17 ns | 9°–153° | 7.0 ns |
| 50 MHz | 20 ns | 9 ns | 1–8 ns | 18°–144° | 3.0 ns |
| 100 MHz | 10 ns | 4.5 ns | 1–3.5 ns | 36°–126° | 1.0 ns |

Each ns of uncertainty moves both ends inward by 9°, 18° or 36° at 25,
50 or 100 MHz respectively. For example, at 50 MHz with 1.5 ns of total
uncertainty, `d` must lie in 2.5–6.5 ns (45°–117°). The same inequalities
apply at every grading corner in decision 0014. Their use of the device
setup and hold minima remains conditional on the loaded pad slew under C1.
[Pad requirements](pad-interface.md)

## (c) CLK and CLK90 jitter allowance

| Bus clock | Assumed CK jitter allowance (±5 % of T) | Fraction of B at 90° if all jitter is relative |
|---|---:|---:|
| 25 MHz | ±2.0 ns | 29 % |
| 50 MHz | ±1.0 ns | 33 % |
| 100 MHz | ±0.5 ns | 50 % |

CK must meet the device jitter allowance. Only the differential displacement
of a sampling edge relative to the data launch enters `e_jit`. A period-jitter
RMS specification on CLK alone does not bound that peak. Pad mismatch and
core skew consume the rest of B(d). For scale, 1 % RMS at 50 MHz is 0.2 ns.
Three times that value is 0.6 ns against a 3.0 ns budget at 90°. Converting
this example to a peak bound requires relative-jitter evidence.
[Clock requirements](clock-interface.md)

## Worked check for a source with 180·D° phase

For the proposed 2× source, D is the high fraction of the **source** clock.
The delay is `d = D·T/2` before path mismatch. Independently allow the
shortest **output** DDR beat (0.45T) at both endpoints of D.

| Bus clock | d at D=45 % / 55 % | Setup slack at 45 % / 55 % | Hold slack at 45 % / 55 % | Remaining U at 45 % / 55 % |
|---|---:|---:|---:|---:|
| 25 MHz | 9 / 11 ns | 8 / 10 ns | 8 / 6 ns | 8 / 6 ns |
| 50 MHz | 4.5 / 5.5 ns | 3.5 / 4.5 ns | 3.5 / 2.5 ns | 3.5 / 2.5 ns |
| 100 MHz | 2.25 / 2.75 ns | 1.25 / 1.75 ns | 1.25 / 0.75 ns | 1.25 / 0.75 ns |

The later edge (99°) limits the full duty range. At 50 MHz a source with
this duty dependence leaves at most 2.5 ns for pad mismatch, core skew
and relative jitter together. The 100 MHz stretch leaves 0.75 ns.

## Assumptions (all of them)

1. tIS = tIH = 1.00 ns at 25, 50 and 100 MHz (100 MHz column; 50/25 not tabulated).
2. The shortest DDR beat is 0.45T. Row 14 targets quarter-period CK delay with single-ended CK (decision 0001).
3. Uncertainty terms add linearly and in the worst direction.
4. The ±5 % jitter allowance is read as a bound on CK jitter relative to the nominal clock (definition not in the text read).
5. Source is Rev. \*H of the interface definition. As of 2026-11-14 that is the
   revision cited everywhere in `spec/`, with a recorded locator, so this is no
   longer a mismatch with the rest of the spec; Rev. \*C remains unread.
6. `e_pad`, `e_skew`, `e_jit` are unmeasured; no claim is made that any corner passes.
7. The device interface assumes 2 V/ns input slew. C1 requires a measured
   loaded edge-rate floor at the selected voltage class ([pad-interface.md](pad-interface.md) → C1).
   The budget above does not model any slew-dependent degradation of tIS/tIH,
   because the source gives no bound for it. A below-floor edge requires
   receiver characterization before this budget can grade pin timing.
   [C1 acceptance](decisions/0014-ratification-review-clarifications.md)
