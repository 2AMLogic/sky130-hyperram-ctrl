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
  fails, and sim publishes a complete, append-only record even with concurrent
  attempts or a failed deck;
- the committed record equals a fresh derivation of the committed reports
  (cross-check only while the campaign has not run).
"""

import copy
import hashlib
import json
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier, local
from unittest.mock import patch

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "flow"))
import pad_delay as pd  # noqa: E402


def fake_report(inst, units, timing=pd.DEFAULT_TIMING):
    """Arc delay = 2 + corner index/10 + load/10, so the answers are known."""
    corners = []
    for i, u in enumerate(units):
        times = {}
        for arc, edge, load, trig, targ, (start, _) in pd.arc_specs(inst, timing=timing):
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


def check_sim_publication():
    """Drive the sim entry point through a failed deck, then two simultaneous retries."""
    for name in ("probe-plain", "probe-analog-tie"):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            records = root / "records"
            shared = root / "requests/.klt/sim/previous-run/stdout.bin"
            shared.parent.mkdir(parents=True)
            shared.write_text("previous run\n")
            barrier = Barrier(2)
            thread = local()
            fail = True
            check_new_report = pd.check_new_report

            def fake_klt(*args, env):
                outdir = Path(args[args.index("--outdir") + 1])
                report = Path(args[args.index("--report-out") + 1])
                assert outdir.parent.parent == records / ".attempts"
                outdir.mkdir()
                token = outdir.parent.name
                log = outdir / "stdout.bin"
                log.write_text(f"{token}\n" + "\n".join(f"{n} = 5e-8" for n in pd.PLAIN_MEAS))
                rep = {"status": "error" if fail else "pass", "token": token,
                       "units": [{"stdout": log.name}]}
                report.write_text(json.dumps(rep))
                if fail:
                    raise SystemExit("failed deck")
                thread.staged = True
                return rep

            def check_before_publish(name):
                check_new_report(name)
                if getattr(thread, "staged", False):
                    # Both retries have now passed the existence check just before publication.
                    thread.staged = False
                    barrier.wait(timeout=10)

            def run():
                try:
                    pd.main(["pad_delay.py", "sim", name])
                except SystemExit as e:
                    return str(e)
                return ""

            with (
                patch.object(pd, "BASE", root),
                patch.object(pd, "REC", records),
                patch.object(pd, "klt_json", fake_klt),
                patch.object(pd, "check_new_report", check_before_publish),
            ):
                error = run()
                assert "failed deck" in error and "retained" in error, error
                assert not pd.report_path(name).exists()
                failed, = (records / ".attempts").iterdir()
                assert json.loads((failed / f"evidence/{name}.report.json").read_text())["status"] == "error"
                assert (failed / "artifacts/stdout.bin").is_file()
                fail = False
                with ThreadPoolExecutor(max_workers=2) as pool:
                    results = list(pool.map(lambda _: run(), range(2)))
                loser, = [r for r in results if r]
                assert "append-only" in loser and "retained" in loser, results
                path = pd.report_path(name)
                rep = json.loads(path.read_text())
                assert rep["status"] == "pass"
                if name == "probe-plain":
                    assert path.with_name(pd.PLAIN_LOG).read_text().splitlines()[0] == rep["token"]
                attempts = {p.name for p in (records / ".attempts").iterdir()}
                assert failed.name in attempts and rep["token"] not in attempts and len(attempts) == 2, attempts
                assert shared.read_text() == "previous run\n"
    print("ok sim preserves failed attempts and publishes each complete record once")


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

    for name, load in (("probe-out-load0p01", 0.01), ("probe-out-load550", 550),
                       ("probe-out-load550-long", 550)):
        spec = pd.probe_specs(m)[name]
        timing = spec.get("timing", pd.DEFAULT_TIMING)
        rows = pd.probe_rows(name, fake_report(spec["inst"], [unit], timing), m, liberty, xvalues)
        assert len(rows) == 2, rows
        assert all(r["load_pf"] == load and r["result"] == pd.DIAGNOSTIC and r["limit_ns"] is None
                   and r["shift_ns"] is None and r["diff_ns"] == r["spice_ns"] - r["liberty_ns"]
                   for r in rows), rows
    print("ok a probe at a load the cross-check does not list is diagnostic: no tolerance, no shift")

    request = pd.probe_request("probe-out-load550-long", m)
    assert request["analysis"]["args"] == "25p 320n 0 250p", request
    assert all(meas["crossings"]["to"] == "320n" for meas in request["measurements"]), request
    assert "PULSE(0 1 40n 0.4333n 0.4333n 139.5667n 330n)" in pd.probe_deck_text(
        "probe-out-load550-long", m)
    print("ok the long 550 pF probe uses the extended stimulus and measurement windows")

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

    name = "probe-analog-load-in"
    report = pd._load(name)
    xvalues = pd._collect(pd._crosscheck_reports(m), m, "xcheck-", m["crosscheck"])
    rows = pd.probe_rows(name, report, m, liberty, xvalues)
    assert [(r["edge"], r["limit_ns"], r["result"]) for r in rows] == [
        ("rise", 0.30, "FAIL"), ("fall", 0.30, "FAIL")], rows
    assert "0 of 2 probe results at cross-check points" in pd.probe_summary(rows, m)
    print("ok analog loading leaves the PAD-to-IN slew and load at the cross-check point")

    corner = report["corners"][0]
    next(x for x in corner["measurements"] if x["name"] == "inr_rise")["crossings"]["times"] = []
    rows = pd.probe_rows(name, report, m, liberty, xvalues)
    summary = pd.probe_summary(rows, m)
    assert "pad_in rise (PAD load n/a): inr_rise: 0 threshold crossings" in summary, summary
    assert rows[1]["result"] == "FAIL", rows
    corner["status"] = "error"
    rows = pd.probe_rows(name, report, m, liberty, xvalues)
    summary = pd.probe_summary(rows, m)
    for edge in pd.EDGES:
        assert f"pad_in {edge} (PAD load n/a): status='error'" in summary, summary
    print("ok the summary renders missing crossings and a failed input corner")

    plain = pd.report_path("probe-plain")
    log = plain.with_name(pd.PLAIN_LOG).read_text()
    assert len(pd._plain_corner("probe-plain", m)["corners"][0]["measurements"]) == 4
    with tempfile.TemporaryDirectory() as d, patch.object(pd, "REC", Path(d)):
        pd.report_path("probe-plain").write_bytes(plain.read_bytes())
        (pd.REC / pd.PLAIN_LOG).write_text(
            "\n".join(l for l in log.splitlines() if not l.startswith("pad_fall")))
        try:
            pd._plain_corner("probe-plain", m)
        except pd.DeriveError as e:
            assert "'pad_rise'" in str(e) and "'pad_fall'" not in str(e), e
            print("ok the standalone deck's ngspice output with a missing crossing is rejected")
        else:
            raise AssertionError("a plain-probe log without pad_fall: accepted")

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
    check_sim_publication()

    for name, text in pd.committed_outputs().items():
        assert (pd.REC / name).read_text() == text, (
            f"{name} is stale: run python3 flow/pad_delay.py derive")
    print("ok committed record matches the committed reports")


if __name__ == "__main__":
    main()
