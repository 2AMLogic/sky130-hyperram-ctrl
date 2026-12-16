# 0018 Device qualification for the optional RWDS read-error indication

This decision defines the device requirement for rows 9 and 15. It takes
effect with the [target spec](../target-spec.md) under the reviewer keys.

## Decision

A v1 integration may enable memory reads only in configurations where the
device guarantees delivery of every requested 16-bit word within the
[read-pause budget](0017-latency-within-cs-low-budget.md#read-pauses-in-the-cs-low-budget).
Exclude devices or modes that can use the optional RWDS read-error indication
on those reads.

HyperBus Rev. \*H §3.2 permits a device to hold RWDS low for 32 or more CK
periods between words to signal an error requiring the master to end the
read. At 25 MHz those 32 periods alone take 1.28 µs. Row 9 allows 1.00 µs
for the **entire** CS#-low pulse. Row 15 has only ACK, which promises valid
data for the whole accepted beat. After one 16-bit word of a 32-bit memory
read, the host has no error completion and the controller has no valid beat
to acknowledge. The sticky `tcsm_small` status cannot complete that request.
[Interface source, printed p. 13](../device-model-params.md#source-and-provenance) · [Host handshake](0016-power-up-and-host-handshake.md)

## Integration check before enabling reads

1. In the board's qualification record, identify the selected device and
   revision, read mode, address range and operating conditions. Cite the
   manufacturer's document revision and section that rules out the error
   indication there, or guarantees continued word delivery even under the
   conditions that could trigger it. Record the guaranteed maximum normal
   inter-word pause separately. A bound for successful reads alone leaves
   the error case open.
2. If the guarantee depends on a mode setting, verify that the board
   establishes it after each reset and before the first affected read.
   Requalify before a change of device or operating configuration. If the
   device can issue the indication, or its documentation leaves that
   behavior unspecified, reject the configuration and keep reads disabled.
3. For a configuration that passes the document check, exercise the longest
   permitted normal pauses in [0017's pin tests](0017-latency-within-cs-low-budget.md#verification-boundary).
   Check both 16-bit words against the expected 32-bit data at ACK, one
   ordered ACK per accepted beat, and every CS# pulse against 1.00 µs.
   A passing trace from a continuously strobing model cannot establish the
   device guarantee.

## Why the device check matters

A zero-delay pin probe at 25 MHz used variable base count 6, RWDS low during
CA and `cfg_tcsm = 22`. With words `0x1234` and `0x5678` on device CK edges
17–18 and 19–20, the host received one ACK with `0x56781234` and CS# rose
after 640 ns. With only the first word and RWDS held low thereafter, CS#
was still low 1.76 µs after assertion, ACK count was zero and `tcsm_small`
was set. This second stimulus represents an excluded device behavior. An
integration that needs to recover from it requires a host-visible failure
response and a way to abort within the device-pin deadline.
[Read FSM](../../rtl/hyperram_ctrl/hr_cmd_fsm.v) · [Pin bench](../../verification/ctrl/hrbench.py)
