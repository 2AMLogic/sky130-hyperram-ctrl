"""Row 9: the controller splits transactions so CS# never stays low longer than
the model's tCSM, with a down-counter that ends the burst and re-issues the
remainder; CT with a model that flags the violation.

The device-model tCSM is a placeholder: the spec/device-model-params.md tCSM
row is sourced (PR #94), but the placeholder set is a deliberate
functional-coverage stand-in left for #2; what is verified is the relation
    cfg_tcsm = floor(tCSM / T) - TCSM_MARGIN_CLK  =>  no violation
for the placeholder and for several other tCSM values, at the 50 MHz clock
used here, plus a negative control that shows the model flags it.
"""
import dataclasses

import cocotb
from cocotb.triggers import FallingEdge, RisingEdge, Timer

from hrbench import BENCH_PARAMS, CFG_CTRL, CFG_STATUS, CFG_TAPS, PERIOD_NS, TCSM_MARGIN_CLK, Bench

SOURCED_TCSM_NS = 1000.0
SOURCED_POWER_UP_NS = 150_000.0


def data(n, seed=1):
    return [(0x9E3779B1 * (k + seed)) & 0xFFFFFFFF for k in range(n)]


async def long_traffic(b, n=40):
    d = data(n)
    n0 = len(b.model.transactions)
    await b.write(0x1000, d)
    assert [b.mem_beat(0x1000 + k) for k in range(n)] == d
    n_wr = len(b.model.transactions) - n0
    n0 = len(b.model.transactions)
    assert await b.read(0x1000, n) == d
    return n_wr, len(b.model.transactions) - n0


async def _check_reset_default_tcsm(dut, period_ns: int):
    params = dataclasses.replace(
        BENCH_PARAMS,
        t_csm_ns=SOURCED_TCSM_NS,
        power_up_ns=SOURCED_POWER_UP_NS,
    )
    b = await Bench(dut, params=params, period_ns=period_ns).start()
    n_wr, n_rd = await long_traffic(b, n=40)
    await b.idle(10)
    assert n_wr > 1 and n_rd > 1, (period_ns, n_wr, n_rd)
    wr_pulses = [t.cs_low_ns for t in b.model.transactions[:n_wr]]
    rd_pulses = [t.cs_low_ns for t in b.model.transactions[n_wr:]]
    assert len(wr_pulses) == n_wr and len(rd_pulses) == n_rd
    assert all(p is not None and p <= SOURCED_TCSM_NS for p in wr_pulses), wr_pulses
    assert all(p is not None and p <= SOURCED_TCSM_NS for p in rd_pulses), rd_pulses
    b.model.assert_clean()
    print(f"row 9 reset-default ({1000 // period_ns} MHz, T={period_ns} ns): "
          f"max write CS# low = {max(wr_pulses):.1f} ns ({n_wr} txns), "
          f"max read CS# low = {max(rd_pulses):.1f} ns ({n_rd} txns)")


@cocotb.test()
async def reset_default_tcsm_50mhz(dut):
    await _check_reset_default_tcsm(dut, 20)


@cocotb.test()
async def reset_default_tcsm_25mhz(dut):
    await _check_reset_default_tcsm(dut, 40)


@cocotb.test()
async def long_bursts_are_split_and_never_exceed_tcsm(dut):
    b = await Bench(dut).start()
    await b.wait_ready()
    await b.configure(lat=6)
    n_wr, n_rd = await long_traffic(b)
    assert n_wr > 1 and n_rd > 1, (n_wr, n_rd)          # burst was split, re-issued
    assert b.max_cs_low_ns() <= b.params.t_csm_ns, b.max_cs_low_ns()
    b.model.assert_clean()
    print(f"tCSM {b.params.t_csm_ns} ns, longest CS# low {b.max_cs_low_ns()} ns, "
          f"writes in {n_wr} transactions, reads in {n_rd}")


@cocotb.test()
async def margin_holds_across_tcsm_and_latency(dut):
    """At and around the tCSM boundary: several model tCSM values and
    latencies, every one derived by the same rule."""
    b = await Bench(dut).start()
    for t_csm_clk in (30, 36, 48, 64):
        for lat in (4, 6, 10):
            p = dataclasses.replace(BENCH_PARAMS, t_csm_ns=float(t_csm_clk * PERIOD_NS))
            await b.restart(params=p)
            await b.wait_ready()
            await b.configure(lat=lat)
            await long_traffic(b, 30)
            assert b.max_cs_low_ns() <= p.t_csm_ns, (t_csm_clk, lat, b.max_cs_low_ns())
            b.model.assert_clean()


