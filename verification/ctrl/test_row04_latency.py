"""Row 4: variable latency with RWDS-signalled extra latency; fixed latency
selectable by configuration; CT, functional."""
from dataclasses import replace
from typing import NamedTuple

import cocotb
from cocotb.triggers import ReadOnly, Timer
from cocotb.utils import get_sim_time
from hrbench import BENCH_PARAMS, CFG_CTRL, CFG_LAT, CFG_STATUS, CFG_TCSM, SAMPLE_NS, Bench
from model import CR0_FIXED_LATENCY_BIT, REG_ID0

DATA = [0x11223344, 0x55667788, 0x99AABBCC]


@cocotb.test()
async def variable_latency_normal(dut):
    b = await Bench(dut).start()
    await b.wait_ready()
    for lat in (4, 5, 6, 9, 15):
        b.model.violations.clear()
        await b.configure(lat=lat)
        await b.write(0x10, DATA)
        assert await b.read(0x10, 3) == DATA, f"lat {lat}"
        t = b.model.transactions[-1]
        assert t.latency_clk == lat and not t.extra_latency, (lat, t)
        b.model.assert_clean()


async def ck_edges_for_one_beat_write(b, adr):
    n0 = b.ck_edges
    await b.write(adr, [0x5A5A5A5A])
    return b.ck_edges - n0


@cocotb.test()
async def doubling_decision_at_the_pins(dut):
    """RWDS high in CA makes the controller wait 2 x lat clocks instead of
    lat: a write runs exactly 2 x lat more CK edges. This checks the
    controller's decision on the pins; the read data path follows below."""
    b = await Bench(dut).start()
    await b.wait_ready()
    await b.configure(lat=6)
    base = await ck_edges_for_one_beat_write(b, 0x20)
    b.model.request_extra_latency = True
    doubled = await ck_edges_for_one_beat_write(b, 0x20)
    assert doubled - base == 2 * 6, (base, doubled)
    assert b.model.transactions[-1].latency_clk == 12


# Data-path check of doubled latency (the junk word from the RWDS fall after CA
# is flushed through ST_LAT, #48).
@cocotb.test()
async def variable_latency_doubled_by_rwds(dut):
    b = await Bench(dut).start()
    await b.wait_ready()
    await b.configure(lat=6)
    await b.write(0x20, DATA)
    b.model.request_extra_latency = True
    assert await b.read(0x20, 3) == DATA
    t = b.model.transactions[-1]
    assert t.extra_latency and t.latency_clk == 12
    await b.write(0x30, DATA)            # writes honour it too
    assert b.model.transactions[-1].latency_clk == 12
    b.model.request_extra_latency = False
    assert await b.read(0x30, 3) == DATA
    assert b.model.transactions[-1].latency_clk == 6
    b.model.assert_clean()


@cocotb.test()
async def fixed_latency_configuration(dut):
    b = await Bench(dut).start()
    await b.wait_ready()
    await b.configure(lat=6)
    # Put the device in fixed-latency mode through the register space, then
    # tell the controller (CTRL[0]).
    await b.write(0x400, [1 << CR0_FIXED_LATENCY_BIT], reg=True)
    assert b.model.fixed_latency
    await b.cfg_write(CFG_CTRL, 1)
    await b.write(0x40, DATA)
    assert await b.read(0x40, 3) == DATA
    t = b.model.transactions[-1]
    assert t.extra_latency and t.latency_clk == 12, t
    b.model.assert_clean()
    # Back to variable on both sides.
    await b.write(0x400, [0], reg=True)
    await b.cfg_write(CFG_CTRL, 0)
    assert await b.read(0x40, 3) == DATA
    assert b.model.transactions[-1].latency_clk == 6
    b.model.assert_clean()


@cocotb.test()
async def controller_latency_shorter_than_device_is_caught(dut):
    """Sensitivity control: a write issued with less latency than the device
    applies lands in the wrong place, so the bench does see a latency
    disagreement. (A read that waits too little is absorbed by the capture
    ring, which pops only what has arrived.)"""
    b = await Bench(dut).start()
    await b.wait_ready()
    await b.configure(lat=4, device_lat=6)
    await b.write(0x50, DATA)
    assert [b.mem_beat(0x50 + k) for k in range(3)] != DATA


@cocotb.test()
async def clamp_outside_supported_range(dut):
    b = await Bench(dut).start()
    await b.wait_ready()
    for setting, effective in ((1, 3), (31, 16)):
        await b.configure(lat=setting, device_lat=effective)
        await b.write(0x60, DATA)
        assert await b.read(0x60, 3) == DATA
        assert b.model.transactions[-1].latency_clk == effective
        b.model.assert_clean()


