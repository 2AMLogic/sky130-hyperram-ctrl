# Behavioural device-model timing parameters

Status: **ratified with the target spec** (decision
[0013](decisions/0013-ratification-with-c1-rider.md)).

The model is written in `verification/` from the public interface
definition. No vendor model is imported and no part is named or targeted.

## Source and provenance

**Source** (public interface definition): *HyperBus™ Specification — Low Signal
Count, High Performance DDR Bus*, Cypress Semiconductor (now Infineon),
document **001-99253 Rev. \*H**, revised **2019-02-06**, 44 numbered pages.

**Locator, recorded 2026-11-14** (this is the thing that was missing):

```
https://www.infineon.com/assets/row/public/documents/10/57/\
infineon-hyperbus-specification-low-signal-count-high-performance-ddr-bus-\
additionaltechnicalinformation-en.pdf
```

Retrieved and verified on 2026-11-14. The file carries one extra Infineon
rebranding cover sheet ahead of the document, so the PDF has **45** physical
pages while the document numbers itself "Page *n* of 44". Identification
checks run on the retrieved file: PDF title
`HYPERBUS SPECIFICATION LOW SIGNAL COUNT, HIGH PERFORMANCE DDR BUS`, author
`Cypress`, and the footer of every page reads
`Document Number: 001-99253 Rev. *H … Revised February 06, 2019`.

This matches, exactly, the copy issue #39 recorded reading on 2026-10-29
("Rev. \*H, 2019-02-06, 44 pages, Infineon-hosted") whose URL was never written
down. The provenance gap that left is now closed.

### Page-number convention (and a correction)

**Page numbers below are the document's own printed numbers** (`Page n of 44`),
not PDF page indices. Because of the extra cover sheet, `PDF index = printed
page + 1`.

The three rows filled for #39 cited **PDF indices**, so each was one too high:
Table 9.2 was cited as p. 34 and is on printed **p. 33**; Table 9.4 as p. 37 and
is on printed **p. 36**; Table 9.5 as p. 40 and is on printed **p. 39**. The
table numbers were correct. Corrected throughout this file, and in
[clock-phase-requirement.md](clock-phase-requirement.md), which inherited them.

### Revision of record

This spec now cites **Rev. \*H** — the revision that was actually read, twice,
by two sessions. It previously named Rev. \*C (May 2016) in the `Source` line
while quoting values from Rev. \*H, which is the mismatch the #2 record flagged.
**Rev. \*C has never been read by this repo and is not cited anywhere in it
now**, so there is no undiffed mix left: every value below comes from the single
Rev. \*H copy identified above. Rev. \*C remains unread; if a ratifier wants the
two revisions diffed, that is a separate piece of work and must not be assumed
done.

### URLs that do not work — do not retry

| URL | Result | Probed |
|---|---|---|
| `www.mouser.lt/pdfdocs/cypress_hyperbus_specification.pdf` (the old `Source`, Rev. \*C) | HTTP/2 `INTERNAL_ERROR`; 0 bytes with `--http1.1` | 2026-10-17, 2026-11-14 (×2) |
| `www.mouser.com/pdfdocs/cypress_hyperbus_specification.pdf` | `000`, 0 bytes | 2026-11-14 |
| `www.farnell.com/datasheets/3681666.pdf` | `000`, 0 bytes | 2026-11-14 |
| `www.cypress.com/file/213356/download` | HTTP/2 `INTERNAL_ERROR` | 2026-11-14 |
| Internet Archive availability API, all three distributor URLs | no snapshots. The fuller CDX search could not run: IA was returning "temporarily offline" | 2026-11-14 |

The Infineon locator above also **refuses a plain `curl`** — it answers `202`
with 0 bytes, which is a bot challenge, not a 404. It was retrieved with an
ordinary browser-class fetch. A future session that gets `202`/0 bytes should
change client, not conclude the document is gone.

### Sources deliberately rejected

Several HyperRAM / HyperFlash **part datasheets** are reachable and tabulate
these same parameters. They are **not** used here: CLAUDE.md requires the model
be written from the public *interface definition* and forbids naming or
targeting a particular memory part. Rejected deliberately, not overlooked.

## Reading the tables

Tables 9.4 (read) and 9.5 (write) tabulate columns at **200 / 166 / 133 /
100 MHz only**. 100 MHz is the slowest tabulated clock, so for the 50 MHz target
and 25 MHz fallback the 100 MHz column is carried forward; each row below says
so where it matters. Table 9.2 (clock) is the one exception — it *does* carry a
50 MHz column, with a restriction noted in that row.

