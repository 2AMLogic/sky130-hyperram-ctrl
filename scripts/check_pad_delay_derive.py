#!/usr/bin/env python3
"""Check flow/pad_delay.py's derivation and its committed outputs, without
ngspice, klt, a PDK or the fleet.

- the committed requests equal a fresh generation from corners.json;
- on synthetic reports: min/max/spread and their corners come out right, and
  e_pad is the per-corner CK-minus-DQ difference;
- negative controls: a missing corner, a non-crossing output and a failed
  corner are each rejected;
- the committed record equals a fresh derivation of the committed reports
  (cross-check only while the campaign has not run).
"""

import copy
import sys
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

    for name, text in pd.committed_outputs().items():
        assert (pd.REC / name).read_text() == text, (
            f"{name} is stale: run python3 flow/pad_delay.py derive")
    print("ok committed record matches the committed reports")


if __name__ == "__main__":
    main()