class CkSample(NamedTuple):
    time_ps: int
    rising: bool
    dq: int | None
    mask: int | None
    device_rwds: int


class PinTrace:
    """Observe device pins independently of the model's transaction decoder."""

    def __init__(self, bench):
        self.b = bench
        self.cs = []
        self.ck = []
        self.dq = []
        self.rwds = []
        d = bench.dut
        cocotb.start_soon(self.changes(d.hb_cs_n, self.cs))
        cocotb.start_soon(self.sample_ck(d))
        cocotb.start_soon(self.changes(d.hb_dq_i, self.dq))
        cocotb.start_soon(self.changes(d.hb_rwds_i, self.rwds))

    async def sample_ck(self, d):
        while True:
            await d.hb_ck.value_change
            t = get_sim_time("ps")
            if SAMPLE_NS:
                await Timer(SAMPLE_NS, unit="ns")
            await ReadOnly()
            if d.hb_cs_n.value == 0:
                self.ck.append(
                    CkSample(
                        t,
                        bool(d.hb_ck.value),
                        int(d.hb_dq_o.value) if d.hb_dq_oe.value else None,
                        int(d.hb_rwds_o.value) if d.hb_rwds_oe.value else None,
                        int(d.hb_rwds_i.value),
                    )
                )

    async def changes(self, pin, events):
        while True:
            await pin.value_change
            events.append((get_sim_time("ps"), int(pin.value)))

    def clear(self):
        self.ck.clear()
        self.dq.clear()
        self.rwds.clear()
        self.cs.clear()

    async def pulses(self, burst=False):
        # A host write can ACK before its last falling CK, and a read ACK can
        # precede CS# release. Include that last full physical pulse.
        await self.b.idle(10)
        assert [level for _, level in self.cs] == [0, 1] * (len(self.cs) // 2)
        if burst:
            assert len(self.cs) >= 4, "expected the burst to reissue"
        else:
            assert len(self.cs) == 2, self.cs
        widths_ps = []
        for (start, _), (end, _) in zip(self.cs[::2], self.cs[1::2]):
            widths_ps.append(end - start)
            ck = [edge for edge in self.ck if start < edge.time_ps < end]
            assert all(e.rising == (i % 2 == 0) for i, e in enumerate(ck))
            yield start, end, ck
        status = await self.b.cfg_read(CFG_STATUS)
        assert max(widths_ps) <= 1_000_000 and not status & 2, (
            f"CS# widths (ps) {widths_ps}, STATUS={status:#x}"
        )

    def check_read(self, start, end, ck, first, word):
        # The first nonzero DQ and first data strobe must originate at the
        # reference rising CK. Observe both delayed device inputs themselves.
        p = self.b.model.p
        dq_delay = round(1000 * (p.t_ckd_ns + p.dq_skew_ns))
        ds_delay = round(1000 * (p.t_ckds_ns + p.rwds_skew_ns))
        a, b = ck[first - 1 : first + 1]
        dq = [(t, v) for t, v in self.dq if start < t < end]
        # Discard the CA indication and its return to low on CK edge 7.
        rwds = [(t, v) for t, v in self.rwds if ck[6].time_ps + ds_delay < t < end]
        assert dq[:2] == [(a.time_ps + dq_delay, word >> 8), (b.time_ps + dq_delay, word & 0xFF)], (
            first,
            dq[:2],
        )
        assert rwds[:2] == [(a.time_ps + ds_delay, 1), (b.time_ps + ds_delay, 0)], (first, rwds[:2])


async def check_memory(b, trace, base, doubled, n, operations=("write", "read")):
    addr = 0x120
    words = [0x5193701C + k * 0x01010101 for k in range(n)]
    sels = [0b1101 if k % 2 == 0 else 0b1110 for k in range(n)]
    expected = [
        (w & 0xFFFF00FF) | 0xE100 if sel == 0b1101 else (w & 0xFFFFFF00) | 0xE2
        for w, sel in zip(words, sels)
    ]
    if operations[0] == "write":
        b.model.mem[4 * addr : 4 * (addr + n)] = bytes.fromhex("e1e2e3e4") * n
    else:
        # The standalone read must reach the boundary even if writes fail.
        expected = words
        for k, word in enumerate(words):
            off = 4 * (addr + k)
            b.model.mem[off : off + 2] = (word & 0xFFFF).to_bytes(2, "big")
            b.model.mem[off + 2 : off + 4] = (word >> 16).to_bytes(2, "big")
    # CA[23:16] is captured on falling edge 4. Count whole clocks from there.
    first = 5 + 2 * base * (2 if doubled else 1)
    for op in operations:
        read = op == "read"
        trace.clear()
        if read:
            assert await b.read(addr, n) == expected
        else:
            assert len(await b.write(addr, words, sels)) == n
        last_beat = -1
        widths = []
        async for start, end, ck in trace.pulses(burst=n > 1):
            ca = int.from_bytes(bytes(e.dq for e in ck[:6]), "big")
            word_addr = (((ca >> 16) & 0x1FFFFFFF) << 3) | (ca & 7)
            k = (word_addr // 2) - addr
            assert ca >> 45 == (5 if read else 1) and word_addr % 2 == 0
            assert last_beat < k < n and (last_beat >= 0 or k == 0), k
            last_beat = k
            widths.append(end - start)
            assert ck[3].device_rwds == doubled
            assert all(e.dq is None for e in ck[6 : first - 1]), (first, ck[6:first])
            if read:
                trace.check_read(start, end, ck, first, expected[k] & 0xFFFF)
            else:
                a, byte_b = ck[first - 1 : first + 1]
                assert (a.dq, a.mask) == ((words[k] >> 8) & 0xFF, int((sels[k] & 2) == 0))
                assert (byte_b.dq, byte_b.mask) == (words[k] & 0xFF, int((sels[k] & 1) == 0))
        if not read:
            assert [b.mem_beat(addr + k) for k in range(n)] == expected
        if doubled and base in (8, 9, 16):
            b.dut._log.info(
                "%d MHz base %d %s %s, %d beats, first edge %d, %d CS# pulses, longest %.3f ns",
                1000 // b.period_ns,
                base,
                "fixed" if b.model.fixed_latency else "variable",
                "read" if read else "write",
                n,
                first,
                len(widths),
                max(widths) / 1000,
            )


async def latency_matrix(dut, period, maximum, budget):
    b = await Bench(dut, period_ns=period).start()
    await b.wait_ready()
    trace = PinTrace(b)
    for fixed, extra in ((False, False), (False, True), (True, False)):
        b.model.request_extra_latency = extra
        # Program device fixed mode via CR0. Register writes always put their
        # one data word immediately after CA, on edges 7 and 8.
        cr0 = int(fixed) << CR0_FIXED_LATENCY_BIT
        trace.clear()
        await b.write(0x400, [cr0], reg=True)
        async for _, _, ck in trace.pulses():
            assert [e.dq for e in ck[6:]] == [0, cr0]
        assert b.model.fixed_latency == fixed
        for base in range(3, maximum + 1):
            await b.configure(lat=base, fixed=fixed, device_lat=base, tcsm=budget)
            assert await b.cfg_read(CFG_LAT) == base
            await check_memory(b, trace, base, fixed or extra, 1)
            if base in (3, maximum):
                trace.clear()
                assert await b.read(REG_ID0 >> 1, reg=True) == [b.params.id0]
                first = 5 + 2 * base * (2 if fixed or extra else 1)
                async for start, end, ck in trace.pulses():
                    trace.check_read(start, end, ck, first, b.params.id0)
            if (fixed or extra) and (base == maximum or (period == 40 and base == 8)):
                await check_memory(b, trace, base, True, 32)
            b.model.assert_clean()


@cocotb.test()
async def first_data_and_cs_budget_50mhz(dut):
    await latency_matrix(dut, period=20, maximum=16, budget=47)


@cocotb.test()
async def first_data_and_cs_budget_25mhz(dut):
    await latency_matrix(dut, period=40, maximum=9, budget=22)


async def check_doubled_boundary(dut, period, base, budget, n, op, params=BENCH_PARAMS):
    b = await Bench(dut, params=params, period_ns=period).start()
    await b.wait_ready()
    b.model.request_extra_latency = True
    await b.configure(lat=base, tcsm=budget)
    assert await b.cfg_read(CFG_CTRL) == 0
    assert await b.cfg_read(CFG_LAT) == base
    assert await b.cfg_read(CFG_TCSM) == budget
    await check_memory(b, PinTrace(b), base, True, n, operations=(op,))


@cocotb.test()
async def doubled_base9_one_read_pin_budget_25mhz(dut):
    await check_doubled_boundary(dut, 40, 9, 22, 1, "read")


@cocotb.test()
async def doubled_base9_matched_dq_rwds_pin_budget_25mhz(dut):
    params = replace(BENCH_PARAMS, t_ckd_ns=5.5, t_ckds_ns=5.5, rwds_skew_ns=0)
    await check_doubled_boundary(dut, 40, 9, 22, 1, "read", params)


@cocotb.test()
async def doubled_base16_write_reissue_pin_budget_50mhz(dut):
    await check_doubled_boundary(dut, 20, 16, 47, 32, "write")