Table 9.1 (p. 32) gives the AC **test conditions** these numbers are measured
under: output load `CL` = 20 pF at 100 MHz (15 pF at 200 MHz), input pulse
levels 0.0–VCCQ, timing referenced to VCCQ/2, and — note 1 — **"All AC timings
assume an input slew rate of 2 V/ns"**. The document does *not* state voltage or
temperature conditions for these parameters; §9.3.3 and §9.3.5 defer those to
device datasheets. (An earlier note in `clock-phase-requirement.md` said the
Table 9.1 voltage/temperature conditions "were not transcribed" — they do not
exist to transcribe. The 2 V/ns slew assumption does, and it has consequences:
see [pad-interface.md](pad-interface.md).)

## Parameters

| Parameter (symbol) | Meaning | Model use | Value | Source section |
|---|---|---|---|---|
| CK period (tCK) | clock period | min period check | min 20.00 ns (50 MHz), 10.00 ns (100 MHz), 7.50 (133), 6.00 (166), 5.00 (200). Half period tCKHP 0.45–0.55 tCK (4.50–5.50 ns at 100 MHz, 9.00–11.00 ns at 50 MHz). Jitter: note 1, "Clock jitter of ±5 percent is permitted". **The 50 MHz column exists but note 2 restricts it**: "50-MHz timings are only relevant when a burst write is used to load data during a HyperFlash Word Program command" — so at 50 MHz the tabulated tCK/tCKHP are citable, but the rest of the AC set is not tabulated there. 25 MHz (40 ns) is not tabulated at all; it is slower than every column, so the min-period checks hold | Table 9.2 "Clock Timings", **p. 33** |
| CS# setup to CK (tCSS) | CS# low to first CK rising edge | checks CA start | min **3.00 ns** at 100 MHz (3.00 at 133, 3.00 at 166, 2.00 at 200); no max. Carried to 50 and 25 MHz | Tables 9.4 **p. 36** and 9.5 **p. 39** (identical) |
| CS# hold after CK (tCSH) | last CK falling edge to CS# high | end of burst | min **0 ns** at every column; no max. Table 9.4 note 1 qualifies it: the device works with 0, but the master "must generally remain driven Low (active) … longer, so that data remains valid long enough to account for tCKD, tCKDS, and the master interface phase shifting of RWDS", needing "one or more additional clock periods". **So 0 is not a usable controller target** — the controller's own read-capture delay sets it | Tables 9.4 **p. 36**, 9.5 **p. 39**; note 1 on p. 36 |
| CS# high between transactions (tCSHI) | min CS# high time | rejects short gaps | min **10.00 ns** at 100 MHz (7.50 at 133, 6.00 at 166, 5.00 at 200); no max. Table 8.3 states the same 10 ns min as a generic power-on-reset-related figure. Carried to 50 and 25 MHz | Tables 9.4 **p. 36**, 9.5 **p. 39**; Table 8.3 **p. 30** |
| CS# low max (tCSM) | max time CS# may stay low | flags violation; drives controller row 9 | max **4.00 µs** for *Industrial* temperature and **1.00 µs** for *Industrial Plus*, identical in all four frequency columns. §8.3.1 defines Industrial as −40…+85 °C and Industrial Plus as −40…+105 °C. **This spec's corner set is −40…+125 °C, which §8.3.1 calls *Extended*, and tCSM is not tabulated for Extended.** Note the direction: the two published figures fall **4× for a +20 °C step**, and Table 3.2 note 1 ties the row count to a *"distributed refresh interval for HyperRAM memory"* — a retention limit, which shortens as temperature rises. So this bound **tightens** with temperature, and **1.00 µs is therefore not the conservative choice at +125 °C**; the same trend past +105 °C implies a bound below it, by an amount the source does not publish. The model takes **1.00 µs as a default on an explicitly *Industrial Plus* basis**, and the +125 °C point of this spec's corner set is **not covered for this row** — settled by decision [0011](decisions/0011-tcsm-thermal-basis.md): row 9 carries that thermal basis. At 50 MHz 1.00 µs is 50 clock periods; at 25 MHz, 25 | Tables 9.4 **p. 36**, 9.5 **p. 39**; temperature ranges §8.3.1 **p. 28**; refresh-interval note Table 3.2 note 1 **p. 10** |
| Read-write recovery (tRWR) | CS# high to next access | recovery check | min **40.00 ns** at 100 MHz (37.50 at 133, 36.00 at 166, 35.00 at 200); no max. Carried to 50 and 25 MHz. §3.2 adds the rule: the master "must start driving CS# Low only at a time when the CA1 transfer will complete after tRWR is satisfied" — i.e. tRWR is measured to the *end of CA1*, not to CS# falling | Tables 9.4 **p. 36**, 9.5 **p. 39**; §3.2 **p. 12** |
| CS# low to RWDS valid (tDSV) | RWDS valid after CS# falls at the device | extra-latency sample | max **12.00 ns** at 100 MHz (12.00 at 133, 12.00 at 166, 5.00 at 200); no min. The 100 MHz AC test uses 20 pF on RWDS. Carry to 50 and 25 MHz only with evidence covering the actual output load and CS# slew ([0014, H3](decisions/0014-ratification-review-clarifications.md#1-how-the-strobe-domain-timing-is-graded)) | Tables 9.4 **p. 36**, 9.5 **p. 39** |
| RWDS-to-data skew (tDSS, tDSH) | read data valid/invalid vs the RWDS edge | model drives RWDS edge-aligned with data within this skew | both tDSS and tDSH are **−0.80 … +0.80 ns** at 100 MHz (±0.60 at 133, ±0.45 at 166; at 200 MHz only a `+0.40` max is given, with no min). This skew applies to read data. RWDS is a mask during memory-space write data. Figure 9.6 note 4: this is "the potential skew between the clock to data delay tCKD, and clock to data strobe delay tCKDS"; aside from it the tCKD/tCKDI/tCKDS values "track together (vary by the same ratio) because RWDS and Data are outputs from the same device under the same voltage and temperature conditions" — **the justification for a tracking, not independent, model of the two paths** | Table 9.4 **p. 36**; tracking rule from Figure 9.6 note 4, **p. 35** |
| CK-to-data/RWDS output delay (tCKD, tCKDS) | read output delay from CK | places data at the pins | tCKD **1.00–5.50 ns** and tCKDS **1.00–5.50 ns** in the 100 MHz column (1.00–5.50 at 133, 1.00–5.50 at 166, 1.20–5.00 at 200). No 50 or 25 MHz column | Table 9.4 **p. 36** |
| DQ setup/hold to CK (tIS, tIH) | CA and write-data setup/hold | all six CA edges on reads and writes, and write-data capture | min **1.00 ns** each in the 100 MHz column (0.80 at 133, 0.60 at 166, 0.40 at 200); no max. No 50 or 25 MHz column, so 1.00 ns is carried to 50 and 25 MHz **as an assumption** (see [clock-phase-requirement.md](clock-phase-requirement.md)) | Tables 9.4 **p. 36** and 9.5 **p. 39** (identical) |
| Initial latency count | clocks from CA1 capture to the start of data transfer for reads and memory-space writes in v1; doubled in fixed mode or when RWDS is high during CA | latency model | **The count is device-dependent.** The interface describes counts of **3–16 clocks** and leaves their availability and the reset setting to the device. Table 5.3 gives an example encoding (`1110` = 3, `1111` = 4, `0000`–`1011` = 5–16; `1100`/`1101` reserved), with CR0[3] selecting variable (0) or fixed (1). The model parameter uses the interface range. [0005](decisions/0005-protocol-coverage.md) sets the controller's configuration target and [0017](decisions/0017-latency-within-cs-low-budget.md) defines the first-data edges and checks the full transaction against the budget at each rate. [CR0 writes in v1](target-spec.md#row-7-cr0-write) use zero initial latency | §3.2 **p. 12**; §3.4 **p. 16**; §5.2 and Table 5.3 **pp. 18–19** |
| Reset / power-up time | time before the first access | power-up checks | HyperRAM **tVCS** max **150 µs** (VCC and VCCQ ≥ minimum to first access); HyperRAM **tRPH** min **400 ns** (RESET# low to CS# low); **tRP** min **200 ns** (RESET# pulse width); HyperRAM **tRH** min **200 ns** (RESET# high to CS# low); **tCSHI** min **10 ns** before the first access. Note 4: bus transactions "are not allowed during the power-up reset time (tVCS)", and the device "requires CS# high for tCSHI before going low for the first access". tVCS is a *maximum* — the controller must wait at least that long, so 150 µs is the figure the configurable power-up interval of target-spec row 8 must cover. The v1 first-access rule measures from the later of valid rails and RESET# high, as specified in [0016](decisions/0016-power-up-and-host-handshake.md) | Table 8.3 "Power On Reset Parameters" **p. 30** |

### Additional rows transcribed in the same pass

Not among the ten the issue listed, but needed by the same model and cited from
the same copy, so recorded here rather than left to be re-fetched.

| Parameter (symbol) | Meaning | Value (100 MHz column unless stated) | Source section |
|---|---|---|---|
| tACC | HyperRAM read / write initial access time | max **40.00 ns** (37.50 at 133, 36.00 at 166, 35.00 at 200) | Tables 9.4 **p. 36**, 9.5 **p. 39** |
| tDQLZ | clock to DQ low-Z | min **0 ns**, no max | Table 9.4 **p. 36** |
| tCKDI | CK transition to DQ invalid | **0–4.30 ns** (0–4.50 at 133, 0–4.60 at 166, 0.40–4.20 at 200) | Table 9.4 **p. 36** |
| tDV | data valid window | min **3.30 ns** (2.37 at 133, 1.70 at 166, 1.45 at 200). Defined as the lesser of `tCKHP min − tCKD max + tCKDI max` and `tCKHP min − tCKD min + tCKDI min` — **a cross-check on the eye, not the denominator of target-spec row 12, whose 20 % is a fraction of the half-period (decisions 0003, 0014)** | Table 9.4 **p. 36** |
| tOZ | CS# inactive to DQ high-Z | max **6.00 ns** (6.00 at 133/166, 5.00 at 200) | Table 9.4 **p. 36** |
| tDSZ | CS# inactive (or clock) to RWDS high-Z | max **6.00 ns** (6.00 at 133/166, 5.00 at 200) | Tables 9.4 **p. 36**, 9.5 **p. 39** |
| tDMV | data mask valid, RWDS setup to end of initial latency for memory-space writes in v1 | min **0 ns**, no max | Table 9.5 **p. 39** |

### Device-side DC and supply figures that constrain the pads

These are not model timing parameters, but they bound what
[pad-interface.md](pad-interface.md) may ask for, so they are recorded with
their citation rather than restated from memory elsewhere.

| Figure | Value | Source section |
|---|---|---|
| 3.0 V supply range (VCC and VCCQ) | **2.70 V to 3.60 V** | §8.3.3 **p. 28** |
| 1.8 V supply range (VCC and VCCQ) | 1.70 V to 2.00 V | §8.3.2 **p. 28** |
| Input levels | VIL max `0.30 × VCC`; VIH min `0.70 × VCC`, max `VCC + 0.30` | Table 8.2 **p. 28** |
| Input / output leakage | ILI ±2.00 µA, ILO ±1.00 µA | Table 8.2 **p. 28** |
| Required input slew rate | The AC test assumes **2 V/ns** on inputs, including single-ended CK, and ≥ 4 V/ns for differential CK/CK#. The single-ended CK electrical minimum is 1 V/ns | Table 9.1 note 1 **p. 32**; Table 9.3 note 1 **p. 33** |
| Ambient temperature classes | Industrial −40…+85 °C; Industrial Plus −40…+105 °C; Extended −40…+125 °C; Hot −40…+145 °C | §8.3.1 **p. 28** |

**Two consequences for this spec, found 2026-11-14** (no row was relaxed to
absorb either; one is settled and one is the ratified spec's rider):

1. **I/O supply tolerance: settled.** This spec's I/O supply was 3.3 V ±10 %,
   i.e. 2.97–3.63 V (decision 0002, and io-ring's `SUP.1`). The device's own VCCQ
   range is **2.70–3.60 V**, so on a shared rail the high corner, 3.63 V, was
   **outside the device's permitted supply range** by 0.03 V. The device permits
   at most +9.1 % on a 3.30 V nominal. Decision
   [0010](decisions/0010-io-supply-window-bounded-by-device-vccq.md) tightens
   the shared rail to 2.97–3.60 V. Raised in
   [pad-interface.md](pad-interface.md).
2. **Input slew rate: open, the rider.** All the AC timings above assume
   **2 V/ns** into the device. The pad edge-rate targets leave its achieved floor
   unmeasured. C1 uses 2.06 V/ns for 3.0 V-class data and write mask and
   2 V/ns for CK when applying tIS/tIH and for CS# when applying tDSV. See
   [pad-interface.md](pad-interface.md), the edge-rate row and conflict C1: it
   is the ratified spec's single named rider (decision
   [0013](decisions/0013-ratification-with-c1-rider.md)).

## Model rules

Every check names the parameter above; a violation fails the testbench. The
model has fault-injection knobs for the skew values (tDSS/tDSH, tCKD/tCKDS) so
the read-capture margin can be swept. Per Figure 9.6 note 4 (p. 35) the model varies
tCKD, tCKDI and tCKDS *together* by a common ratio and applies tDSS/tDSH as the
residual independent skew, rather than treating the strobe and data paths as
independent — that is what the source states those paths do.

Nothing in `spec/` makes any claim about conformance to a specific device.
