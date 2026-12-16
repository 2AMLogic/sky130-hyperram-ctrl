# spec

**Status: Ratified on merge, gated on the reviewer keys.** By the operator's
ruling of 2026-12-06 (issue #2, option `b`) the target spec is ratified, with
**C1 as its single named rider**: decision
[0013](decisions/0013-ratification-with-c1-rider.md). The ratification applies
at the head that merges once that head carries current EE-key and market-key
approval (a trusted `RATIFY-KEY` marker for each); a head without both is not
ratified, and the procedure holds it until both are posted. Ratification
changed no target row: it settled three open choices
([0010](decisions/0010-io-supply-window-bounded-by-device-vccq.md),
[0011](decisions/0011-tcsm-thermal-basis.md),
[0012](decisions/0012-corner-set-tie-breaks.md)) from the draft's own evidence
and carried the fourth as the rider. Ratification makes no row met; each row is
met by its proof at its corners. Agents do not relax a row to make later
results pass; a change to a row is a new decision record.

| File | Content |
|---|---|
| [target-spec.md](target-spec.md) | Every parameter: target / fallback / stretch, verification, corners |
| [pad-interface.md](pad-interface.md) | What the pads must provide; comparison with `2AMLogic/sky130-io-ring` |
| [clock-interface.md](clock-interface.md) | What the clock must be; comparison with `2AMLogic/sky130-pll` |
| [clock-phase-requirement.md](clock-phase-requirement.md) | Write-path CK/CLK90 phase window and jitter allowance |
| [device-model-params.md](device-model-params.md) | Behavioural device-model timing parameters and their sources |
| [decisions/](decisions/) | One record per choice |

## Rider

**C1, input slew rate (open).** Every AC timing in the device interface assumes
a 2 V/ns input slew, including single-ended CK. The pad's achievable
slew into the real load is unmeasured. C1 uses the 3.0 V-class comparison
floor of 2.06 V/ns for DQ and write RWDS and the interface's 2 V/ns floor
for CK and CS#. The pad targets only establish one-sided bounds at individual
corners. Until the pad is characterized (`2AMLogic/sky130-io-ring#7`),
every claim that consumes a device AC timing
rests on an assumption this spec has not met. Target-spec rows 1, 11, 12, 14 and
19 require C1 evidence at the claimed rate. A 25 MHz fallback pass leaves
C1 open for the 50 MHz target. The pin-level proofs of rows 6 and 10 are
also conditional on C1. The functional checks of write masking and latency
selection can run independently. See [pad-interface.md](pad-interface.md)
and decision [0013](decisions/0013-ratification-with-c1-rider.md).

The power-up sequencing consequence in [pad-interface.md](pad-interface.md) is
not a rider; it is settled as a board requirement by decision
[0014](decisions/0014-ratification-review-clarifications.md), with the first-access
timing origin defined in [0016](decisions/0016-power-up-and-host-handshake.md).

## Decision records

This list must match `ls spec/decisions/` exactly:

- 0001 bus clock and clock output
- 0002 I/O voltage class
- 0003 read capture
- 0004 PVT corner set
- 0005 protocol coverage
- 0006 CLK90 requirement
- 0007 register-space even words
- 0008 tier checklist from the pinned klt
- 0009 pad-STA tool support at klt 0.9.2
- 0010 I/O supply window bounded by the device's VCCQ maximum (C2)
- 0011 row 9 carries an Industrial Plus thermal basis (C3)
- 0012 corner-set tie-breaks (C4)
- 0013 ratification, with C1 as the single named rider
- 0014 ratification review: timing grading, read-capture budget, C1 acceptance, board requirements
- 0015 host integration with the v1 even-word register map
- 0016 power-up timing and pipelined host transfers
- 0017 initial latency within the CS#-low budget
- 0018 device qualification for the optional RWDS read-error indication

HyperBus and HyperRAM only name the interface. Nothing here claims
conformance to any device.