@cocotb.test()
async def margin_is_tight_not_loose(dut):
    """The rule is not wildly conservative: with the budget one clock per
    margin step looser, the model flags tCSM. Documents where the boundary is."""
    b = await Bench(dut).start()
    flagged_at = None
    for margin in range(TCSM_MARGIN_CLK, -4, -1):
        await b.restart()
        await b.wait_ready()
        await b.configure(lat=6, tcsm=int(b.params.t_csm_ns // PERIOD_NS) - margin)
        await long_traffic(b, 30)
        if b.model.violations_of("tCSM"):
            flagged_at = margin
            break
    print(f"first margin (clocks) at which tCSM is flagged: {flagged_at}")
    assert flagged_at is not None and flagged_at < TCSM_MARGIN_CLK


@cocotb.test()
async def negative_control_limit_disabled_is_flagged(dut):
    """The controller's limit set far above tCSM: the model must flag it."""
    b = await Bench(dut).start()
    await b.wait_ready()
    await b.configure(lat=6, tcsm=60000)
    await long_traffic(b, 40)
    assert b.model.violations_of("tCSM"), "model did not flag an over-long CS# low"
    assert b.max_cs_low_ns() > b.params.t_csm_ns
    assert all(v.param == "tCSM" for v in b.model.violations)


@cocotb.test()
async def budget_too_small_sets_status_bit(dut):
    """A budget too small for even one beat is reported (STATUS[1]), not hidden."""
    b = await Bench(dut).start()
    for write in (False, True):
        await b.wait_ready()
        await b.configure(lat=6, tcsm=8)
        assert (await b.cfg_read(6)) & 2 == 0
        if write:
            await b.write(0x10, [0xabcdef01])
            assert b.mem_beat(0x10) == 0xabcdef01
        else:
            assert await b.read(0x10, 2) == [0, 0]
        await b.idle(10)
        assert (await b.cfg_read(6)) & 2
        if not write:
            await b.restart()


@cocotb.test()
async def incomplete_read_reissues_without_acking_partial_word(dut):
    b = await Bench(dut, period_ns=40).start()
    await b.wait_ready()
    await b.configure(lat=9, tcsm=22)
    b.model.request_extra_latency = True
    addr = 0x120
    b.model.mem[4 * addr : 4 * addr + 4] = bytes.fromhex("701c5193")

    # Suppress only the second 16-bit word's strobe on the first attempt.
    # DQ still changes. The capture ring has only one word when CS# rises.
    device_clock = b.model.clock

    def drop_second_strobe(*pins):
        out = device_clock(*pins)
        txns = b.model.transactions
        if out.dq is not None and len(txns) == 1 and txns[0].bytes_transferred in (3, 4):
            return dataclasses.replace(out, rwds=0)
        return out

    b.model.clock = drop_second_strobe
    assert await b.read(addr) == [0x5193701C]
    await b.idle(10)
    assert len(b.acks) == 1
    assert [t.word_addr for t in b.model.transactions] == [2 * addr, 2 * addr]
    assert b.max_cs_low_ns() <= SOURCED_TCSM_NS
    assert (await b.cfg_read(6)) & 2
    b.model.assert_clean()


@cocotb.test()
async def split_read_ignores_deselected_strobe(dut):
    params = dataclasses.replace(BENCH_PARAMS, t_ckd_ns=5.5, t_ckds_ns=5.5, rwds_skew_ns=0)
    b = await Bench(dut, params=params).start()
    await b.wait_ready()
    await b.configure(lat=16, tcsm=47)
    b.model.request_extra_latency = True
    addr, beats = 0x120, 32
    payload = bytes(range(4 * beats))
    b.model.mem[4 * addr : 4 * (addr + beats)] = payload
    expected = [b.mem_beat(addr + k) for k in range(beats)]

    read = cocotb.start_soon(b.read(addr, beats))
    await FallingEdge(dut.hb_cs_n)
    await RisingEdge(dut.hb_cs_n)
    # The device has released DQ and RWDS with only half of beat seven sent.
    assert b.model.transactions[0].bytes_transferred == 26
    await Timer(8, unit="ns")
    dut.hb_dq_i.value = 0xA5
    await Timer(2, unit="ns")
    dut.hb_rwds_i.value = 1
    await Timer(10, unit="ns")
    dut.hb_rwds_i.value = 0
    assert dut.hb_cs_n.value == 1

    got = await read
    await b.idle(10)
    reissue = b.model.transactions[1].word_addr
    assert reissue == 2 * (addr + 6), f"first reissue at device word {reissue:#x}"
    assert got == expected
    assert len(b.acks) == beats
    assert b.max_cs_low_ns() <= SOURCED_TCSM_NS
    assert not (await b.cfg_read(CFG_STATUS)) & 2
    b.model.assert_clean()


@cocotb.test()
async def restart_waits_for_budget_boundary_read(dut):
    params = dataclasses.replace(BENCH_PARAMS, t_ckd_ns=5.5, t_ckds_ns=5.5, rwds_skew_ns=0)
    b = await Bench(dut, params=params, period_ns=40).start()
    for late in (False, True):
        if late:
            await b.restart()
        await b.wait_ready()
        await b.configure(lat=9, tcsm=22)
        await b.cfg_write(CFG_TAPS, 0x37)
        b.model.request_extra_latency = True
        addr = 0x120
        b.model.mem[4 * addr : 4 * addr + 4] = bytes.fromhex("701c5193")
        if late:
            # Move the last falling strobe past the next core rising edge,
            # still within CS# low. This exercises the late pointer crossing
            # even with zero-delay RTL flops and tap cells.
            device_clock = b.model.clock

            def delayed_last_strobe(*pins):
                out = device_clock(*pins)
                if out.dq is not None and b.model.transactions[-1].bytes_transferred == 4:
                    return dataclasses.replace(out, rwds_delay_ns=25)
                return out

            b.model.clock = delayed_last_strobe

        read = cocotb.start_soon(b.xfer([(0, addr, 0, 0xF)], timeout_clk=100))
        await FallingEdge(dut.hb_cs_n)
        await RisingEdge(dut.hb_ck)
        await b.cfg_write(CFG_CTRL, 2)
        assert await read == [0x5193701C]
        await b.idle(4)
        assert not (await b.cfg_read(CFG_STATUS)) & 1, "pending restart did not enter power-up"
        await b.wait_ready()
        assert len(b.model.transactions) == 1
        assert b.max_cs_low_ns() <= SOURCED_TCSM_NS
        b.model.assert_clean()
