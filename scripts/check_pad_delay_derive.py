#!/usr/bin/env python3
"""Check flow/pad_delay.py's derivation and its committed outputs, without
ngspice, klt, a PDK or the fleet.

- the committed requests equal a fresh generation from corners.json;
- on synthetic reports: min/max/spread and their corners come out right, and
  e_pad is the per-corner CK-minus-DQ difference;
- negative controls: a missing corner, a non-crossing output and a failed
  corner are each rejected;
- the probes of the cross-check discrepancy: a probe's shift is against the
  committed cross-check figure at the same point, a load the cross-check does
  not list gets no tolerance, a probe that loads the PAD node carries the
  timing file's figure as information only, a probe with no threshold crossing
  is recorded as such, the standalone deck's ngspice output with a missing
  crossing is rejected, every recorded probe report was run from its
  committed deck, the campaign table is not published while the cross-check
  fails, and sim never runs over a recorded report;
- the committed record equals a fresh derivation of the committed reports
  (cross-check only while the campaign has not run).
"""

import copy
import hashlib
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "flow"))
import pad_delay as pd  # noqa: E402


def fake_report(inst, units):
    """Arc delay = 2 + corner index/10 + load/10, so the answers are known."""
    corners = []
    for i, u in enumerate(units):
        times = {}
        for arc, edge, load, trig, targ, (start, _) in pd.arc_specs(inst):
            d = 2.0 + i * 0.1 + (load or 0) / 10
            times.setdefault(trig, set()).add(start + 0.2)
            times.setdefault(targ, set()).add(start + 0.2 + d)
        meas = [{"name": n, "status": "pass",
                 "crossings": {"times": [t * 1e-9 for t in sorted(ts)], "truncated": False}}
                for n, ts in times.items()]
        corners.append({"process": u["process"], "temperature_c": u["temperature_c"],
                        "supply_v": dict(u["supply_v"]), "status": "pass", "measurements": meas})
    return {"corners": corners}


def rejects(label, report, m, want):
    try:
        pd.extract(report, "out10", m["campaign"])
    except pd.DeriveError as e:
        assert want in str(e), f"{label}: rejected for the wrong reason: {e}"
        print(f"ok rejects {label}")
        return
    raise AssertionError(f"{label}: accepted")


