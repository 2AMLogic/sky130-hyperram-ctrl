# 0017 Initial latency within the CS#-low budget

Status: ratified on merge under the reviewer keys with the
[target spec](../target-spec.md). Defines the transaction budget for
rows 4, 5, 9 and 10 on [0011's Industrial Plus basis](0011-tcsm-thermal-basis.md).

## Decision

The controller configuration target is 3–16 base clocks in both latency
modes ([0005](0005-protocol-coverage.md)). At 50 MHz, verify memory
transactions across that range under the 1.00 µs CS#-low limit. At 25 MHz,
the fallback design target is to fit through base count 9. Count 9 fails
the read budget in the current implementation (see measurements below).

| CK rate | CK period | Programmed `cfg_tcsm` at nominal period | Target maximum base count for memory traffic | Maximum doubled count |
|---|---:|---:|---:|---:|
| 50 MHz target | 20 ns | 47 | 16 | 32 |
| 25 MHz fallback | 40 ns | 22 | 9 | 18 |

The integrator must select a base count the device supports at the chosen
rate and configure the same effective count and mode on the controller and
device before memory traffic. Validate the configuration whenever the rate,
count, mode, budget or device read-pause bound changes. Budget for doubled
latency in either mode because fixed mode always doubles and variable mode
can see RWDS high.
A smaller `cfg_tcsm` or a longer actual CK
period requires a budget and one-beat verification for that combination
before use. Size the counter for the longest allowed clock period using the
overhead reservation in 0011.

Every issued transaction must fit within 1.00 µs from CS# falling to rising
at the device, including command, latency, transfer and end overhead. A
burst can split only after making progress. At 25 MHz, a base count of 15
can require 30 periods (1.20 µs) before the first data beat, so reissuing the
rest of the burst cannot make that configuration fit.

### Read pauses in the CS#-low budget

The device may keep RWDS low between 16-bit words while CK continues.
This can happen between the two words of **one** 32-bit host beat.
Rev. \*H §3.2 leaves the pause length and the boundaries where it occurs
to the device. Before using the normal pause budget below, verify that
the selected device cannot use the optional RWDS read-error indication
in the enabled configuration. If it can, that configuration is excluded
from v1. [Device qualification](0018-read-error-indication.md) · [Interface source, printed p. 13](../device-model-params.md#source-and-provenance)

For each configuration, record the selected device's guaranteed maximum
number of **extra CK periods per word boundary**, the boundaries where the
pause is permitted, and the operating conditions of that guarantee. Zero
requires a device guarantee of continuous read data for the addresses and
mode in use. Without a finite bound, the configuration remains unqualified.
Budget each permitted pause in the same CS#-low interval, including pauses
before the first host beat completes. Splitting a burst starts a fresh CA
and latency interval and still requires a whole beat to fit.

### Write length in the CS#-low budget

The device provides no backpressure during memory-write data. As part of
board qualification, cite the selected device's guaranteed write-length
limit in 16-bit device words for the configured mode, address range, rate
and operating conditions. Use the applicable bound at each starting address
when the limit varies by boundary. Count both device words of each 32-bit
host beat, including byte-masked data.
[HyperBus Rev. \*H, §3.3, printed p. 14](../device-model-params.md#source-and-provenance)

Each physical memory-write burst, including each reissue, must satisfy
both the device word limit and the full CS#-low budget. The word limit can
bind before the timer. An integration may enforce the cap through a
controller limit, a timing configuration proven to enforce the cap across
all allowed latency cases, or a host that guarantees bounded requests
without controller coalescing across their boundaries. Exclude a
configuration from v1 memory writes if the device's bound is undocumented,
if a complete host beat cannot fit, or if the integration cannot guarantee
both limits for every allowed request.

## Pin reference for the first byte

Number both edges of CK at the device, starting with the first rising edge
after CS# falls as edge 1. CA1 is the second 16-bit command/address word.
Its low byte, CA[23:16], is captured on falling edge 4. Start counting
there, while the final two CA bytes are still to come. For a base count
`B`, let `L = B` for variable mode with RWDS low during CA and `L = 2B`
for variable mode with RWDS high or fixed mode. Latency expires on falling
edge `4 + 2L`. Check the pins against these edges independently of the
model's latency counter.
[HyperBus Rev. \*H, §5.2 and figs. 9.4–9.5, 9.7–9.8](../device-model-params.md#source-and-provenance)

| Operation | First byte A, rising CK edge `5 + 2L` | Next byte B, following falling CK edge |
|---|---|---|
| Read (memory or register) | Device launches A and the first rising data strobe from this edge. Observe DQ after tCKD and RWDS after tCKDS, with the specified DQ/RWDS skew | Device launches B and falling RWDS. Check captured payload and host completion |
| Memory write | Device samples A and its mask on this edge. Both must meet tIS/tIH at the device | Device samples B and its mask with the same setup and hold |

At base 4, the first byte uses rising edge 13 for single latency and 21
for doubled latency. A first byte on edge 9 or 17 respectively is two
clocks early. [CR0 writes](../target-spec.md#row-7-cr0-write) follow the
separate zero-latency rule.

## Verification boundary

At 50 MHz, check that each base count from 3 through 16 round-trips through
the latency register and takes effect for reads and memory-space writes
with the same base count configured on the device. Grade the first byte
against the pin reference above, then check data and completion in variable
mode with RWDS low and high, and in fixed mode.
At 25 MHz, check counts 3 through 9 with the same mode coverage.

At each rate, program the budget above and exercise a single 32-bit memory
write and a single 32-bit memory read at the maximum base count (16 at
50 MHz and 9 at 25 MHz). Exercise fixed mode and variable mode with RWDS
high. For each case, check the doubled count, data and completion. Require
a full CS#-low pulse of at most 1.00 µs with no `tcsm_small` indication.
For reads, run continuous data and inject the maximum permitted pause
with RWDS low and CK running. Choose addresses that put the pause inside
a single beat, between adjacent beats of a long burst, and inside a reissue
where the device permits it. Include repeated pauses at the closest
permitted spacing. Check the first-data edge, payload order, one host
completion per beat, status and every device-pin CS# pulse, including the
last pulse. Apply the same pulse and completion checks to write bursts
and their reissues.

For writes, verify the shortest allowed effective latency and the longest
CS#-low pulse allowed by the configuration. Exercise a host transfer longer
than the device word cap in a case where the cap binds before the timer.
For each split, decode CA and count data words at the device for every
CS# pulse. Check the resumed address, ordered payload and masks, and
exactly one ordered ACK for each accepted host beat across all splits.
Apply the same checks if the qualified host is responsible for splitting
the transfer. A configuration that cannot demonstrate this split when
required is excluded as above.

Qualify a configuration for use only after both directions pass. At 25 MHz,
include the adjacent count 8 when testing the count-9 target.
Grade the zero-latency CR0 transfer separately under
[row 7](../target-spec.md#row-7-cr0-write).

## Current implementation and evidence

The effective base counts in the current RTL span 4–15. The
[command FSM](../../rtl/hyperram_ctrl/hr_cmd_fsm.v) clamps a configured
count of 3 to 4, and the
[configuration register](../../rtl/hyperram_ctrl/hyperram_ctrl.v) retains
four bits, which cannot represent 16. The FSM's five-bit `n_total` also
cannot represent the required 32 clocks for doubled count 16. Both endpoints
need implementation and passing regressions where the rate permits them.

The [RTL counter](../../rtl/hyperram_ctrl/hr_cmd_fsm.v) and
[device model](../../verification/hyperram_model/model.py) both start from
the first CA clock. In a zero-delay Icarus run at 50 MHz and base count 4,
the controller presented the first write byte on edge 9 with RWDS low
during CA and edge 17 with doubled latency. A matching readback can pass
with this shared two-clock error. Earlier nominal one-beat measurements
with this model are retained below. All four write pulses include early
data, so their durations alone cannot qualify the configurations.

In a zero-delay Icarus probe at 50 MHz, base count 6 and `cfg_tcsm = 47`,
40 consecutive host writes split into 38, 38 and 4 device words. The CS#-low
pulses were 920, 920 and 240 ns. With an illustrative cap of 32 device words,
the first two bursts exceed the cap. Splitting the host transfer into
16, 16 and 8 beats with a CS# release between requests produced 32, 32 and
16 device words in 800, 800 and 480 ns. Both runs returned 40 ACKs and
preserved addresses and masked payload. The probe uses the model's
early-data timing. Qualification requires the pin reference above and the
selected device's documented limit.

| Rate and base count, doubled latency | Write CS# low | Read CS# low |
|---|---:|---:|
| 50 MHz, 15 | 0.68 µs | 0.78 µs |
| 25 MHz, 9 | 0.88 µs | 0.96 µs |
| 25 MHz, 10 | 0.96 µs | 1.04 µs |
| 25 MHz, 15 | 1.36 µs | 1.44 µs |

For the budget recheck, the [controller bench](../../verification/ctrl/hrbench.py)
ran one 32-bit memory read at 25 MHz with `cfg_tcsm = 22`. In the second
run the device launched read byte A and its strobe from rising edge
`5 + 2L`, retaining the bench output delays and the original RTL.
The payload returned correctly in both doubled modes (fixed and variable
with RWDS high). Times cover the entire CS#-low pulse.

| Base count | First-byte CK edge, model → CA1 reference | Read CS# low, original model | Read CS# low, CA1 reference |
|---:|---:|---:|---:|
| 8 | 33 → 37 | 0.88 µs | 0.96 µs |
| 9 | 37 → 41 | 0.96 µs | **1.04 µs** |
| 10 | 41 → 45 | 1.04 µs | 1.12 µs |

At count 9 the extra two periods add 80 ns and the read exceeds the
1.00 µs limit by 40 ns. The RTL raised `tcsm_small` even in the original
0.96 µs run. That run used early data and cannot establish a false alarm.
Count 8 fits this nominal single-read pulse with continuous data. Its
pause, write timing, status and reissue checks still need to pass before
it can be used. The count-9 target requires a passing read and write with
the correct first-data edges. [Latency repair #257](https://github.com/2AMLogic/sky130-hyperram-ctrl/issues/257)
tracks the counter, model and budget regression. The reset-default repair
is tracked in #255.

A separate zero-delay Icarus probe at 25 MHz used base count 6,
variable latency with RWDS high during CA, `cfg_tcsm = 22`, and first
byte A on edge 29. The stimulus held RWDS low for the indicated extra
clocks after the first word. Every read returned `0x56781234`.

| Extra CK periods | Full CS#-low pulse | `tcsm_small` |
|---:|---:|---:|
| 0 | 840 ns | 0 |
| 2 | 880 ns | 1 |
| 6 | 1,040 ns | 1 |

Six extra clocks violate the 1.00 µs limit. Two already fail the status
check. The [stock model](../../verification/hyperram_model/model.py)
strobes every data byte and exercises only the zero-pause case.
