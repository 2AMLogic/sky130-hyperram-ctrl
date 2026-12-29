"""Row 7: read/write of the device register space via the CA address-space
bit; CT, functional.

Reachability limit found by this bench (see PR): a host register address is a
32-bit-word address, so the device register word address is always even. ID0
(0x000) and CR0 (0x800) are reachable; ID1 (0x001) and CR1 (0x801) are not.
"""
import cocotb
from cocotb.triggers import ReadOnly, Timer

from hrbench import SAMPLE_NS, Bench, now_ns
from model import REG_CR0, REG_ID0, ca_bytes


@cocotb.test()
async def read_id_and_config_registers(dut):
    b = await Bench(dut).start()
    await b.wait_ready()
    assert await b.read(REG_ID0 >> 1, reg=True) == [b.params.id0]
    assert await b.read(REG_CR0 >> 1, reg=True) == [b.params.cr0_reset]
    t = b.model.transactions[-1]
    assert t.is_register and t.is_read and t.latency_clk == 6
    b.model.assert_clean()


@cocotb.test()
async def write_then_read_back_register(dut):
    b = await Bench(dut).start()
    await b.wait_ready()
    await b.write(REG_CR0 >> 1, [0x8F17], reg=True)
    t = b.model.transactions[-1]
    assert t.is_register and not t.is_read and t.latency_clk == 0
    assert b.model.regs[REG_CR0] == 0x8F17
    assert await b.read(REG_CR0 >> 1, reg=True) == [0x8F17]
    await b.write(REG_CR0 >> 1, [0], reg=True)
    b.model.assert_clean()


@cocotb.test()
async def read_only_register_ignores_write(dut):
    b = await Bench(dut).start()
    await b.wait_ready()
    await b.write(REG_ID0 >> 1, [0xFFFF], reg=True)
    assert b.model.regs[REG_ID0] == b.params.id0
    assert await b.read(REG_ID0 >> 1, reg=True) == [b.params.id0]
    b.model.assert_clean()


@cocotb.test()
async def register_access_does_not_touch_memory(dut):
    b = await Bench(dut).start()
    await b.wait_ready()
    await b.write(0x0, [0xCAFEF00D])
    await b.write(REG_CR0 >> 1, [0x1111], reg=True)
    assert b.mem_beat(0x0) == 0xCAFEF00D
    await b.write(REG_CR0 >> 1, [0], reg=True)
    b.model.assert_clean()


async def _monitor_cr0_edges(dut, edges):
    while True:
        await dut.hb_ck.value_change
        if not dut.hb_cs_n.value.is_resolvable or int(dut.hb_cs_n.value) != 0:
            continue
        if not dut.hb_ck.value.is_resolvable:
            continue
        t_ck = now_ns()
        ck = int(dut.hb_ck.value)
        if SAMPLE_NS:
            await Timer(SAMPLE_NS, unit="ns")
        else:
            await ReadOnly()
        edges.append(
            (
                t_ck,
                ck,
                int(dut.hb_dq_oe.value),
                int(dut.hb_dq_o.value),
                int(dut.hb_rwds_oe.value),
                int(dut.hb_rwds_i.value),
            )
        )


async def _monitor_rwds_oe_nonzero(dut, events):
    while True:
        await dut.hb_rwds_oe.value_change
        if not dut.hb_rwds_oe.value.is_resolvable or int(dut.hb_rwds_oe.value) != 0:
            events.append((now_ns(), str(dut.hb_rwds_oe.value)))


async def _exercise_cr0_write_pins(dut, period_ns: int):
    expected_ca = ca_bytes(REG_CR0, read=False, register=True, linear=True)
    b = await Bench(dut, period_ns=period_ns).start()
    cases = [
        (False, 0x8F17, 0xF),
        (False, 0x5A34, 0x0),
        (True, 0x8F17, 0xF),
        (True, 0x5A34, 0x0),
    ]
    for idx, (ca_rwds_high, val, sel) in enumerate(cases):
        if idx > 0:
            await b.restart()
        await b.wait_ready()
        await b.configure(lat=6)
        b.model.request_extra_latency = ca_rwds_high
        await b.idle(1)

        edges = []
        rwds_oe_nonzero = []

        if not dut.hb_rwds_oe.value.is_resolvable or int(dut.hb_rwds_oe.value) != 0:
            rwds_oe_nonzero.append((now_ns(), str(dut.hb_rwds_oe.value)))

        edge_task = cocotb.start_soon(_monitor_cr0_edges(dut, edges))
        oe_task = cocotb.start_soon(_monitor_rwds_oe_nonzero(dut, rwds_oe_nonzero))
        try:
            await b.write(REG_CR0 >> 1, [val], sels=[sel], reg=True)
            await b.idle(2)
        finally:
            edge_task.cancel()
            oe_task.cancel()

        tag = f"period={period_ns}ns ca_rwds={int(ca_rwds_high)} val={val:#06x} sel={sel:#x}"
        assert int(dut.hb_cs_n.value) == 1, f"{tag}: CS# still low after write"
        assert rwds_oe_nonzero == [], f"{tag}: hb_rwds_oe asserted during CR0 write: {rwds_oe_nonzero}"
        assert len(edges) == 8, f"{tag}: expected 8 CK edges (6 CA + 2 data), got {len(edges)}: {edges}"
        assert [e[1] for e in edges] == [1, 0, 1, 0, 1, 0, 1, 0], f"{tag}: unexpected CK levels: {edges}"
        assert all(e[2] == 1 for e in edges), f"{tag}: hb_dq_oe dropped during CR0 write: {edges}"
        assert [e[3] for e in edges[:6]] == expected_ca, f"{tag}: unexpected CA bytes: {[hex(e[3]) for e in edges[:6]]}"
        assert [e[3] for e in edges[6:]] == [(val >> 8) & 0xFF, val & 0xFF], (
            f"{tag}: unexpected data bytes on first two CK edges after CA: {[hex(e[3]) for e in edges[6:]]}"
        )
        assert [e[4] for e in edges] == [0] * 8, f"{tag}: hb_rwds_oe per CK edge was {[e[4] for e in edges]}"
        assert 0 < edges[6][0] - edges[5][0] < period_ns, (
            f"{tag}: latency gap between last CA edge ({edges[5][0]} ns) and first data edge ({edges[6][0]} ns)"
        )
        assert 0 < edges[7][0] - edges[6][0] < period_ns, (
            f"{tag}: gap between data bytes ({edges[6][0]} ns -> {edges[7][0]} ns)"
        )
        assert [e[5] for e in edges[2:6]] == [int(ca_rwds_high)] * 4, (
            f"{tag}: CA hb_rwds_i did not match requested indication: {[e[5] for e in edges[2:6]]}"
        )

        t = b.model.transactions[-1]
        assert t.is_register and not t.is_read and t.word_addr == REG_CR0, (tag, t)
        assert t.latency_clk == 0, (tag, t)
        assert t.extra_latency is ca_rwds_high, (tag, t)
        assert t.bytes_transferred == 2 and t.bytes_masked == 0, (tag, t)
        assert b.model.regs[REG_CR0] == val, (tag, hex(b.model.regs[REG_CR0]))

        assert await b.read(REG_CR0 >> 1, reg=True) == [val], f"{tag}: CR0 readback mismatch"
        b.model.assert_clean()


@cocotb.test()
async def cr0_write_leaves_rwds_hi_z_50mhz(dut):
    await _exercise_cr0_write_pins(dut, 20)


@cocotb.test()
async def cr0_write_leaves_rwds_hi_z_25mhz(dut):
    await _exercise_cr0_write_pins(dut, 40)
