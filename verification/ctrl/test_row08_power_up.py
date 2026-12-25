"""Row 8: the controller holds RESET# and CS# deasserted for a configured
power-up interval (a register, not hardcoded) before the first access; CT."""
import dataclasses

import cocotb
from cocotb.triggers import RisingEdge

from hrbench import BENCH_PARAMS, CFG_PU, CFG_STATUS, PERIOD_NS, Bench

SOURCED_POWER_UP_NS = 150_000.0
PU_MIN_CLK = 7500


async def _check_reset_default_power_up(dut, period_ns: int):
    params = dataclasses.replace(BENCH_PARAMS, power_up_ns=SOURCED_POWER_UP_NS)
    b = await Bench(dut, params=params, period_ns=period_ns).start()
    await b.write(0x0, [0x12345678])
    first_fall = b.cs_events[0][1]
    delay_ns = first_fall - b.model._reset_released_ns
    print(f"row 8 reset-default ({1000 // period_ns} MHz, T={period_ns} ns): "
          f"RESET# rise to first CS# fall = {delay_ns:.1f} ns ({delay_ns / 1000.0:.2f} us)")
    assert delay_ns >= SOURCED_POWER_UP_NS, (period_ns, delay_ns)
    assert await b.read(0x0) == [0x12345678]
    b.model.assert_clean()


@cocotb.test()
async def reset_default_power_up_50mhz(dut):
    await _check_reset_default_power_up(dut, 20)


@cocotb.test()
async def reset_default_power_up_25mhz(dut):
    await _check_reset_default_power_up(dut, 40)


@cocotb.test()
async def interval_is_honoured_and_pads_quiet(dut):
    """Default interval (7500 clocks = 150 us at 50 MHz) meets the sourced
    power-up time: the first access is clean. During the interval CS# stays
    high, DQ/RWDS are not driven, CK is idle and STATUS.ready = 0."""
    params = dataclasses.replace(BENCH_PARAMS, power_up_ns=SOURCED_POWER_UP_NS)
    b = await Bench(dut, params=params).start()
    n_ck = b.ck_edges
    quiet = 0
    while not int(await b.cfg_read(CFG_STATUS)) & 1:
        assert int(dut.hb_cs_n.value) == 1
        assert int(dut.hb_dq_oe.value) == 0 and int(dut.hb_rwds_oe.value) == 0
        quiet += 1
        await RisingEdge(dut.clk)
    assert b.ck_edges == n_ck, "CK toggled during power-up"
    assert quiet * PERIOD_NS >= SOURCED_POWER_UP_NS, f"power-up only {quiet * PERIOD_NS} ns"
    await b.write(0x0, [0x12345678])
    first_fall = b.cs_events[0][1]
    assert first_fall - b.model._reset_released_ns >= SOURCED_POWER_UP_NS
    assert await b.read(0x0) == [0x12345678]
    b.model.assert_clean()


@cocotb.test()
async def interval_is_a_register_with_floor(dut):
    """Programming below the minimum still waits >= 150 us; programming above
    it extends the wait by the programmed amount."""
    params = dataclasses.replace(BENCH_PARAMS, power_up_ns=SOURCED_POWER_UP_NS)
    delays = {}
    b0 = None
    for pu in (40, PU_MIN_CLK, PU_MIN_CLK + 100):
        b = await (b0.restart(params=params, cfg={CFG_PU: pu})
                   if b0 else Bench(dut, params=params).start(cfg={CFG_PU: pu}))
        await b.write(0x0, [1])
        delays[pu] = b.cs_events[0][1] - b.model._reset_released_ns
        b.model.assert_clean()
        b0 = b
    assert delays[40] >= SOURCED_POWER_UP_NS, delays
    assert delays[40] == delays[PU_MIN_CLK], delays
    assert delays[PU_MIN_CLK + 100] - delays[PU_MIN_CLK] == 100 * PERIOD_NS, delays


@cocotb.test()
async def too_short_interval_is_flagged_by_the_model(dut):
    """Negative control: when the model requires longer than the controller's
    power-up wait, the model flags power_up, so the check works."""
    params = dataclasses.replace(BENCH_PARAMS, power_up_ns=200_000.0)
    b = await Bench(dut, params=params).start()
    await b.write(0x0, [1])
    assert len(b.model.violations_of("power_up")) >= 1
    assert all(v.param == "power_up" for v in b.model.violations)
