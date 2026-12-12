# 0017 Initial latency within the CS#-low budget

Status: ratified on merge under the reviewer keys with the
[target spec](../target-spec.md). Defines the transaction budget for
rows 4, 9 and 10 on [0011's Industrial Plus basis](0011-tcsm-thermal-basis.md).

## Decision

The controller configuration target is 3–16 base clocks in both latency
modes ([0005](0005-protocol-coverage.md)). At 50 MHz, verify memory
transactions across that range under the 1.00 µs CS#-low limit. At 25 MHz,
the limit caps issued memory transactions at 9 base clocks.

| CK rate | CK period | Programmed `cfg_tcsm` at nominal period | Target maximum base count for memory traffic | Maximum doubled count |
|---|---:|---:|---:|---:|
| 50 MHz target | 20 ns | 47 | 16 | 32 |
| 25 MHz fallback | 40 ns | 22 | 9 | 18 |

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

At 50 MHz, check that each base count from 3 through 16 round-trips through
the latency register and takes effect for reads and memory-space writes
with a model configured to match. Verify the observed first-data beat, data
and completion in variable mode with RWDS low and high, and in fixed mode.
At 25 MHz, check counts 3 through 9 with the same mode coverage.

At each rate, program the budget above and exercise a single 32-bit memory
write and a single 32-bit memory read at the maximum base count (16 at
50 MHz and 9 at 25 MHz). Exercise fixed mode and variable mode with RWDS
high. For each case, check the doubled count, data and completion. Require
a full CS#-low pulse of at most 1.00 µs with no `tcsm_small` indication.
Also check all pulses in long read and write bursts, including reissues.
At 25 MHz, the 9-clock ceiling applies to reads and memory-space writes.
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
