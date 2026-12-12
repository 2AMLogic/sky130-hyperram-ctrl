# 0017 Initial latency within the CS#-low budget

Status: ratified on merge under the reviewer keys with the
[target spec](../target-spec.md). Defines the supported configurations for
rows 4, 9 and 10 on [0011's Industrial Plus basis](0011-tcsm-thermal-basis.md).

## Decision

The device interface defines encodable latency counts and leaves the
available choices to each device. For v1 memory accesses, use the following
base counts with the 1.00 µs CS#-low limit.

| CK rate | CK period | Programmed `cfg_tcsm` at nominal period | Supported base count | Maximum doubled count |
|---|---:|---:|---:|---:|
| 50 MHz target | 20 ns | 47 | 4–15 | 30 |
| 25 MHz fallback | 40 ns | 22 | 4–9 | 18 |

The integrator must select a base count the device supports at the chosen
rate and configure the same effective count and mode on the controller and
device before memory traffic. Validate the configuration whenever the rate,
count, mode or budget changes. Budget for doubled latency in either mode
because fixed mode always doubles and variable mode can see RWDS high.
A smaller `cfg_tcsm` or a longer actual CK
period requires a budget and one-beat verification for that combination
before use. Size the counter for the longest allowed clock period using the
overhead reservation in 0011.

Every issued transaction must fit within 1.00 µs from CS# falling to rising
at the device, including command, latency, transfer and end overhead. A
burst can split only after making progress. At 25 MHz, a base count of 15
can require 30 periods (1.20 µs) before the first data beat, so reissuing the
rest of the burst cannot make that configuration fit.

## Verification boundary

At each rate, program the budget above and exercise a single 32-bit memory
write and a single 32-bit memory read at the maximum base count. Exercise
fixed mode and variable mode with RWDS high. For each case, check the
doubled count, data and completion. Require a full CS#-low pulse of at
most 1.00 µs with no `tcsm_small` indication. Also check all pulses in
long read and write bursts, including reissues. At 25 MHz, base count 10
is outside the supported range even if a write happens to fit.

An Icarus run using the [controller bench](../../verification/ctrl/hrbench.py)
at the nominal periods measured the same results in both doubled modes.

| Rate and base count | One-beat write CS# low | One-beat read CS# low |
|---|---:|---:|
| 50 MHz, 15 | 0.68 µs | 0.78 µs |
| 25 MHz, 9 | 0.88 µs | 0.96 µs |
| 25 MHz, 10 | 0.96 µs | 1.04 µs |
| 25 MHz, 15 | 1.36 µs | 1.44 µs |

The 25 MHz boundary at count 9 has 40 ns of nominal read margin in this
zero-delay bench. The current RTL raises `tcsm_small` there with the
22-clock budget even though the measured pulse fits. The measurements
establish the nominal boundary and expose an open implementation check.
Row 9 still needs passing boundary and reset-default evidence. The reset
default repair is tracked in #255.
