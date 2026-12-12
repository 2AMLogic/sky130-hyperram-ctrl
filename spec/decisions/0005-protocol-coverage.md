# 0005 Protocol coverage

Status: ratified on merge under the reviewer keys, with the target spec
([0013](0013-ratification-with-c1-rider.md)). Judged functionally; STA at 25
and 50 MHz.

## Decision
v1 covers: 48-bit CA over three CK cycles; variable latency with RWDS-
signalled extra latency for reads and memory-space writes (and a configured
fixed-latency mode as the fallback); linear bursts; byte masking via RWDS on
memory-space writes; register-space access, including
[zero-latency CR0 writes](../target-spec.md#row-7-cr0-write); reset and
power-up sequencing with a configurable interval; enforcement of the maximum
CS-low time by a down-counter that ends the burst before the limit and
re-issues the remainder (the limit value comes from device-model-params.md).
Wrapped bursts are a stretch.

## Consequences
Values for each limit are taken from the cited interface definition. As of
2026-11-14 they are transcribed: see [../device-model-params.md](../device-model-params.md),
which now carries the full Rev. \*H table with a recorded locator. This record defers to the
model's **`tCSM`** rather than to a literal: its published default is
**1.00 µs** on an *Industrial Plus* basis (50 CK periods at 50 MHz, 25 at
25 MHz), and the down-counter is sized from `tCSM`, so a revised value
re-sizes the counter without reopening this record. `tCSM` is **not
published** for the −40…+125 °C *Extended* range these corners use, and the
bound tightens as temperature rises, so 1.00 µs is **not** the conservative
choice at +125 °C. Settled by decision
[0011](0011-tcsm-thermal-basis.md): row 9 carries an explicitly *Industrial
Plus* thermal basis and is **not covered at +125 °C**; see
[../device-model-params.md](../device-model-params.md) and
[0004-pvt-corner-set.md](0004-pvt-corner-set.md).

Rejected: leaving CS-low enforcement to the host, since a host stall would then
violate the limit.

One consequence of the transcription worth recording here, because it changes
what "initial latency" means for this decision: the interface definition
**publishes no single initial-latency count**. It defines an encodable range of
3–16 clocks in a configuration register and leaves the available options and
the reset default device-dependent. The v1 controller must be configurable
across 3–16 base clocks in both variable and fixed mode. Configure the
controller and the device to the same count and mode before memory access.
[0017](0017-latency-within-cs-low-budget.md) applies the CS#-low budget to
transactions at each rate. The 25 MHz fallback targets up to 9 base clocks.
A CA1-referenced read at count 9 currently exceeds the limit. The record
also documents the RTL gaps at counts 3 and 16.