def main():
    m = pd.matrix()
    assert len(m["campaign"]) == 60, "campaign is 5 process x 3 temperature x 4 supply"
    for path, text in pd.generated(m).items():
        assert path.read_text() == text, f"{path.name} is stale: run python3 flow/pad_delay.py requests"
    print("ok decks and requests match corners.json")

    reports = {n: fake_report(inst, units) for n, (inst, units) in pd.request_names(m).items()}
    rec = pd.derive(reports, m, pd.json.loads(pd.LIBERTY.read_text()))
    data = reports["out10"]
    row = next(r for r in rec["table"] if (r["arc"], r["edge"], r["load_pf"]) == ("out_pad", "rise", 10))
    assert abs(row["min_ns"] - 3.0) < 1e-6 and abs(row["max_ns"] - 8.9) < 1e-6, row
    assert abs(row["spread_ns"] - 5.9) < 1e-6, row
    assert row["min_corner"] == "tt/-40C/vccd1.62/vddio2.97", row
    # CK at 20 pF, DQ at 5 pF: 1.5 ns at every corner, so no spread -- unlike
    # CK's global max minus DQ's global min.
    e = next(r for r in rec["epad"] if (r["ck_load_pf"], r["ck_edge"], r["dq_load_pf"], r["dq_edge"])
             == (20, "rise", 5, "rise"))
    assert abs(e["min_ns"] - 1.5) < 1e-6 and abs(e["spread_ns"]) < 1e-6, e
    print("ok min/max/spread and per-corner e_pad")

    bad = copy.deepcopy(data)
    del bad["corners"][7]
    rejects("a missing corner", bad, m, "missing")

    bad = copy.deepcopy(data)
    next(x for x in bad["corners"][3]["measurements"] if x["name"] == "pad_rise")["crossings"]["times"] = []
    rejects("a non-crossing output", bad, m, "0 threshold crossings")

    bad = copy.deepcopy(data)
    bad["corners"][5]["status"] = "error"
    rejects("a failed corner", bad, m, "status='error'")

    partial = dict(reports)
    del partial["lo20"]
    try:
        pd.derive(partial, m, pd.json.loads(pd.LIBERTY.read_text()))
    except pd.DeriveError:
        print("ok rejects a missing deck report")
    else:
        raise AssertionError("a missing deck report: accepted")

    liberty = pd.json.loads(pd.LIBERTY.read_text())
    unit = pd.probe_unit(m)
    xvalues = pd._collect(reports, m, "xcheck-", m["crosscheck"])
    tie = pd.probe_specs(m)["probe-analog-tie"]
    rows = pd.probe_rows("probe-analog-tie", fake_report(tie["inst"], [unit]), m, liberty, xvalues)
    # Same circuit as the committed cross-check: no shift, and the same
    # difference from the timing file.
    base = {r["edge"]: r["diff_ns"] for r in pd.crosscheck(reports, m, liberty)
            if (r["point"], r["arc"], r["load_pf"]) == ("xcheck_tt", "out_pad", 10)}
    assert all(r["shift_ns"] == 0 and r["diff_ns"] == base[r["edge"]] and r["result"] == "FAIL"
               for r in rows), rows
    moved = fake_report(tie["inst"], [unit])
    for corner in moved["corners"]:
        for meas in corner["measurements"]:
            if meas["name"].startswith("pad_"):
                meas["crossings"]["times"] = [t + 0.25e-9 for t in meas["crossings"]["times"]]
    rows = pd.probe_rows("probe-analog-tie", moved, m, liberty, xvalues)
    assert all(abs(r["shift_ns"] - 0.25) < 1e-9 and r["result"] == "FAIL" for r in rows), rows
    print("ok a probe's shift is against the committed figure, its difference against the timing file")

    for name, load in (("probe-out-load0p01", 0.01), ("probe-out-load550", 550)):
        spec = pd.probe_specs(m)[name]
        rows = pd.probe_rows(name, fake_report(spec["inst"], [unit]), m, liberty, xvalues)
        assert all(r["load_pf"] == load and r["result"] == pd.DIAGNOSTIC and r["limit_ns"] is None
                   and r["shift_ns"] is None and r["diff_ns"] == r["spice_ns"] - r["liberty_ns"]
                   for r in rows), rows
    print("ok a probe at a load the cross-check does not list is diagnostic: no tolerance, no shift")

    rows = pd.probe_rows("probe-analog-load", moved, m, liberty, xvalues)
    assert all(r["result"] == pd.LOAD_CHANGED and r["limit_ns"] is None
               and abs(r["shift_ns"] - 0.25) < 1e-9
               and r["diff_ns"] == r["spice_ns"] - r["liberty_ns"] for r in rows), rows
    print("ok a probe that loads the PAD node carries the timing file's figure as information only")

    spec = pd.probe_specs(m)["probe-out-load550"]
    lost = fake_report(spec["inst"], [unit])
    next(x for x in lost["corners"][0]["measurements"] if x["name"] == "pad_rise")["crossings"]["times"] = []
    rows = pd.probe_rows("probe-out-load550", lost, m, liberty, xvalues)
    assert [r["result"].startswith(pd.NO_DELAY) for r in rows] == [True, False], rows
    assert rows[0]["spice_ns"] is None and rows[0]["diff_ns"] is None and rows[0]["liberty_ns"] is not None, rows
    print("ok a probe with no threshold crossing is recorded as such, never as a delay")

    log, plain_log = pd.PLAIN_LOG.read_text(), pd.PLAIN_LOG
    try:
        with tempfile.TemporaryDirectory() as d:
            pd.PLAIN_LOG = Path(d) / "ngspice.txt"
            pd.PLAIN_LOG.write_text(log)
            assert len(pd._plain_corner("probe-plain", m)["corners"][0]["measurements"]) == 4
            pd.PLAIN_LOG.write_text(
                "\n".join(l for l in log.splitlines() if not l.startswith("pad_fall")))
            try:
                pd._plain_corner("probe-plain", m)
            except pd.DeriveError as e:
                assert "'pad_rise'" in str(e) and "'pad_fall'" not in str(e), e
                print("ok the standalone deck's ngspice output with a missing crossing is rejected")
            else:
                raise AssertionError("a plain-probe log without pad_fall: accepted")
    finally:
        pd.PLAIN_LOG = plain_log

    stray = [p.name for p in pd.REC.glob("probe-*.report.json")
             if p.name[:-len(".report.json")] not in pd.probe_specs(m)]
    assert not stray, f"probe reports without a deck and a request: {stray}"

    for name in pd.probe_specs(m):
        if not pd.report_path(name).exists():
            continue
        rep = pd._load(name)
        recorded = rep["units"][0]["deck_sha256"] if "units" in rep else rep["environment"]["netlist_sha256"]
        deck = hashlib.sha256((pd.PROBES / f"{name}.sp").read_bytes()).hexdigest()
        assert recorded == deck, f"{name}: the report was not run from the committed deck"
    print("ok every recorded probe report was run from its committed deck")

    bad = dict(result="FAIL", point="xcheck_tt", arc="out_pad", edge="rise", load_pf=10,
               diff_ns=-1.0, limit_ns=0.5)
    try:
        pd.publish_guard([bad, dict(bad, result="pass")])
    except pd.DeriveError as e:
        assert "1 of 2" in str(e), e
        print("ok refuses to publish the table and e_pad while the cross-check fails")
    else:
        raise AssertionError("a failing cross-check: table published")
    pd.publish_guard([dict(bad, result="pass")])

    try:
        pd.check_new_report("xcheck_tt-out10")
    except SystemExit as e:
        assert "append-only" in str(e), e
        print("ok sim refuses to run over a recorded report")
    else:
        raise AssertionError("sim would overwrite a recorded report")

    for name, text in pd.committed_outputs().items():
        assert (pd.REC / name).read_text() == text, (
            f"{name} is stale: run python3 flow/pad_delay.py derive")
    print("ok committed record matches the committed reports")


if __name__ == "__main__":
    main()
