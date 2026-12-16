# 0016 Power-up timing and pipelined host transfers

This decision amends the row 8 timing origin in [0014](0014-ratification-review-clarifications.md)
and defines acceptance and completion for rows 15–16. It takes effect with the
target spec under the two reviewer keys required by [0013](0013-ratification-with-c1-rider.md).

## Row 8. Earliest permitted CS# assertion

Measure at the device pins. Start the wait at the **later** of the time both
VCC and VCCQ reach their valid minimum (2.70 V) and the time RESET# rises.
Keep CS# high for at least `max(configured interval, 150 µs)` after that
event. Core-reset release hands control of the pins to the controller. The
first following clock releases RESET#, so counting elapsed time from
core-reset release can include time the device was still in reset.
[Device timing parameters](../device-model-params.md)

The board must hold core reset until both device rails are valid, since the
controller has no power-good input. It also supplies the pulls and minimum
reset pulse in [0014 §4](0014-ratification-review-clarifications.md).
The reset default must cover at least 7,500 full clocks at 50 MHz or 3,750
at 25 MHz after the timing origin. The pin-level minimum applies to every
configuration, including a shorter programmed interval.

To verify the default, keep a host request pending from reset release, make
no configuration writes, and measure from the later pin event to the first
falling edge of CS# at both rates. Also check that a longer programmed
interval extends the wait and a shorter one preserves the minimum.

At RTL revision `3fe0cb1` the defaults are `PU_DEFAULT = 256` and
`TCSM_DEFAULT = 64`. A zero-delay Icarus run used the existing controller
bench at 20 and 40 ns periods. The probe held reset low for at least 200 ns,
issued 128 sequential writes from reset release, and read back all 128
words with the default six-clock latency and no configuration writes.
The model used 150 µs for power-up and 1.00 µs for tCSM, with valid rails
assumed. Readback matched at both rates.
[Controller bench](../../verification/ctrl/hrbench.py)

| Core clock | RESET# rise to first CS# fall | Longest write CS# low | Longest read CS# low |
|---|---:|---:|---:|
| 50 MHz | 5.16 µs | 1.24 µs | 1.26 µs |
| 25 MHz | 10.32 µs | 2.48 µs | 2.52 µs |

Both defaults miss their respective pin limits. For row 9 the entire CS#-low
pulse, including transaction overhead, must fit within 1.00 µs through
+105 °C. Decision 0011 gives the rate-specific counter budgets and the
reset-default regression still due with the RTL repair.
[Row 9 thermal basis](0011-tcsm-thermal-basis.md) · [Reset-default repair #255](https://github.com/2AMLogic/sky130-hyperram-ctrl/issues/255)

## Rows 15–16. Acceptance, back-pressure and completion

On each rising core clock, the controller accepts one beat when
`CYC & STB & !STALL`. A master presenting a beat holds its request fields
stable while STALL is high and advances to the next beat on acceptance.
More than one beat can be outstanding. Each accepted beat completes in order
with one ACK cycle. Read data are valid with ACK. Dropping CYC after
acceptance does not cancel that beat.

A memory-read ACK requires both 16-bit words. The integration must exclude
device modes that can terminate word delivery with an RWDS error indication
before enabling reads. [Device qualification](0018-read-error-indication.md)

The row 15 bench checks outstanding reads, ACK counts and STALL on a long
transfer. Row 16 checks incrementing addresses, host gaps and ordered data
across CS# splits.
[Host RTL](../../rtl/hyperram_ctrl/hyperram_ctrl.v) · [Row 15 tests](../../verification/ctrl/test_row15_host_interface.py) · [Row 16 tests](../../verification/ctrl/test_row16_host_bursts.py)
