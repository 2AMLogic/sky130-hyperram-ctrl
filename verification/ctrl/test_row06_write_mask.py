"""Row 6: RWDS as a per-byte write mask; CT, functional. Includes the
memory-write RWDS handoff: device release, then the controller's low preamble,
then the first mask."""
import cocotb
from cocotb.triggers import ReadOnly, Timer
from cocotb.utils import get_sim_time

from hrbench import RWDS_RELEASE_NS, SAMPLE_NS, Bench
from model import CR0_FIXED_LATENCY_BIT, REG_CR0

OLD = 0x11223344
NEW = 0xA1B2C3D4


@cocotb.test()
async def every_byte_lane_pattern(dut):
    b = await Bench(dut).start()
    await b.wait_ready()
    for sel in range(16):
        adr = 0x80 + sel
        await b.write(adr, [OLD])
        n_masked0 = sum(t.bytes_masked for t in b.model.transactions)
        await b.write(adr, [NEW], sels=[sel])
        want = 0
        for lane in range(4):
            src = NEW if (sel >> lane) & 1 else OLD
            want |= src & (0xFF << (8 * lane))
        assert b.mem_beat(adr) == want, f"sel {sel:#x}: {b.mem_beat(adr):#010x} != {want:#010x}"
        assert sum(t.bytes_masked for t in b.model.transactions) - n_masked0 == 4 - bin(sel).count("1")
        assert await b.read(adr) == [want]
    b.model.assert_clean()


@cocotb.test()
async def mask_inside_a_burst(dut):
    b = await Bench(dut).start()
    await b.wait_ready()
    await b.write(0x300, [OLD] * 4)
    await b.write(0x300, [NEW] * 4, sels=[0xF, 0x0, 0x5, 0xA])
    got = [b.mem_beat(0x300 + k) for k in range(4)]
    assert got[0] == NEW and got[1] == OLD
    assert got[2] == (NEW & 0x00FF00FF) | (OLD & 0xFF00FF00)
    assert got[3] == (NEW & 0xFF00FF00) | (OLD & 0x00FF00FF)
    b.model.assert_clean()


@cocotb.test()
async def register_writes_are_not_masked(dut):
    b = await Bench(dut).start()
    await b.wait_ready()
    await b.write(0x400, [0x1234], sels=[0x0], reg=True)  # sel ignored in register space
    assert b.model.regs[0x800] == 0x1234
    b.model.assert_clean()


def _ps() -> int:
    return round(get_sim_time("ps"))


async def _ck_samples(dut, edges):
    """(edge time, level, dq, rwds_o or None) for every CK edge under CS#."""
    while True:
        await dut.hb_ck.value_change
        t = _ps()
        if SAMPLE_NS:
            await Timer(SAMPLE_NS, unit="ns")
        await ReadOnly()
        if dut.hb_cs_n.value == 0:
            edges.append((
                t, int(dut.hb_ck.value),
                int(dut.hb_dq_o.value) if dut.hb_dq_oe.value else None,
                int(dut.hb_rwds_o.value) if dut.hb_rwds_oe.value else None,
            ))


async def _settled(dut, sig, events):
    """Every change of a controller RWDS pin, between CK edges too, as the
    value settled at the end of its timestep."""
    while True:
        await sig.value_change
        await ReadOnly()
        state = (int(dut.hb_rwds_oe.value), int(dut.hb_rwds_o.value))
        events.append((_ps(), state))


def _at(events, t, initial):
    """Value of a (time, value) change list at time t."""
    for when, value in events:
        if when > t:
            break
        initial = value
    return initial


async def _rwds_handoff(dut, period_ns):
    b = await Bench(dut, period_ns=period_ns).start()
    edges, pins = [], []
    cocotb.start_soon(_ck_samples(dut, edges))
    cocotb.start_soon(_settled(dut, dut.hb_rwds_oe, pins))
    cocotb.start_soon(_settled(dut, dut.hb_rwds_o, pins))
    old = bytes.fromhex("e1e2e3e4")
    adr = 0x120
    modes = (("variable single", False, False), ("variable doubled", False, True),
             ("fixed", True, False))
    first_case = True
    for base in (3, 6):
        for mode, fixed, extra in modes:
            for sel in (0b1101, 0b1111):     # byte A masked, then enabled
                tag = f"{period_ns} ns, base {base}, {mode}, sel {sel:#06b}"
                if not first_case:
                    await b.restart()
                first_case = False
                await b.wait_ready()
                await b.configure(lat=base, fixed=fixed)
                if fixed:
                    b.model.regs[REG_CR0] |= 1 << CR0_FIXED_LATENCY_BIT
                b.model.request_extra_latency = extra
                b.model.mem[4 * adr:4 * adr + 4] = old
                await b.idle(10)
                edges.clear()
                pins.clear()
                b.rwds_oe_log.clear()
                await b.write(adr, [NEW], sels=[sel])
                await b.idle(10)

                latency = base * (2 if fixed or extra else 1)
                expiry = 4 + 2 * latency     # falling edge, first rise is 1
                assert len(edges) >= expiry + 4, (tag, len(edges))
                assert [e[1] for e in edges] == [(i + 1) % 2 for i in range(len(edges))], tag
                e = [None] + edges           # 1-based, as in the numbering above

                # Device: driving through CA edge 6, released 6 ns later.
                release = e[6][0] + round(RWDS_RELEASE_NS * 1000)
                dev = list(b.rwds_oe_log)
                assert [v for _, v in dev] == [True, False], (tag, dev)
                assert dev[0][0] < e[6][0] and dev[1][0] == release, (tag, e[6][0], dev)

                # Controller: first drive strictly after the release, so the
                # two enables never overlap at any time, CK edge or not.
                oe_on = next(t for t, (oe, _) in pins if oe)
                assert oe_on > release, (tag, oe_on, release)
                for t in sorted({t for t, _ in dev} | {t for t, _ in pins}):
                    assert not (_at(dev, t, False) and _at(pins, t, (0, 0))[0]), (tag, t)

                # Low preamble, held from first drive until latency expires.
                assert oe_on < e[expiry][0], (tag, oe_on, e[expiry][0])
                window = [oe_on] + [t for t, _ in pins if oe_on < t <= e[expiry][0]]
                window.append(e[expiry][0])
                assert all(_at(pins, t, (0, 0)) == (1, 0) for t in window), (tag, pins)
                assert e[expiry][3] == 0, (tag, e[expiry])

                # Byte A and its mask on rising edge 5 + 2L.
                first = expiry + 1
                assert all(x[2] is None for x in e[7:first]), (tag, e[7:first])
                assert e[first][1:] == (1, NEW >> 8 & 0xFF, int(not sel & 2)), (tag, e[first])
                assert e[first + 1][2:] == (NEW & 0xFF, int(not sel & 1)), (tag, e[first + 1])
                new = (NEW & 0xFFFF).to_bytes(2, "big") + (NEW >> 16).to_bytes(2, "big")
                want = bytearray(new)
                if not sel & 2:
                    want[0] = old[0]
                assert bytes(b.model.mem[4 * adr:4 * adr + 4]) == bytes(want), tag
                b.model.assert_clean()


@cocotb.test()
async def rwds_preamble_after_device_release_50mhz(dut):
    await _rwds_handoff(dut, 20)


@cocotb.test()
async def rwds_preamble_after_device_release_25mhz(dut):
    await _rwds_handoff(dut, 40)
