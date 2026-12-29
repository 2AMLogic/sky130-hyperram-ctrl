#!/usr/bin/env python3
"""Derive, verify and self-test the machine-readable T1 item 8 characterization table.

Reproduces sim/hyperram/records/characterization.json purely from committed records
without rerunning layout, synthesis, STA or simulation.

Usage:
  python3 -I scripts/derive_characterization.py --write
  python3 -I scripts/derive_characterization.py --check
  python3 -I scripts/derive_characterization.py --self-test [--require-git-2ff11a6]
"""

import argparse
import ast
import csv
import hashlib
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "flow"))
import delay_chain  # noqa: E402
from hyperram import area_measurements, parse_sta_postroute_marker, sta_clock_echo_matches  # noqa: E402

DEFAULT_OUT = "sim/hyperram/records/characterization.json"

SPEC_PATH = "spec/target-spec.md"
CLOCK_IF_PATH = "spec/clock-interface.md"
PAD_IF_PATH = "spec/pad-interface.md"
MANIFEST_PATH = "manifests/sky130-hyperram-ctrl.json"
SIGNOFF_PATH = "manifests/sky130-hyperram-ctrl.signoff.json"
ITEM1_EVIDENCE = "evidence/item1.json"
ITEM1_INVENTORY = "attest/item1.json"

STA_PR_REQ = "flow/sta-hyperram-postroute.json"
STA_PR_REC = "sim/hyperram/records/sta-postroute.json"
STA_PR_AREQ = "flow/sta-hyperram-postroute-async.json"
STA_PR_AREC = "sim/hyperram/records/sta-postroute-async.json"
STA_PR_NOTE = "sim/hyperram/records/STA-postroute.md"
STA_PRE_REQ = "flow/sta-hyperram.json"
STA_PRE_REC = "sim/hyperram/records/sta.json"

AREA_REC = "layout/records/area.json"
PNR_REC = "layout/records/place-and-route.response.json"
SYNTH_STAT_REC = "sim/hyperram/records/synth-stat.json"
SYNTH_NETLIST = "sim/hyperram/records/hyperram_ctrl.netlist.v"
ROUTED_NETLIST = "layout/records/hyperram_ctrl.routed.v"
ROUTED_DEF = "layout/records/hyperram_ctrl.def"
ROUTED_SPEF = "layout/records/hyperram_ctrl.spef"
ROUTED_GDS = "layout/records/hyperram_ctrl.gds"
ROUTED_SDF = "layout/records/hyperram_ctrl.tt_025C_1v80.sdf"
STA_SDF_REC = "layout/records/sta-sdf.response.json"

STALE_MARKER = "layout/STALE.json"  # see scripts/check_layout_binding.py

SDF_CHECKSUMS = "sim/hyperram/records/functional-verification-ctrl-sdf.checksums.json"
SDF_REPORT = "sim/hyperram/records/functional-verification-ctrl-sdf.report.json"
SDF_REQ = "flow/functional-verification-ctrl-sdf.json"
GL_REPORT = "sim/hyperram/records/functional-verification-ctrl-gl.report.json"
GL_REQ = "flow/functional-verification-ctrl-gl.json"
CK_TRACE_NOTE = "sim/hyperram/records/CK-TRACE.md"

DELAY_REPORT = "sim/delay-chain/records/sim.report.json"
DELAY_CORNERS = "sim/delay-chain/corners.json"
DELAY_NETLIST = "sim/delay-chain/dlychain.sp"

PAD_RECORD = "sim/pad-sta/records/RECORD.md"
PAD_NETLIST = "sim/pad-sta/records/padwrap.v"
PAD_INVENTORY = "sim/pad-sta/records/inventory.tsv"
PAD_KLT_PROBE = "sim/pad-sta/records/klt-0.9.2-attempt/response-probe4-default.json"
PAD_OPENSTA_RUNS = [
    ("sim/pad-sta/records/opensta-tt-5pf.log", "tt_025C_1v80", "tt_tt_025C_1v80_3v30", 5.0, True),
    ("sim/pad-sta/records/opensta-tt-10pf.log", "tt_025C_1v80", "tt_tt_025C_1v80_3v30", 10.0, True),
    ("sim/pad-sta/records/opensta-tt-20pf.log", "tt_025C_1v80", "tt_tt_025C_1v80_3v30", 20.0, True),
    ("sim/pad-sta/records/opensta-ss-10pf.log", "ss_100C_1v60", "ss_ss_100C_1v60_3v00", 10.0, True),
    ("sim/pad-sta/records/opensta-ff-oow-10pf.log", "ff_n40C_1v95", "ff_ff_n40C_1v95_5v50", 10.0, False),
]

DRC_REC = "layout/records/drc.report.json"
LVS_REC = "layout/lvs/records/report.json"
LVS_EXTRACT_REC = "layout/lvs/records/extract.response.json"
LVS_SPICE = "layout/lvs/records/hyperram_ctrl.gate.spice"
ERC_REC = "layout/records/erc.report.json"

CORE_VMIN_V = 1.62
CORE_VMAX_V = 1.98
IO_VMIN_V = 2.97
IO_VMAX_V = 3.63

CORNER_V_RE = re.compile(r"_(\d)v(\d{2})$")
VDDIO_RE = re.compile(r"^(\d)v(\d{2})$")
ROW_BENCH_RE = re.compile(r"^test_row(\d+)_.*\.py$")

# The committed functional reports record test names and outcomes. The clock
# comes from hrbench.PERIOD_NS and the explicit period in the Row 7 test.
BENCH_DEFAULT_CLOCK_PERIOD_NS = 20.0
BENCH_CLOCK_PERIOD_OVERRIDES_NS = {"cr0_write_leaves_rwds_hi_z_25mhz": 40.0}


class CharacterizationError(RuntimeError):
    pass


def sha256_file(path: Path) -> str:
    if not path.is_file():
        raise CharacterizationError(f"missing required input file: {path}")
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def load_json(root: Path, rel: str) -> dict:
    p = root / rel
    if not p.is_file():
        raise CharacterizationError(f"missing required JSON input: {rel}")
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise CharacterizationError(f"malformed JSON in {rel}: {exc}") from exc


def corner_supply_v(corner: str) -> float:
    m = CORNER_V_RE.search(corner)
    if not m:
        raise CharacterizationError(f"cannot parse core supply voltage from corner name {corner!r}")
    return float(f"{m.group(1)}.{m.group(2)}")


def parse_vddio(raw: str) -> float:
    m = VDDIO_RE.match(raw)
    if not m:
        raise CharacterizationError(f"cannot parse vddio token {raw!r}")
    return float(f"{m.group(1)}.{m.group(2)}")


def parse_spec_rows(root: Path) -> list:
    p = root / SPEC_PATH
    if not p.is_file():
        raise CharacterizationError(f"missing spec file: {SPEC_PATH}")
    lines = p.read_text(encoding="utf-8").splitlines()
    rows = []
    in_table = False
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("| # | Parameter |"):
            in_table = True
            continue
        if not in_table:
            continue
        if not stripped.startswith("|"):
            break
        cells = [c.strip() for c in stripped.strip("|").split("|")]
        if all(set(c) <= {"-", ":"} for c in cells):
            continue
        if len(cells) != 7:
            raise CharacterizationError(f"unexpected column count in {SPEC_PATH} table row: {line!r}")
        rows.append(
            {
                "row_id": cells[0],
                "parameter": cells[1],
                "target": cells[2],
                "fallback": cells[3],
                "stretch": cells[4],
                "proof": cells[5],
                "declared_corners": cells[6],
            }
        )
    if not rows:
        raise CharacterizationError(f"no specification rows parsed from {SPEC_PATH}")
    return rows


def discover_bench_tests(root: Path) -> tuple:
    ctrl_dir = root / "verification/ctrl"
    if not ctrl_dir.is_dir():
        raise CharacterizationError("missing controller testbench directory: verification/ctrl")
    row_to_tests = {}
    cross_row_tests = {}
    for py_path in sorted(ctrl_dir.glob("test_*.py")):
        if py_path.name == "test_all.py":
            continue
        tree = ast.parse(py_path.read_text(encoding="utf-8"), filename=str(py_path))
        tests = []
        for node in tree.body:
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for dec in node.decorator_list:
                is_test = (
                    (isinstance(dec, ast.Attribute) and dec.attr == "test")
                    or (
                        isinstance(dec, ast.Call)
                        and isinstance(dec.func, ast.Attribute)
                        and dec.func.attr == "test"
                    )
                )
                if is_test:
                    tests.append(node.name)
                    break
        rel = py_path.relative_to(root).as_posix()
        m = ROW_BENCH_RE.match(py_path.name)
        if m:
            row_id = str(int(m.group(1)))
            row_to_tests[row_id] = {"module": rel, "tests": tests}
        else:
            cross_row_tests[py_path.stem] = {"module": rel, "tests": tests}
    return row_to_tests, cross_row_tests


def item1_attests_netlist(root: Path, manifest: dict, netlist_path: str, digest: str) -> bool:
    citation = (manifest.get("evidence") or {}).get("1") or {}
    if citation.get("file") != ITEM1_EVIDENCE or not (root / ITEM1_EVIDENCE).is_file():
        return False
    evidence = load_json(root, ITEM1_EVIDENCE)
    if evidence.get("t1_item") != 1 or evidence.get("status") != "pass":
        return False

    binding = (evidence.get("provenance") or {}).get("input") or {}
    members = {}
    for member in binding.get("paths") or []:
        path = member.get("path") or {}
        rel = path.get("path")
        if path.get("scope") != "repo" or not isinstance(rel, str) or rel in members:
            return False
        file = (root / rel).resolve()
        if not file.is_relative_to(root.resolve()) or not file.is_file():
            return False
        members[rel] = sha256_file(file)
        if members[rel] != member.get("content_hash"):
            return False
    if ITEM1_INVENTORY not in members or members.get(netlist_path) != digest:
        return False

    # klt's input-set digest is the hash of the bytewise path-sorted sha256sum lines.
    payload = "".join(
        f"{members[rel].removeprefix('sha256:')}  {rel}\n"
        for rel in sorted(members, key=lambda rel: rel.encode("utf-8"))
    )
    combined = "sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()
    if combined != binding.get("content_hash") or combined != citation.get("content_hash"):
        return False

    checks = (evidence.get("attestation") or {}).get("checks") or []
    return any(
        c.get("check") == "present" and c.get("role") == "derived"
        and c.get("path") == netlist_path and c.get("content_hash") == digest and c.get("passed") is True
        for c in checks
    ) and any(
        c.get("check") == "command" and c.get("role") == "freshness"
        and c.get("target") == netlist_path and c.get("exit_status") == 0 and c.get("passed") is True
        for c in checks
    )


def extract_sta_reading(
    root: Path,
    *,
    req_rel: str,
    rec_rel: str,
    relationship: str,
    scope: str,
    expect_def: bool,
    manifest: dict,
) -> dict:
    req = load_json(root, req_rel)
    rec = load_json(root, rec_rel)
    if rec.get("status") != "ok":
        raise CharacterizationError(f"{rec_rel} status is {rec.get('status')!r}, expected 'ok'")

    requested_corners = (req.get("pdk") or {}).get("corners")
    if not isinstance(requested_corners, list) or not requested_corners:
        raise CharacterizationError(f"{req_rel} declares no pdk.corners list")

    raw_corners = rec.get("corners")
    if not isinstance(raw_corners, list):
        raise CharacterizationError(f"{rec_rel} has no corners list")

    by_name = {}
    for idx, entry in enumerate(raw_corners):
        cname = entry.get("corner")
        if not isinstance(cname, str):
            raise CharacterizationError(f"{rec_rel} corners[{idx}] has no corner name")
        by_name[cname] = (idx, entry)

    missing = [c for c in requested_corners if c not in by_name]
    if missing:
        raise CharacterizationError(
            f"{rec_rel} is missing requested corner(s) {', '.join(missing)} "
            f"(requested by {req_rel})"
        )

    if list(by_name) != requested_corners or len(raw_corners) != len(requested_corners):
        raise CharacterizationError(f"{rec_rel} corner list does not match {req_rel}")
    clock_targets = rec.get("clock_targets") or {}
    clock_groups = clock_targets.get("clock_groups") or []
    if (not sta_clock_echo_matches(rec, req)
            or bool(clock_groups) != (relationship == "asynchronous_clock_groups")):
        raise CharacterizationError(f"{rec_rel} clock settings do not match {req_rel} ({relationship})")
    ports = [clock.get("port") for clock in clock_targets.get("clocks") or []]
    expected_ports = ["clk", "hb_rwds_i"] if expect_def else ["clk"]
    expected_mode = "propagated" if expect_def else "ideal"
    if ports != expected_ports or rec.get("clock_mode") != expected_mode:
        raise CharacterizationError(f"{rec_rel} clock settings do not support {relationship}")
    geometry_source = "routed" if expect_def else "netlist_estimate"
    if rec.get("geometry_source") != geometry_source or rec.get("hdl_toplevel") != req.get("hdl_toplevel"):
        raise CharacterizationError(f"{rec_rel} geometry_source/hdl_toplevel do not match {req_rel}")

    inputs = (("def", ROUTED_DEF), ("spef", ROUTED_SPEF)) if expect_def else (("verilog", SYNTH_NETLIST),)
    for key, rel in inputs:
        raw = req.get(key)
        if not isinstance(raw, str) or ((root / req_rel).parent / raw).resolve() != (root / rel).resolve():
            raise CharacterizationError(f"{req_rel} {key} does not resolve to {rel}")
        if rec.get(f"{key}_path") != {"path": rel, "scope": "repo"}:
            raise CharacterizationError(f"{rec_rel} {key}_path does not identify repo artifact {rel}")

    prov_input = (rec.get("provenance") or {}).get("input") or {}
    prov_hash = prov_input.get("content_hash")
    if not (isinstance(prov_hash, str) and prov_hash.startswith("sha256:")):
        raise CharacterizationError(f"{rec_rel} carries no provenance.input.content_hash")

    if expect_def:
        def_rel = ROUTED_DEF
        actual_def_hash = sha256_file(root / def_rel)
        if actual_def_hash != prov_hash:
            raise CharacterizationError(
                f"{def_rel} digest {actual_def_hash} disagrees with {rec_rel} "
                f"provenance.input.content_hash {prov_hash}"
            )
        marker = parse_sta_postroute_marker((root / STA_PR_NOTE).read_text(encoding="utf-8"))
        if marker is None:
            raise CharacterizationError(f"{STA_PR_NOTE} carries no well-formed input marker")
        marker_def, marker_spef = marker[1][0], marker[1][1]
        actual_spef_hash = sha256_file(root / ROUTED_SPEF)
        if marker_def != actual_def_hash or marker_spef != actual_spef_hash:
            raise CharacterizationError(
                f"{STA_PR_NOTE} run marker pins DEF {marker_def} / SPEF {marker_spef}, "
                f"but disk holds DEF {actual_def_hash} / SPEF {actual_spef_hash}"
            )
        verilog_env = rec.get("verilog_path")
        identity = {
            "def_path": def_rel,
            "def_sha256": prov_hash,
            "def_digest_verified_against_disk": True,
            "spef_path": ROUTED_SPEF,
            "spef_sha256_in_report": None,
            "spef_sha256_in_run_marker": marker_spef,
            "spef_sha256_on_disk": actual_spef_hash,
            "spef_digest_verified_against_run_marker": True,
            "run_marker_path": STA_PR_NOTE,
            "verilog_path": verilog_env.get("path") if isinstance(verilog_env, dict) else None,
            "source_to_netlist_binding": "unresolved",
            "source_to_netlist_binding_note": (
                "The input digest identifies the DEF. Binding it to routed Verilog and RTL "
                "requires additional provenance."
            ),
        }
    else:
        verilog_rel = SYNTH_NETLIST
        actual_net_hash = sha256_file(root / verilog_rel)
        if actual_net_hash != prov_hash:
            raise CharacterizationError(
                f"{verilog_rel} digest {actual_net_hash} disagrees with {rec_rel} "
                f"provenance.input.content_hash {prov_hash}"
            )
        attested = item1_attests_netlist(root, manifest, verilog_rel, prov_hash)
        identity = {
            "verilog_path": verilog_rel,
            "verilog_sha256": prov_hash,
            "verilog_digest_verified_against_disk": True,
            "def_path": None,
            "spef_path": None,
            "source_to_netlist_binding": "attested_via_item1" if attested else "unresolved",
            "source_to_netlist_binding_evidence": {
                "manifest_path": MANIFEST_PATH,
                "manifest_entry": "evidence.1",
                "attestation_path": ITEM1_EVIDENCE,
                "attestation_entry": "provenance.input",
            } if attested else None,
        }

    clock_assumption = {
        "clock_mode": rec.get("clock_mode"),
        "clocks": clock_targets.get("clocks", []),
        "clock_groups": clock_groups,
        "relationship": relationship,
        "clock_uncertainty_applied": bool((rec.get("clock_uncertainty") or {}).get("applied")),
    }

    corners_out = []
    unconstrained_endpoints = {}
    for cname in requested_corners:
        idx, entry = by_name[cname]
        v = corner_supply_v(cname)
        in_win = CORE_VMIN_V <= v <= CORE_VMAX_V
        elec = entry.get("electrical_checks") or {}
        completeness = entry.get("constraint_completeness") or {}
        unconstrained = (completeness.get("unconstrained_endpoints") or {}).get("count")
        if in_win and isinstance(unconstrained, int):
            unconstrained_endpoints[cname] = unconstrained
        corners_out.append(
            {
                "corner": cname,
                "supply_v": v,
                "in_decision_0004_window": in_win,
                "source_path": rec_rel,
                "source_entry": f"corners[{idx}]",
                "timing_status": entry.get("timing_status"),
                "fmax": {
                    "value": entry.get("fmax_mhz"),
                    "unit": "MHz",
                    "source_field": "fmax_mhz",
                },
                "estimated_power": {
                    "value": entry.get("estimated_power_mw"),
                    "unit": "mW",
                    "source_field": "estimated_power_mw",
                    "power_basis": entry.get("power_basis"),
                },
                "worst_setup_slack": {
                    "value": entry.get("worst_slack_ns"),
                    "unit": "ns",
                    "source_field": "worst_slack_ns",
                },
                "worst_hold_slack": {
                    "value": entry.get("worst_hold_slack_ns"),
                    "unit": "ns",
                    "source_field": "worst_hold_slack_ns",
                },
                "setup_violation_count": entry.get("setup_violation_count"),
                "hold_violation_count": entry.get("hold_violation_count"),
                "total_negative_slack_ns": entry.get("total_negative_slack_ns"),
                "total_negative_hold_slack_ns": entry.get("total_negative_hold_slack_ns"),
                "electrical_checks": {
                    "max_transition_violation_count": (elec.get("max_transition") or {}).get("violation_count"),
                    "max_capacitance_violation_count": (elec.get("max_capacitance") or {}).get("violation_count"),
                    "min_pulse_width_violation_count": (elec.get("min_pulse_width") or {}).get("violation_count"),
                    "min_period_violation_count": (elec.get("min_period") or {}).get("violation_count"),
                },
            }
        )

    in_win_rows = [c for c in corners_out if c["in_decision_0004_window"]]
    worst_in_win_setup = min(in_win_rows, key=lambda c: c["worst_setup_slack"]["value"])
    worst_in_win_hold = min(in_win_rows, key=lambda c: c["worst_hold_slack"]["value"])
    min_in_win_fmax = min(in_win_rows, key=lambda c: c["fmax"]["value"])
    max_in_win_power = max(in_win_rows, key=lambda c: c["estimated_power"]["value"])
    elec_keys = ("max_transition_violation_count", "max_capacitance_violation_count")
    elec_checked = [
        c for c in in_win_rows if all(isinstance(c["electrical_checks"][k], int) for k in elec_keys)
    ]
    elec_in_win_viols = [
        {
            "corner": c["corner"],
            "max_transition_violation_count": c["electrical_checks"]["max_transition_violation_count"],
            "max_capacitance_violation_count": c["electrical_checks"]["max_capacitance_violation_count"],
        }
        for c in in_win_rows
        if (c["electrical_checks"]["max_transition_violation_count"] or 0) > 0
        or (c["electrical_checks"]["max_capacitance_violation_count"] or 0) > 0
    ]

    return {
        "source_path": rec_rel,
        "source_sha256": sha256_file(root / rec_rel),
        "request_path": req_rel,
        "request_sha256": sha256_file(root / req_rel),
        "scope": scope,
        "geometry_source": rec.get("geometry_source"),
        "engine": rec.get("engine"),
        "engine_version": rec.get("engine_version"),
        "clock_assumption": clock_assumption,
        "netlist_or_layout_identity": identity,
        "in_window_summary": {
            "window_v": [CORE_VMIN_V, CORE_VMAX_V],
            "corner_count": len(in_win_rows),
            "min_fmax_mhz": {"value": min_in_win_fmax["fmax"]["value"], "unit": "MHz", "corner": min_in_win_fmax["corner"]},
            "max_estimated_power_mw": {
                "value": max_in_win_power["estimated_power"]["value"],
                "unit": "mW",
                "corner": max_in_win_power["corner"],
                "power_basis": max_in_win_power["estimated_power"]["power_basis"],
            },
            "worst_setup_slack_ns": {
                "value": worst_in_win_setup["worst_setup_slack"]["value"],
                "unit": "ns",
                "corner": worst_in_win_setup["corner"],
            },
            "worst_hold_slack_ns": {
                "value": worst_in_win_hold["worst_hold_slack"]["value"],
                "unit": "ns",
                "corner": worst_in_win_hold["corner"],
            },
            "in_window_electrical_checks_coverage": {
                "status": "checked" if len(elec_checked) == len(in_win_rows) else "unresolved",
                "checked_corner_count": len(elec_checked),
                "in_window_corner_count": len(in_win_rows),
                "unchecked_corners": [c["corner"] for c in in_win_rows if c not in elec_checked],
            },
            # None means the response carries no electrical results for some in-window corner,
            # which is not the same as a checked run with zero violations.
            "in_window_electrical_violations": (
                elec_in_win_viols if len(elec_checked) == len(in_win_rows) else None
            ),
            "unconstrained_endpoint_counts_by_corner": unconstrained_endpoints,
        },
        "corners": corners_out,
    }


def functional_sampling(report: dict, report_rel: str) -> dict:
    env = (report.get("environment") or {}).get("env") or {}
    raw = env.get("HRBENCH_SAMPLE_NS")
    try:
        offset = float(raw) if isinstance(raw, str) else None
    except ValueError:
        offset = None
    if offset is None or not math.isfinite(offset) or offset < 0:
        return {"value": None, "unit": "ns", "status": "unresolved", "source_path": report_rel,
                "source_entry": "environment.env"}
    return {"value": offset, "unit": "ns", "status": "recorded", "source_path": report_rel,
            "source_entry": "environment.env.HRBENCH_SAMPLE_NS"}


FUNCTIONAL_COUNT_KEYS = ("test_count", "passed_count", "failed_count", "skipped_count")


def functional_status_bucket(status) -> str:
    if status == "skipped":
        return "skipped"
    return "passed" if status == "passed" else "failed"


def reconcile_functional_counts(report: dict, report_rel: str) -> dict:
    tests = report.get("tests")
    if not isinstance(tests, list):
        raise CharacterizationError(f"{report_rel} carries no tests list")
    header = {key: report.get(key) for key in FUNCTIONAL_COUNT_KEYS}
    tally = dict.fromkeys(FUNCTIONAL_COUNT_KEYS, 0)
    tally["test_count"] = len(tests)
    for t in tests:
        tally[f"{functional_status_bucket(t.get('status'))}_count"] += 1
    drifted = [
        f"{key} is {header[key]!r} in the header but {tally[key]} in tests[]"
        for key in FUNCTIONAL_COUNT_KEYS
        if type(header[key]) is not int or header[key] != tally[key]
    ]
    if drifted:
        raise CharacterizationError(
            f"{report_rel} header counts disagree with the tally of its tests[] statuses: "
            + "; ".join(drifted)
        )
    return header


def functional_clock(period_ns: float) -> dict:
    return {"clock_period_ns": period_ns, "clock_frequency_mhz": 1000.0 / period_ns}


def functional_test_result(test: dict, index: int, report_rel: str) -> dict:
    name = test["name"]
    period_ns = BENCH_CLOCK_PERIOD_OVERRIDES_NS.get(name, BENCH_DEFAULT_CLOCK_PERIOD_NS)
    return {
        "test_index": index,
        "name": name,
        "status": test.get("status"),
        "sim_time_ns": test.get("sim_time_ns"),
        "source_path": report_rel,
        "source_entry": f"tests[{index}]",
        **functional_clock(period_ns),
    }


def functional_clock_conditions(results) -> list:
    periods = sorted({result["clock_period_ns"] for result in results})
    return [functional_clock(period) for period in periods]


def extract_sdf_functional(root: Path) -> dict:
    book = load_json(root, SDF_CHECKSUMS)
    sta = load_json(root, STA_SDF_REC)
    req = load_json(root, SDF_REQ)

    inputs = book.get("inputs")
    if not isinstance(inputs, list):
        raise CharacterizationError(f"{SDF_CHECKSUMS} carries no inputs list")
    recorded = {}
    for entry in inputs:
        rel = entry.get("path") if isinstance(entry, dict) else None
        want = entry.get("sha256") if isinstance(entry, dict) else None
        if not (isinstance(rel, str) and isinstance(want, str)):
            raise CharacterizationError(f"{SDF_CHECKSUMS} has an input without a path/sha256")
        if rel in recorded:
            raise CharacterizationError(f"{SDF_CHECKSUMS} lists input {rel} more than once")
        recorded[rel] = want
    for rel in (ROUTED_NETLIST, ROUTED_SDF):
        if rel not in recorded:
            raise CharacterizationError(f"{SDF_CHECKSUMS} is missing the input digest for {rel}")

    report_entry = book.get("report")
    if not isinstance(report_entry, dict):
        raise CharacterizationError(f"{SDF_CHECKSUMS} carries no report entry for {SDF_REPORT}")
    report_rel = report_entry.get("path")
    report_want = report_entry.get("sha256")
    if report_rel != SDF_REPORT or not isinstance(report_want, str):
        raise CharacterizationError(f"{SDF_CHECKSUMS} must name {SDF_REPORT} and its report digest")

    for rel, want in [*sorted(recorded.items()), (report_rel, report_want)]:
        got = sha256_file(root / rel)
        if got != want:
            raise CharacterizationError(
                f"{rel} digest drift against {SDF_CHECKSUMS}: expected {want}, got {got}"
            )

    sdf_env = sta.get("sdf")
    if not (isinstance(sdf_env, dict) and isinstance(sdf_env.get("content_hash"), str)):
        raise CharacterizationError(f"{STA_SDF_REC} carries no sdf.content_hash")
    sdf_rel = sdf_env.get("path")
    if sdf_rel != ROUTED_SDF or sdf_env.get("scope") != "repo":
        raise CharacterizationError(f"{STA_SDF_REC} sdf.path is {sdf_rel!r}, expected {ROUTED_SDF!r}")
    if sha256_file(root / ROUTED_SDF) != sdf_env["content_hash"]:
        raise CharacterizationError(f"{ROUTED_SDF} digest disagrees with {STA_SDF_REC} sdf.content_hash")
    if (book.get("sta") or {}).get("sdf_content_hash") != sdf_env["content_hash"]:
        raise CharacterizationError(f"{SDF_CHECKSUMS} sta.sdf_content_hash disagrees with {STA_SDF_REC}")

    prov_hash = ((sta.get("provenance") or {}).get("input") or {}).get("content_hash")
    def_rel = (sta.get("def_path") or {}).get("path")
    if not (isinstance(prov_hash, str) and isinstance(def_rel, str)):
        raise CharacterizationError(f"{STA_SDF_REC} carries no def_path / provenance.input.content_hash")
    actual_def_hash = sha256_file(root / def_rel)
    if actual_def_hash != prov_hash:
        raise CharacterizationError(
            f"{def_rel} digest {actual_def_hash} disagrees with {STA_SDF_REC} provenance {prov_hash}"
        )

    req_sdf = ((req.get("options") or {}).get("sdf") or {}).get("file")
    if not isinstance(req_sdf, str):
        raise CharacterizationError(f"{SDF_REQ} carries no options.sdf.file")
    req_sdf_path = ((root / SDF_REQ).parent / req_sdf).resolve()
    if sha256_file(req_sdf_path) != sdf_env["content_hash"]:
        raise CharacterizationError(f"{SDF_REQ} options.sdf.file digest disagrees with {STA_SDF_REC}")

    report = load_json(root, report_rel)
    counts = reconcile_functional_counts(report, report_rel)
    env = report.get("environment") or {}
    sdf_meta = env.get("sdf")
    if not (isinstance(sdf_meta, dict) and sdf_meta.get("annotated") is True):
        raise CharacterizationError(f"{report_rel} environment.sdf.annotated is not literal true")
    sampling = functional_sampling(report, report_rel)

    tests = report["tests"]
    by_name = {}
    failed_tests = []
    passed_tests = []
    skipped_tests = []
    for idx, t in enumerate(tests):
        msg = t.get("error_message")
        first_line = msg.splitlines()[0] if isinstance(msg, str) and msg else None
        if first_line is not None and len(first_line) > 200:
            first_line = first_line[:197] + "..."
        rec_item = functional_test_result(t, idx, report_rel)
        bucket = functional_status_bucket(rec_item["status"])
        if bucket == "skipped":
            skipped_tests.append(rec_item)
        elif bucket == "failed":
            rec_item["error_type"] = t.get("error_type")
            rec_item["error_message_summary"] = first_line
            rec_item["checksum_companion_path"] = SDF_CHECKSUMS
            rec_item["report_sha256"] = report_want
            failed_tests.append(rec_item)
        else:
            passed_tests.append(rec_item)
        by_name[rec_item["name"]] = rec_item

    dropped_summary = {
        k: {"count": v.get("count"), "reason": v.get("reason")}
        for k, v in sorted((sdf_meta.get("dropped") or {}).items())
    }

    return {
        "run_id": "post_route_sdf",
        "scope": "controller_core_only_routed",
        "source_path": report_rel,
        "report_sha256": report_want,
        "checksum_companion_path": SDF_CHECKSUMS,
        "checksum_companion_sha256": sha256_file(root / SDF_CHECKSUMS),
        "request_path": SDF_REQ,
        "offline_freshness_check": {
            "status": "pass",
            "checker": "python3 scripts/check_sdf_evidence.py",
            "note": (
                "Offline digest and annotation freshness passed; this binds the report to its "
                "routed netlist, SDF and DEF. See the recorded functional verdict and annotation status."
            ),
        },
        "verdict": report.get("status"),
        "counts": counts,
        "condition": {
            "corner": "tt_025C_1v80",
            "sdf_corner_selector": sdf_meta.get("corner"),
            "clock_conditions": functional_clock_conditions(by_name.values()),
            "clock_assumption": "Cocotb core clock configured per test with post-route SDF delays",
            "ck_sampling_offset": sampling,
            "device_model_params": "PLACEHOLDER (verification/hyperram_model/model.py; unratified #2)",
        },
        "annotation": {
            "annotated": sdf_meta.get("annotated"),
            "partial": sdf_meta.get("partial"),
            "entries": sdf_meta.get("entries"),
            "dropped": dropped_summary,
            "renamed_instance_count": len(sdf_meta.get("renamed") or []),
        },
        "netlist_or_layout_identity": {
            "routed_verilog_path": ROUTED_NETLIST,
            "routed_verilog_sha256": recorded[ROUTED_NETLIST],
            "sdf_path": ROUTED_SDF,
            "sdf_sha256": recorded[ROUTED_SDF],
            "sta_sdf_response_path": STA_SDF_REC,
            "def_path": def_rel,
            "def_sha256": prov_hash,
            "spef_bound_in_sta_sdf_response": False,
        },
        "reproducer": "make post-route-verify",
        "failed_tests": failed_tests,
        "passed_tests": passed_tests,
        "skipped_tests": skipped_tests,
        "_by_name": by_name,
    }


def extract_gl_functional(root: Path) -> dict:
    report = load_json(root, GL_REPORT)
    counts = reconcile_functional_counts(report, GL_REPORT)
    inputs = report.get("inputs") or {}
    net_info = inputs.get("netlist") or {}
    net_rel = net_info.get("path")
    net_want = net_info.get("sha256")
    if not (isinstance(net_rel, str) and isinstance(net_want, str)):
        raise CharacterizationError(f"{GL_REPORT} carries no inputs.netlist path/sha256")
    actual_net = sha256_file(root / net_rel)
    if actual_net != net_want:
        raise CharacterizationError(
            f"{net_rel} digest {actual_net} disagrees with {GL_REPORT} inputs.netlist.sha256 {net_want}"
        )
    by_name = {
        t["name"]: functional_test_result(t, idx, GL_REPORT)
        for idx, t in enumerate(report["tests"])
    }
    return {
        "run_id": "pre_layout_gl_zero_delay",
        "scope": "controller_core_only_synthesized_zero_delay",
        "source_path": GL_REPORT,
        "report_sha256": sha256_file(root / GL_REPORT),
        "request_path": GL_REQ,
        "verdict": report.get("status"),
        "counts": counts,
        "condition": {
            "corner": "zero_delay_functional",
            "sdf_annotated": False,
            "defines": inputs.get("defines"),
            "clock_conditions": functional_clock_conditions(by_name.values()),
            "clock_assumption": "Cocotb core clock configured per test with zero-delay FUNCTIONAL cell models",
            "ck_sampling_offset": functional_sampling(report, GL_REPORT),
            "device_model_params": "PLACEHOLDER (verification/hyperram_model/model.py; unratified #2)",
        },
        "netlist_or_layout_identity": {
            "verilog_path": net_rel,
            "verilog_sha256": net_want,
            "pdk_models": inputs.get("pdk_models"),
        },
        "reproducer": "make -C verification/ctrl GL=1",
        "_by_name": by_name,
    }


def declared_stale_route(root: Path, routed_from: str | None) -> dict | None:
    """The route state layout/STALE.json declares, or None when there is no marker to honour.

    A marker is honoured only while the route's input differs from the committed
    netlist and the marker names that netlist. check_layout_binding.py (step 6e)
    additionally enforces the README/ROADMAP banners and rejects a lingering marker.
    """
    current = sha256_file(root / SYNTH_NETLIST)
    if routed_from == current or not (root / STALE_MARKER).is_file():
        return None
    marker = load_json(root, STALE_MARKER)
    if not isinstance(marker, dict) or marker.get("netlist_hash") != current or not marker.get("issue"):
        raise CharacterizationError(
            f"{STALE_MARKER} must name the committed netlist {current} and a tracking issue"
        )
    if not routed_from:
        raise CharacterizationError(f"{PNR_REC} does not identify its input netlist")
    return {
        "status": "stale",
        "declared_by": STALE_MARKER,
        "rebuild_issue": marker["issue"],
        "routed_from_netlist_sha256": routed_from,
        "committed_netlist_sha256": current,
        "note": (
            "Layout-derived evidence (post-route STA, post-route SDF, routed area, DRC, LVS, ERC) "
            "describes the netlist the route was built from, not the committed netlist."
        ),
    }


def extract_area(root: Path) -> dict:
    area = load_json(root, AREA_REC)
    pnr = load_json(root, PNR_REC)
    synth = load_json(root, SYNTH_STAT_REC)

    try:
        expected = area_measurements(pnr, synth)
    except (KeyError, TypeError) as exc:
        raise CharacterizationError(f"{PNR_REC} or {SYNTH_STAT_REC} has incomplete area measurements: {exc}") from exc
    pnr_input_hash = ((pnr.get("provenance") or {}).get("input") or {}).get("content_hash")
    route_state = declared_stale_route(root, pnr_input_hash)
    if route_state:
        # synth-stat.json describes the committed netlist, so it cannot check
        # (or accompany) the synthesized area recorded by the older route run.
        del expected["synth_stdcell_area_um2"]
    for field, want in expected.items():
        actual = area.get(field)
        expected_types = (bool,) if isinstance(want, bool) else (int, float)
        if type(actual) not in expected_types or actual != want:
            raise CharacterizationError(
                f"{AREA_REC} {field}={actual!r} disagrees with {PNR_REC}/{SYNTH_STAT_REC} "
                f"and the row 17 calculation (expected {want!r})"
            )

    if pnr.get("status") != "ok" or pnr.get("stage_reached") != "route":
        raise CharacterizationError(f"{PNR_REC} does not report a completed route")
    for key, rel in (("def_path", ROUTED_DEF), ("gds_path", ROUTED_GDS), ("verilog_path", ROUTED_NETLIST)):
        if pnr.get(key) != {"path": rel, "scope": "repo"}:
            raise CharacterizationError(f"{PNR_REC} {key} does not identify repo artifact {rel}")

    actual_synth_net = sha256_file(root / SYNTH_NETLIST)
    if pnr_input_hash != actual_synth_net and not route_state:
        raise CharacterizationError(
            f"{SYNTH_NETLIST} digest {actual_synth_net} disagrees with {PNR_REC} provenance {pnr_input_hash}"
        )

    def_sha = sha256_file(root / ROUTED_DEF)
    gds_sha = sha256_file(root / ROUTED_GDS)
    routed_v_sha = sha256_file(root / ROUTED_NETLIST)

    result = {
        "source_path": AREA_REC,
        "source_sha256": sha256_file(root / AREA_REC),
        "cross_checked_sources": [PNR_REC, SYNTH_STAT_REC],
        "condition_or_corner": "tt_025C_1v80",
        "scope_summary": "controller_core_only (excludes I/O pad ring)",
        "row17_budget_proposal": {
            "max_core_area_um2": area.get("row17_max_core_um2"),
            "max_core_area_mm2": (
                round(area["row17_max_core_um2"] / 1_000_000, 6)
                if isinstance(area.get("row17_max_core_um2"), (int, float))
                else None
            ),
            "within_proposed_budget": area.get("within_row17_budget"),
            "ratified": False,
            "note": area.get("note"),
        },
        "netlist_or_layout_identity": {
            "input_synthesized_netlist_path": SYNTH_NETLIST,
            "input_synthesized_netlist_sha256": pnr_input_hash,
            "routed_def_path": ROUTED_DEF,
            "routed_def_sha256": def_sha,
            "routed_gds_path": ROUTED_GDS,
            "routed_gds_sha256": gds_sha,
            "routed_verilog_path": ROUTED_NETLIST,
            "routed_verilog_sha256": routed_v_sha,
            "routed_output_binding": "unresolved",
            "routed_output_binding_note": "The place-and-route response names output paths and pins its input digest.",
        },
        "figures": [
            {
                "area_type": "routed_core_area",
                "scope": "controller_core_only_routed",
                "excludes_io_pad_ring": True,
                "value": area.get("core_area_um2"),
                "unit": "um^2",
                "source_path": AREA_REC,
                "source_field": "core_area_um2",
                "secondary_source": f"{PNR_REC}:core_area_um2",
                "condition_or_corner": "tt_025C_1v80",
            },
            {
                "area_type": "routed_core_area",
                "scope": "controller_core_only_routed",
                "excludes_io_pad_ring": True,
                "value": area.get("core_area_mm2"),
                "unit": "mm^2",
                "source_path": AREA_REC,
                "source_field": "core_area_mm2",
                "condition_or_corner": "tt_025C_1v80",
            },
            {
                "area_type": "routed_die_area",
                "scope": "controller_core_only_routed",
                "excludes_io_pad_ring": True,
                "value": area.get("die_area_um2"),
                "unit": "um^2",
                "source_path": AREA_REC,
                "source_field": "die_area_um2",
                "secondary_source": f"{PNR_REC}:die_area_um2",
                "condition_or_corner": "tt_025C_1v80",
            },
            {
                "area_type": "routed_standard_cell_utilization",
                "scope": "controller_core_only_routed",
                "excludes_io_pad_ring": True,
                "value": area.get("utilization_pct"),
                "unit": "%",
                "source_path": AREA_REC,
                "source_field": "utilization_pct",
                "secondary_source": f"{PNR_REC}:utilization_pct",
                "condition_or_corner": "tt_025C_1v80",
            },
            {
                "area_type": "synthesized_stdcell_area",
                "scope": "controller_core_only_synthesized",
                "excludes_io_pad_ring": True,
                "value": area.get("synth_stdcell_area_um2"),
                "unit": "um^2",
                "source_path": AREA_REC,
                "source_field": "synth_stdcell_area_um2",
                "secondary_source": f"{SYNTH_STAT_REC}:area_um2",
                "condition_or_corner": "synthesis_pre_layout",
            },
        ],
        "pnr_power_and_electrical_context": {
            "source_path": PNR_REC,
            "estimated_power": {
                "value": pnr.get("estimated_power_mw"),
                "unit": "mW",
                "source_field": "estimated_power_mw",
                "power_basis": pnr.get("power_basis"),
            },
            "fmax": {"value": pnr.get("fmax_mhz"), "unit": "MHz", "source_field": "fmax_mhz"},
            "max_transition_violation_count": pnr.get("max_transition_violation_count"),
            "max_capacitance_violation_count": pnr.get("max_capacitance_violation_count"),
            "antenna_violation_count": pnr.get("antenna_violation_count"),
            "synth_instance_count": synth.get("instance_count"),
        },
    }
    if route_state:
        result["route_state"] = route_state
        result["cross_checked_sources"] = [PNR_REC]
        result["netlist_or_layout_identity"]["input_synthesized_netlist_path"] = None
        result["figures"] = [f for f in result["figures"] if f["area_type"] != "synthesized_stdcell_area"]
        del result["pnr_power_and_electrical_context"]["synth_instance_count"]
    return result


def extract_delay_chain(root: Path) -> dict:
    rep = load_json(root, DELAY_REPORT)
    corners_decl = load_json(root, DELAY_CORNERS)
    prov_hash = ((rep.get("provenance") or {}).get("input") or {}).get("content_hash")
    actual_sp = sha256_file(root / DELAY_NETLIST)
    if prov_hash != actual_sp:
        raise CharacterizationError(
            f"{DELAY_NETLIST} digest {actual_sp} disagrees with {DELAY_REPORT} provenance {prov_hash}"
        )
    corners = rep.get("corners") or []
    corner_ids = {c["corner_id"] for c in corners if c.get("corner_id")}
    if len(corners) != delay_chain.N_CORNERS or len(corner_ids) != len(corners):
        raise CharacterizationError(
            f"{DELAY_REPORT} must contain {delay_chain.N_CORNERS} distinct corners"
        )
    supply = corners_decl.get("supply_v") or {}
    declared = {
        (proc, temp, vdd, vrwds)
        for proc in corners_decl.get("process") or []
        for temp in corners_decl.get("temperature_c") or []
        for vdd, vrwds in zip(supply.get("vdd") or [], supply.get("vrwds") or [])
    }
    observed = [
        (
            c.get("process"),
            c.get("temperature_c"),
            (c.get("supply_v") or {}).get("vdd"),
            (c.get("supply_v") or {}).get("vrwds"),
        )
        for c in corners
    ]
    if len(set(observed)) != len(observed) or set(observed) != declared:
        raise CharacterizationError(
            f"{DELAY_REPORT} corner conditions disagree with {DELAY_CORNERS}: "
            f"unexpected {sorted(set(observed) - declared, key=str)}, "
            f"missing {sorted(declared - set(observed), key=str)}"
        )
    derived = delay_chain.derive(rep)
    nonmonotonic_corners = [
        c["corner_id"] for c in derived["rows"]
        if c["monotonic_rise"] is False or c["monotonic_fall"] is False
    ]
    taps = []
    # Match the precision of delay_chain.py's summary.csv.
    for row in derived["summary"]:
        tap = {"tap": row["tap"], "cells": row["cells"], "units": "ns"}
        for edge in ("rise", "fall"):
            for statistic in ("min_ns", "max_ns", "minmax_ratio"):
                value = row[f"{edge}_{statistic}"]
                name = "max_over_min" if statistic == "minmax_ratio" else statistic
                tap[f"{edge}_{name}"] = round(value, 4) if value is not None else None
        taps.append(tap)
    return {
        "source_path": DELAY_REPORT,
        "source_sha256": sha256_file(root / DELAY_REPORT),
        "source_entry": "corners",
        "source_fields": ["corner_id", "status", "measurements"],
        "corners_matrix_path": DELAY_CORNERS,
        "scope": "controller_delay_chain_schematic_only",
        "parasitics": "none (schematic-level MOSFET subckts only; post-layout klt pex not yet run)",
        "netlist_or_layout_identity": {
            "spice_netlist_path": DELAY_NETLIST,
            "spice_netlist_sha256": prov_hash,
        },
        "condition_or_corner": {
            "process": corners_decl.get("process"),
            "temperature_c": corners_decl.get("temperature_c"),
            "supply_v": corners_decl.get("supply_v"),
            "corner_count": rep.get("corner_count"),
            "passed": rep.get("passed"),
            "failed": rep.get("failed"),
            "status": rep.get("status"),
        },
        "monotonicity": {
            "monotonic_corners": derived["n_corners"] - derived["n_failed"] - len(nonmonotonic_corners),
            "total_corners": derived["n_corners"],
            "measurement_failed_corners": derived["n_failed"],
            "nonmonotonic_corner_ids": nonmonotonic_corners,
        },
        "taps": taps,
    }


def parse_opensta_pad_log(root: Path, rel: str) -> dict:
    p = root / rel
    if not p.is_file():
        raise CharacterizationError(f"missing pad OpenSTA log: {rel}")
    arcs = {"out_to_pad_rise_ns": None, "out_to_pad_fall_ns": None, "pad_to_in_rise_ns": None, "pad_to_in_fall_ns": None}
    arc_re = re.compile(r"^\s*[\d.]+\s+[\d.]+\s+([\d.]+)\s+[\d.]+\s+([v^])\s+(u_opad/PAD|u_ipad/IN)\b")
    for line in p.read_text(encoding="utf-8").splitlines():
        m = arc_re.match(line)
        if not m:
            continue
        delay = float(m.group(1))
        edge = m.group(2)
        pin = m.group(3)
        if pin == "u_opad/PAD":
            key = "out_to_pad_rise_ns" if edge == "^" else "out_to_pad_fall_ns"
        else:
            key = "pad_to_in_rise_ns" if edge == "^" else "pad_to_in_fall_ns"
        arcs[key] = delay
    missing = [k for k, v in arcs.items() if v is None]
    if missing:
        raise CharacterizationError(f"failed to parse {missing} from {rel}")
    return arcs


def extract_pad_wrapper(root: Path) -> dict:
    pad_net_sha = sha256_file(root / PAD_NETLIST)
    inv_path = root / PAD_INVENTORY
    if not inv_path.is_file():
        raise CharacterizationError(f"missing pad liberty inventory: {PAD_INVENTORY}")

    top_gpiov2 = []
    with inv_path.open("r", encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            if row.get("cell") == "top_gpiov2":
                vddio = parse_vddio(row["vddio"])
                in_win = IO_VMIN_V <= vddio <= IO_VMAX_V
                top_gpiov2.append(
                    {
                        "corner_suffix": row["corner_suffix"],
                        "core_proc": row["core_proc"],
                        "io_proc": row["io_proc"],
                        "temp": row["temp"],
                        "vddio_v": vddio,
                        "in_decision_0002_window": in_win,
                    }
                )

    in_win_pad = [c for c in top_gpiov2 if c["in_decision_0002_window"]]
    fast_in_win_pad = [c for c in in_win_pad if c["io_proc"] == "ff" or c["core_proc"] == "ff"]

    opensta_runs = []
    for log_rel, core_corner, pad_lib, load_pf, in_win in PAD_OPENSTA_RUNS:
        arcs = parse_opensta_pad_log(root, log_rel)
        named_libs = set(
            re.findall(r"sky130_fd_io__top_gpiov2_([A-Za-z0-9_]+)\.lib", (root / log_rel).read_text(encoding="utf-8"))
        )
        if named_libs != {pad_lib}:
            raise CharacterizationError(
                f"{log_rel} names pad Liberty {sorted(named_libs)}, expected {pad_lib!r}"
            )
        opensta_runs.append(
            {
                "source_path": log_rel,
                "source_sha256": sha256_file(root / log_rel),
                "core_corner": core_corner,
                "pad_liberty_corner": pad_lib,
                "in_decision_0002_window": in_win,
                "load": {"value": load_pf, "unit": "pF"},
                "arcs": {
                    "out_to_pad_rise": {"value": arcs["out_to_pad_rise_ns"], "unit": "ns"},
                    "out_to_pad_fall": {"value": arcs["out_to_pad_fall_ns"], "unit": "ns"},
                    "pad_to_in_rise": {"value": arcs["pad_to_in_rise_ns"], "unit": "ns"},
                    "pad_to_in_fall": {"value": arcs["pad_to_in_fall_ns"], "unit": "ns"},
                },
                "caveat": (
                    None
                    if in_win
                    else "OUT-OF-WINDOW comparison (5.50 V pad liberty outside decision 0002's 2.97-3.63 V window); not an in-window fast/min bound"
                ),
            }
        )

    probe = load_json(root, PAD_KLT_PROBE)
    probe_hash = ((probe.get("provenance") or {}).get("input") or {}).get("content_hash")
    if probe_hash != pad_net_sha:
        raise CharacterizationError(
            f"{PAD_NETLIST} digest {pad_net_sha} disagrees with {PAD_KLT_PROBE} provenance {probe_hash}"
        )
    probe_corners = [
        {
            "corner": c.get("corner"),
            "source_entry": f"corners[{i}]",
            "timing_status": c.get("timing_status"),
            "worst_setup_slack_ns": c.get("worst_slack_ns"),
            "worst_hold_slack_ns": c.get("worst_hold_slack_ns"),
            "fmax_mhz": c.get("fmax_mhz"),
            "estimated_power_mw": c.get("estimated_power_mw"),
            "power_basis": c.get("power_basis"),
        }
        for i, c in enumerate(probe.get("corners") or [])
    ]

    return {
        "scope": "pad_wrapper_experiment_only",
        "distinct_from_controller_only": True,
        "record_path": PAD_RECORD,
        "pad_cell": "sky130_fd_io__top_gpiov2",
        "netlist_or_layout_identity": {
            "verilog_path": PAD_NETLIST,
            "verilog_sha256": pad_net_sha,
            "note": "Synthetic two-flop + two-pad wrapper (not the hyperram_ctrl controller netlist)",
        },
        "clock_assumption": {
            "clock_mode": "ideal",
            "port": "clk",
            "period_ns": 20.0,
            "wire_parasitics": "none (netlist-only)",
        },
        "liberty_corner_coverage": {
            "inventory_path": PAD_INVENTORY,
            "inventory_sha256": sha256_file(root / PAD_INVENTORY),
            "decision_0002_vddio_window_v": [IO_VMIN_V, IO_VMAX_V],
            "top_gpiov2_total_corners": len(top_gpiov2),
            "in_window_corner_count": len(in_win_pad),
            "in_window_corners": [c["corner_suffix"] for c in in_win_pad],
            "fast_in_window_corner_count": len(fast_in_win_pad),
            "coverage_gap": (
                "No fast-corner sky130_fd_io__top_gpiov2 Liberty exists inside decision 0002's "
                "2.97-3.63 V window in the recorded inventory."
                if not fast_in_win_pad else None
            ),
        },
        "opensta_runs": opensta_runs,
        "klt_0_9_2_probe": {
            "source_path": PAD_KLT_PROBE,
            "source_sha256": sha256_file(root / PAD_KLT_PROBE),
            "clock_mode": probe.get("clock_mode"),
            "clock_targets": probe.get("clock_targets"),
            "corners": probe_corners,
            "note": "Probe confirms klt 0.9.2 honours macros[], but maps default fast corner to out-of-window 5.50 V pad liberty.",
        },
    }


def extract_layout_signoff(root: Path) -> dict:
    drc = load_json(root, DRC_REC)
    lvs = load_json(root, LVS_REC)
    lvs_ext = load_json(root, LVS_EXTRACT_REC)
    erc = load_json(root, ERC_REC)

    gds_sha = sha256_file(root / ROUTED_GDS)
    spice_sha = sha256_file(root / LVS_SPICE)

    drc_in = ((drc.get("provenance") or {}).get("input") or {}).get("content_hash")
    erc_in = ((erc.get("provenance") or {}).get("input") or {}).get("content_hash")
    ext_in = ((lvs_ext.get("provenance") or {}).get("input") or {}).get("content_hash")
    lvs_in = ((lvs.get("provenance") or {}).get("input") or {}).get("content_hash")

    if drc_in != gds_sha:
        raise CharacterizationError(f"{ROUTED_GDS} digest {gds_sha} disagrees with {DRC_REC} provenance {drc_in}")
    if erc_in != gds_sha:
        raise CharacterizationError(f"{ROUTED_GDS} digest {gds_sha} disagrees with {ERC_REC} provenance {erc_in}")
    if ext_in != gds_sha:
        raise CharacterizationError(f"{ROUTED_GDS} digest {gds_sha} disagrees with {LVS_EXTRACT_REC} provenance {ext_in}")
    if lvs_ext.get("netlist_sha256") != spice_sha.removeprefix("sha256:"):
        raise CharacterizationError(f"{LVS_SPICE} digest {spice_sha} disagrees with {LVS_EXTRACT_REC} netlist_sha256")
    if lvs_in != spice_sha:
        raise CharacterizationError(f"{LVS_SPICE} digest {spice_sha} disagrees with {LVS_REC} provenance {lvs_in}")

    return {
        "scope": "controller_core_only_routed",
        "drc": {
            "source_path": DRC_REC,
            "status": drc.get("status"),
            "violation_count": drc.get("violation_count"),
            "deck": (drc.get("provenance") or {}).get("deck"),
            "gds_path": ROUTED_GDS,
            "gds_sha256": drc_in,
            "coverage_gaps": {
                "layers_in_stream_without_rules": (drc.get("coverage") or {}).get("layers_in_stream_without_rules"),
                "rules_skipped_count": len((drc.get("coverage") or {}).get("rules_skipped") or []),
                "deck_scope": (drc.get("coverage") or {}).get("deck_scope"),
            },
        },
        "lvs": {
            "source_path": LVS_REC,
            "status": lvs.get("status"),
            "power_connectivity_status": (lvs.get("power_connectivity") or {}).get("status"),
            "engine": lvs.get("engine"),
            "extracted_spice_path": LVS_SPICE,
            "extracted_spice_sha256": lvs_in,
            "reference_verilog_path": (lvs.get("reference") or {}).get("path"),
            "gds_binding_source": LVS_EXTRACT_REC,
            "gds_binding_fields": ["provenance.input.content_hash", "netlist_sha256"],
            "gds_sha256": ext_in,
        },
        "erc": {
            "source_path": ERC_REC,
            "erc_status": erc.get("erc_status"),
            "erc_finding_count": erc.get("erc_finding_count"),
            "antenna_status": erc.get("status"),
            "gds_path": ROUTED_GDS,
            "gds_sha256": erc_in,
        },
    }


def extract_ck_trace(root: Path) -> dict:
    p = root / CK_TRACE_NOTE
    if not p.is_file():
        raise CharacterizationError(f"missing CK trace record: {CK_TRACE_NOTE}")
    txt = p.read_text(encoding="utf-8")
    m_rise = re.search(r"\*\*([\d.]+)\s+ns rise\*\*", txt)
    m_fall = re.search(r"\*\*/\s*([\d.]+)\s+ns fall\*\*", txt)
    m_duty = re.search(r"\*\*high\s+([\d.]+)\s*/\s*low\s+([\d.]+)\*\*", txt)
    m_margin = re.search(r"smallest margin\s+([\d.]+)\s+ns", txt)
    if not (m_rise and m_fall and m_duty and m_margin):
        raise CharacterizationError(f"failed to parse CK trace metrics from {CK_TRACE_NOTE}")
    return {
        "source_path": CK_TRACE_NOTE,
        "source_sha256": sha256_file(p),
        "gclk_to_ck_rise_ns": float(m_rise.group(1)),
        "gclk_to_ck_fall_ns": float(m_fall.group(1)),
        "ck_high_width_ns": float(m_duty.group(1)),
        "ck_low_width_ns": float(m_duty.group(2)),
        "min_observed_ca_margin_ns": float(m_margin.group(1)),
    }


def parse_compared_commit(spec_text: str, spec_rel: str, prose: str) -> str:
    m = re.search(prose, spec_text)
    if not m:
        raise CharacterizationError(
            f"cannot parse the sibling compared commit from {spec_rel}: no text matches {prose!r}"
        )
    return m.group(1)


GAP_FILING_SECTION_RE = r"^##\s+Gap filings?\s*$(.*?)(?=^##\s|\Z)"
CONFLICT_HEADING_RE = r"^###\s+(C\d+)\b"


def spec_gap_filings(spec_text: str, spec_rel: str, sibling_repo: str) -> list:
    section = re.search(GAP_FILING_SECTION_RE, spec_text, re.MULTILINE | re.DOTALL)
    if not section:
        raise CharacterizationError(f"cannot locate the gap filing section (## Gap filing) of {spec_rel}")
    return sorted(set(re.findall(rf"{re.escape(sibling_repo)}#\d+", section.group(1))))


def reconcile_spec_list(listed: list, declared: list, spec_rel: str, field: str, source: str) -> None:
    if sorted(listed) != sorted(declared):
        raise CharacterizationError(
            f"{field} {sorted(listed)} disagree with {source} of {spec_rel}, which declares {sorted(declared)}"
        )


def extract_interface_comparisons(root: Path) -> dict:
    clk_txt = (root / CLOCK_IF_PATH).read_text(encoding="utf-8")
    pad_txt = (root / PAD_IF_PATH).read_text(encoding="utf-8")
    clk_commit = parse_compared_commit(clk_txt, CLOCK_IF_PATH, r"2AMLogic/sky130-pll` commit\s+`([0-9a-f]{40})`")
    pad_commit = parse_compared_commit(pad_txt, PAD_IF_PATH, r"2AMLogic/sky130-io-ring` at commit\s+`([0-9a-f]{40})`")
    clock_gaps = ["2AMLogic/sky130-pll#332", "2AMLogic/sky130-pll#232"]
    pad_gaps = ["2AMLogic/sky130-io-ring#7"]
    pad_conflicts = ["C1 (slew rate vs GE.3)", "C2 (3.3 V +10% = 3.63 V vs device 3.60 V max)"]
    for gaps, spec_text, spec_rel, sibling_repo in (
        (clock_gaps, clk_txt, CLOCK_IF_PATH, "2AMLogic/sky130-pll"),
        (pad_gaps, pad_txt, PAD_IF_PATH, "2AMLogic/sky130-io-ring"),
    ):
        reconcile_spec_list(
            gaps, spec_gap_filings(spec_text, spec_rel, sibling_repo), spec_rel, "open_gaps", "the gap filing section"
        )
    reconcile_spec_list(
        [conflict.split(" ", 1)[0] for conflict in pad_conflicts],
        re.findall(CONFLICT_HEADING_RE, pad_txt, re.MULTILINE),
        PAD_IF_PATH,
        "open_conflicts",
        "the conflict headings",
    )
    return {
        "clock_interface": {
            "source_path": CLOCK_IF_PATH,
            "source_sha256": sha256_file(root / CLOCK_IF_PATH),
            "sibling_repo": "2AMLogic/sky130-pll",
            "compared_commit": clk_commit,
            "open_gaps": clock_gaps,
            "status": "draft_with_open_gaps",
        },
        "pad_interface": {
            "source_path": PAD_IF_PATH,
            "source_sha256": sha256_file(root / PAD_IF_PATH),
            "sibling_repo": "2AMLogic/sky130-io-ring",
            "compared_commit": pad_commit,
            "open_gaps": pad_gaps,
            "open_conflicts": pad_conflicts,
            "status": "draft_with_open_gaps_and_conflicts",
        },
    }


def sta_summary_evidence(kind: str, sta: dict) -> dict:
    return {
        "kind": kind,
        "scope": sta["scope"],
        "source_path": sta["source_path"],
        "source_entry": "corners",
        "source_fields": [
            "corner",
            "fmax_mhz",
            "estimated_power_mw",
            "power_basis",
            "worst_slack_ns",
            "worst_hold_slack_ns",
            "electrical_checks",
            "constraint_completeness.unconstrained_endpoints.count",
        ],
        "condition_or_corner": [c["corner"] for c in sta["corners"] if c["in_decision_0004_window"]],
        "clock_assumption": sta["clock_assumption"],
        "netlist_or_layout_identity": sta["netlist_or_layout_identity"],
        "values": sta["in_window_summary"],
    }


def pad_coverage_evidence(pad: dict) -> dict:
    return {
        "kind": "pad_liberty_inventory",
        "scope": pad["scope"],
        "source_path": PAD_INVENTORY,
        "source_entry": "rows where cell == top_gpiov2",
        "condition_or_corner": pad["liberty_corner_coverage"]["decision_0002_vddio_window_v"],
        "clock_assumption": None,
        "netlist_or_layout_identity": pad["netlist_or_layout_identity"],
        "values": pad["liberty_corner_coverage"],
    }


def pad_arc_evidence(pad: dict, run: dict, pin: str, arc: str) -> dict:
    return {
        "kind": "pad_wrapper_sta",
        "scope": pad["scope"],
        "source_path": run["source_path"],
        "source_entry": f"rise/fall incremental delays at {pin}",
        "condition_or_corner": {
            "core_corner": run["core_corner"],
            "pad_liberty_corner": run["pad_liberty_corner"],
            "load": run["load"],
        },
        "clock_assumption": pad["clock_assumption"],
        "netlist_or_layout_identity": pad["netlist_or_layout_identity"],
        "values": {edge: run["arcs"][f"{arc}_{edge}"] for edge in ("rise", "fall")},
    }


def build_spec_row_entries(
    spec_rows: list,
    row_to_tests: dict,
    sta_rel: dict,
    sta_async: dict,
    sta_pre: dict,
    area: dict,
    sdf_fv: dict,
    gl_fv: dict,
    delay: dict,
    pad: dict,
    signoff_layout: dict,
    interfaces: dict,
    ck_trace: dict,
) -> list:
    sdf_by_name = sdf_fv["_by_name"]
    gl_by_name = gl_fv["_by_name"]
    annotation_partial = sdf_fv["annotation"]["partial"]
    annotation_note = "partial SDF annotation; " if annotation_partial else ""
    pad_liberty_gap = pad["liberty_corner_coverage"]["coverage_gap"]
    pad_tt_10pf = next(
        r for r in pad["opensta_runs"] if r["core_corner"] == "tt_025C_1v80" and r["load"]["value"] == 10.0
    )
    pad_ss_10pf = next(
        r for r in pad["opensta_runs"] if r["core_corner"] == "ss_100C_1v60" and r["load"]["value"] == 10.0
    )

    out = []
    for row in spec_rows:
        rid = row["row_id"]
        ctrl_ev = []
        pad_ev = []
        unresolved = ["spec/target-spec.md is DRAFT and unratified (#2)"]
        verdict = "unresolved"
        verdict_basis = ""

        if rid in row_to_tests:
            mod_info = row_to_tests[rid]
            t_names = mod_info["tests"]
            # Only a declared-stale route can lack a test (checked by the caller).
            sdf_entries = [sdf_by_name[n] for n in t_names if n in sdf_by_name]
            sdf_not_run = [n for n in t_names if n not in sdf_by_name]
            gl_entries = [gl_by_name[n] for n in t_names]
            sdf_skipped = [e for e in sdf_entries if functional_status_bucket(e["status"]) == "skipped"]
            sdf_failed = [e for e in sdf_entries if functional_status_bucket(e["status"]) == "failed"]
            sdf_passed = [e for e in sdf_entries if functional_status_bucket(e["status"]) == "passed"]
            gl_skipped = [e for e in gl_entries if functional_status_bucket(e["status"]) == "skipped"]
            gl_failed = [e for e in gl_entries if functional_status_bucket(e["status"]) == "failed"]
            gl_passed = [e for e in gl_entries if functional_status_bucket(e["status"]) == "passed"]

            ctrl_ev.append(
                {
                    "kind": "functional_post_route_sdf",
                    "scope": sdf_fv["scope"],
                    "source_path": sdf_fv["source_path"],
                    "source_entry": "tests",
                    "checksum_companion_path": sdf_fv["checksum_companion_path"],
                    "report_sha256": sdf_fv["report_sha256"],
                    "bench_module": mod_info["module"],
                    "condition_or_corner": sdf_fv["condition"]["corner"],
                    "clock_assumption": sdf_fv["condition"]["clock_assumption"],
                    "ck_sampling_offset": sdf_fv["condition"]["ck_sampling_offset"],
                    "netlist_or_layout_identity": sdf_fv["netlist_or_layout_identity"],
                    "annotation": {
                        "annotated": sdf_fv["annotation"]["annotated"],
                        "partial": sdf_fv["annotation"]["partial"],
                    },
                    "offline_freshness_check": sdf_fv["offline_freshness_check"]["status"],
                    "values": {
                        "passed_count": len(sdf_passed),
                        "failed_count": len(sdf_failed),
                        "skipped_count": len(sdf_skipped),
                        "test_count": len(sdf_entries),
                        "units": "tests",
                    },
                    "tests": sdf_entries,
                }
            )
            ctrl_ev.append(
                {
                    "kind": "functional_pre_layout_gl_zero_delay",
                    "scope": gl_fv["scope"],
                    "source_path": gl_fv["source_path"],
                    "source_entry": "tests",
                    "report_sha256": gl_fv["report_sha256"],
                    "bench_module": mod_info["module"],
                    "condition_or_corner": gl_fv["condition"]["corner"],
                    "clock_assumption": gl_fv["condition"]["clock_assumption"],
                    "ck_sampling_offset": gl_fv["condition"]["ck_sampling_offset"],
                    "netlist_or_layout_identity": gl_fv["netlist_or_layout_identity"],
                    "values": {
                        "passed_count": len(gl_passed),
                        "failed_count": len(gl_failed),
                        "skipped_count": len(gl_skipped),
                        "test_count": len(gl_entries),
                        "units": "tests",
                    },
                    "tests": gl_entries,
                }
            )

            skip_note = (
                f"; skipped: {len(sdf_skipped)} post-route SDF, {len(gl_skipped)} zero-delay GL"
                if sdf_skipped or gl_skipped else ""
            )
            if sdf_failed:
                verdict = "fail"
                verdict_basis = (
                    f"Post-route SDF functional check fails {len(sdf_failed)}/{len(sdf_entries)} tests "
                    f"at {sdf_fv['condition']['corner']} ({annotation_note}separate pre-layout "
                    f"zero-delay GL passes {len(gl_passed)}/{len(gl_entries)} with placeholder model params{skip_note})."
                )
                unresolved.append(
                    f"post-route SDF functional failures ({len(sdf_failed)}/{len(sdf_entries)} failed in {SDF_REPORT})"
                )
            else:
                verdict = "unresolved"
                verdict_basis = (
                    f"Post-route SDF passes {len(sdf_passed)}/{len(sdf_entries)} at {sdf_fv['condition']['corner']} "
                    f"({annotation_note}placeholder model parameters; unratified #2{skip_note})."
                )
            if sdf_skipped or gl_skipped:
                unresolved.append(
                    f"skipped tests carry no evidence ({len(sdf_skipped)} post-route SDF, "
                    f"{len(gl_skipped)} zero-delay GL of {len(sdf_entries)})"
                )
            if not sdf_passed and not sdf_failed:
                verdict_basis = (
                    f"No post-route SDF test executed ({len(sdf_skipped)}/{len(sdf_entries)} skipped); "
                    f"no functional evidence for this row."
                )
            if annotation_partial:
                unresolved.append("SDF annotation is partial; see the functional report's environment.sdf")
            unresolved.append("device model uses PLACEHOLDER timing parameters pending #2")
            if sdf_not_run:
                unresolved.append(
                    f"not run post-route SDF (added after the stale route, see {STALE_MARKER}): "
                    + ", ".join(sdf_not_run)
                )

            if rid == "4":
                ctrl_ev.append(sta_summary_evidence("sta_postroute_related", sta_rel))
                unresolved.append("STA at 25/50 MHz with settled clk/hb_rwds_i relationship (#2 C4, #184, #185)")
            elif rid == "8":
                unresolved.append("pad power-up sequencing gap SUP.6 before VDD rises (spec/pad-interface.md)")
            elif rid == "9":
                unresolved.append("open gap C3: tCSM not published for +125 C Extended range (#2)")
            elif rid == "10":
                unresolved.append("hb_rwds_i -> u_fsm hold violation in related-clocks post-route STA (#185)")

        elif rid == "1":
            ctrl_ev.extend(
                [
                    sta_summary_evidence("sta_postroute_related", sta_rel),
                    sta_summary_evidence("sta_postroute_async", sta_async),
                    sta_summary_evidence("sta_prelayout", sta_pre),
                ]
            )
            pad_ev.append(pad_coverage_evidence(pad))
            verdict_basis = (
                "Controller-only post-route STA provides extrapolated Fmax and in-window timing "
                "and electrical results. Clock, I/O and pad constraints still require closure."
            )
            unresolved.extend(
                [
                    "cross-domain setup violation #184 and hold violation #185 under related-clocks STA",
                    "routed electrical violations (max_transition, max_capacitance, antenna) #173",
                    "unsettled clk/hb_rwds_i clock-group relationship (#2 C4)",
                    "post-route STA source-to-netlist binding unresolved",
                    "SPICE pad timing across PVT (2AMLogic/sky130-io-ring#7)",
                    f"clock source band unratified ({interfaces['clock_interface']['source_path']}, 2AMLogic/sky130-pll#332)",
                ]
            )
            if pad_liberty_gap:
                unresolved.append(f"{pad_liberty_gap} See {PAD_INVENTORY}.")

        elif rid == "1a":
            ctrl_ev.append(
                {
                    "kind": "ck_trace_observation",
                    "scope": "controller_core_only_routed",
                    "source_path": CK_TRACE_NOTE,
                    "source_entry": "What the annotated pins do (typ corner only)",
                    "condition_or_corner": "tt_025C_1v80 (typ SDF, single corner)",
                    "clock_assumption": "20.0 ns core period, cfg_ck_tap=3",
                    "netlist_or_layout_identity": sdf_fv["netlist_or_layout_identity"],
                    "values": {
                        "ck_high_width_ns": ck_trace["ck_high_width_ns"],
                        "ck_low_width_ns": ck_trace["ck_low_width_ns"],
                        "gclk_to_ck_rise_ns": ck_trace["gclk_to_ck_rise_ns"],
                        "gclk_to_ck_fall_ns": ck_trace["gclk_to_ck_fall_ns"],
                        "units": "ns",
                    },
                }
            )
            pad_ev.append(
                {
                    "kind": "pad_interface_review",
                    "scope": "interface_comparison",
                    "source_path": PAD_IF_PATH,
                    "source_entry": "Requirements table: CK output",
                    "condition_or_corner": "n/a",
                    "clock_assumption": None,
                    "netlist_or_layout_identity": None,
                    "values": {"sibling_repo": interfaces["pad_interface"]["sibling_repo"], "compared_commit": interfaces["pad_interface"]["compared_commit"]},
                }
            )
            verdict_basis = (
                "The routed pin trace records single-ended hb_ck pulse widths at the typical corner. "
                "The pad requirements and PVT pulse-width margins remain unratified."
            )
            unresolved.extend(
                [
                    "ratified pad cell list from 2AMLogic/sky130-io-ring",
                    "CK duty cycle interpretation and PVT margin (#2)",
                ]
            )

        elif rid == "2":
            pad_ev.append(pad_coverage_evidence(pad))
            verdict_basis = "Decision 0002 selects 3.3 V-class I/O. Conflict C2 remains open."
            unresolved.append(
                "conflict C2: 3.3 V +/-10% (3.63 V) exceeds device 3.60 V VCCQ max (spec/pad-interface.md, #2)"
            )
            if pad_liberty_gap:
                unresolved.append(f"{pad_liberty_gap} See {PAD_INVENTORY}.")

        elif rid == "11":
            monotonicity = delay["monotonicity"]
            ctrl_ev.extend(
                [
                    {
                        "kind": "delay_chain_ngspice_schematic",
                        "scope": delay["scope"],
                        "source_path": delay["source_path"],
                        "source_entry": delay["source_entry"],
                        "source_fields": delay["source_fields"],
                        "condition_or_corner": delay["condition_or_corner"],
                        "clock_assumption": "full-rail pulse stimulus, static tap_sel, no wire/layout parasitics",
                        "netlist_or_layout_identity": delay["netlist_or_layout_identity"],
                        "values": {
                            **monotonicity,
                            "tap7_rise_range_ns": [delay["taps"][7]["rise_min_ns"], delay["taps"][7]["rise_max_ns"]],
                            "tap7_fall_range_ns": [delay["taps"][7]["fall_min_ns"], delay["taps"][7]["fall_max_ns"]],
                            "tap_delay_unit": "ns",
                        },
                    },
                    sta_summary_evidence("sta_postroute_related", sta_rel),
                ]
            )
            pad_ev.extend(
                pad_arc_evidence(pad, run, "u_ipad/IN", "pad_to_in")
                for run in (pad_tt_10pf, pad_ss_10pf)
            )
            if monotonicity["nonmonotonic_corner_ids"]:
                verdict = "fail"
            verdict_basis = (
                f"Strictly increasing rise and fall delays were measured in "
                f"{monotonicity['monotonic_corners']}/{monotonicity['total_corners']} schematic corners. "
                f"Incomplete measurements: {monotonicity['measurement_failed_corners']} corners. "
                "Post-layout PEX, pad SPICE spread, DQ-vs-RWDS STA constraints "
                "(klayout-tools#7399) and cross-domain closure (#184/#185) remain outstanding."
            )
            unresolved.extend(
                [
                    "post-layout parasitic extraction (klt pex) of hr_tap_delay",
                    "DQ-vs-RWDS input-delay STA constraint unsupported in klt 0.9.2 (klayout-tools#7399)",
                    "pad input delay spread and RWDS-vs-DQ pad matching e_pad (2AMLogic/sky130-io-ring#7)",
                    "cross-domain timing findings #184 and #185",
                ]
            )

        elif rid == "12":
            ctrl_ev.append(
                {
                    "kind": "delay_chain_ngspice_schematic",
                    "scope": delay["scope"],
                    "source_path": delay["source_path"],
                    "source_entry": delay["source_entry"],
                    "source_fields": delay["source_fields"],
                    "condition_or_corner": delay["condition_or_corner"],
                    "clock_assumption": "no wire/layout parasitics, no pads",
                    "netlist_or_layout_identity": delay["netlist_or_layout_identity"],
                    "values": {
                        "tap7_rise_max_over_min": delay["taps"][7]["rise_max_over_min"],
                        "tap7_fall_max_over_min": delay["taps"][7]["fall_max_over_min"],
                        "units": "ratio",
                    },
                }
            )
            pad_ev.append(pad_coverage_evidence(pad))
            verdict_basis = "End-to-end read-capture setup/hold margin at the capturing flop is unmeasured; requires pad SPICE min/max + matching spread, delay-chain PEX, and DQ-vs-RWDS STA."
            unresolved.extend(
                [
                    "end-to-end SPICE pad + post-layout delay-chain sweep",
                    "fast-corner in-window pad characterization and pad-to-pad matching e_pad (2AMLogic/sky130-io-ring#7)",
                    "ratification of proposed >= 20% half-period margin (#2)",
                ]
            )

        elif rid == "14":
            ctrl_ev.append(
                {
                    "kind": "ck_trace_observation",
                    "scope": "controller_core_only_routed",
                    "source_path": CK_TRACE_NOTE,
                    "source_entry": "What the annotated pins do (typ corner only)",
                    "condition_or_corner": "tt_025C_1v80 typ SDF (single corner)",
                    "clock_assumption": "20.0 ns core period, cfg_ck_tap=3",
                    "netlist_or_layout_identity": sdf_fv["netlist_or_layout_identity"],
                    "values": {
                        "min_observed_ca_margin_ns": ck_trace["min_observed_ca_margin_ns"],
                        "gclk_to_ck_rise_ns": ck_trace["gclk_to_ck_rise_ns"],
                        "gclk_to_ck_fall_ns": ck_trace["gclk_to_ck_fall_ns"],
                        "units": "ns",
                    },
                }
            )
            pad_ev.extend(
                pad_arc_evidence(pad, run, "u_opad/PAD", "out_to_pad")
                for run in (pad_tt_10pf, pad_ss_10pf)
            )
            verdict_basis = "Controller-only CK trace exists at typ only; pad SPICE output/OE timing across PVT is absent, slew conflict C1 is open, and sky130-pll phase ruling #332 is open."
            unresolved.extend(
                [
                    "SPICE pad output and OE timing across PVT (2AMLogic/sky130-io-ring#7)",
                    "conflict C1: pad output slew rate vs device 2 V/ns assumption (spec/pad-interface.md, #2)",
                    "PLL CLK90 phase proposal ruling (2AMLogic/sky130-pll#332)",
                ]
            )

        elif rid == "17":
            route_state = area.get("route_state")
            ctrl_ev.append(
                {
                    "kind": "physical_and_synthesis_area",
                    "scope": area["scope_summary"],
                    "source_path": area["source_path"],
                    "source_fields": [
                        "core_area_um2",
                        "core_area_mm2",
                        "die_area_um2",
                        "utilization_pct",
                        *([] if route_state else ["synth_stdcell_area_um2"]),
                        "within_row17_budget",
                    ],
                    "condition_or_corner": area["condition_or_corner"],
                    "clock_assumption": None,
                    "netlist_or_layout_identity": area["netlist_or_layout_identity"],
                    "values": {
                        "figures": area["figures"],
                        "within_proposed_row17_budget": area["row17_budget_proposal"]["within_proposed_budget"],
                    },
                }
            )
            verdict_basis = (
                "The area record compares the routed controller core to the proposed row 17 budget. "
                "The core excludes the I/O pad ring, and budget ratification is pending (#2)."
            )
            if route_state:
                unresolved.append(
                    f"The routed area is stale ({STALE_MARKER}): it predates the committed netlist; "
                    f"rebuild tracked in {route_state['rebuild_issue']}."
                )
            unresolved.extend(
                [
                    "ratification of the proposed core area budget (#2)",
                    "re-check if layout regenerates for #173/#184/#185 fixes",
                ]
            )

        elif rid == "18":
            tt_rel = next(c for c in sta_rel["corners"] if c["corner"] == "tt_025C_1v80")
            ff_hot_rel = next(c for c in sta_rel["corners"] if c["corner"] == "ff_100C_1v95")
            tt_async = next(c for c in sta_async["corners"] if c["corner"] == "tt_025C_1v80")
            ff_hot_async = next(c for c in sta_async["corners"] if c["corner"] == "ff_100C_1v95")
            ctrl_ev.extend(
                [
                    {
                        "kind": "sta_postroute_related_power",
                        "scope": sta_rel["scope"],
                        "source_path": sta_rel["source_path"],
                        "source_entry": "corners",
                        "source_fields": ["corner", "estimated_power_mw", "power_basis"],
                        "condition_or_corner": [tt_rel["corner"], ff_hot_rel["corner"]],
                        "clock_assumption": sta_rel["clock_assumption"],
                        "netlist_or_layout_identity": sta_rel["netlist_or_layout_identity"],
                        "values": {
                            "tt_025C_1v80": tt_rel["estimated_power"],
                            "ff_100C_1v95": ff_hot_rel["estimated_power"],
                        },
                    },
                    {
                        "kind": "sta_postroute_async_power",
                        "scope": sta_async["scope"],
                        "source_path": sta_async["source_path"],
                        "source_entry": "corners",
                        "source_fields": ["corner", "estimated_power_mw", "power_basis"],
                        "condition_or_corner": [tt_async["corner"], ff_hot_async["corner"]],
                        "clock_assumption": sta_async["clock_assumption"],
                        "netlist_or_layout_identity": sta_async["netlist_or_layout_identity"],
                        "values": {
                            "tt_025C_1v80": tt_async["estimated_power"],
                            "ff_100C_1v95": ff_hot_async["estimated_power"],
                        },
                    },
                    {
                        "kind": "pnr_estimate_only_power",
                        "scope": "controller_core_only_routed",
                        "source_path": PNR_REC,
                        "source_fields": ["estimated_power_mw", "power_basis"],
                        "condition_or_corner": "tt_025C_1v80",
                        "clock_assumption": "single clock clk 20.0 ns (place-and-route estimate_only)",
                        "netlist_or_layout_identity": area["netlist_or_layout_identity"],
                        "values": area["pnr_power_and_electrical_context"]["estimated_power"],
                    },
                ]
            )
            verdict_basis = (
                "Per-corner controller power estimates carry their reported power basis. "
                "Power budget ratification (#2) and pad/ngspice power measurements remain outstanding."
            )
            unresolved.extend(
                [
                    "ratified power budget decision record (#2)",
                    "power characterization using workload switching activity (VCD/SAIF)",
                    "I/O pad switching power and ngspice power characterization",
                ]
            )

        elif rid == "19":
            ctrl_ev.extend(
                [
                    sta_summary_evidence("sta_postroute_related", sta_rel),
                    sta_summary_evidence("sta_postroute_async", sta_async),
                ]
            )
            pad_ev.append(pad_coverage_evidence(pad))
            verdict_basis = (
                "Controller-only STA reports constraint completeness and timing under both clock "
                "relationships. An integrated controller-to-pad timing model is still needed for "
                "pin-level setup and hold closure."
            )
            unresolved.extend(
                [
                    "core-to-pad seam timing model combining controller and pads across all PVT corners",
                    "pad SPICE characterization (delay spread, e_pad, OE, slew; 2AMLogic/sky130-io-ring#7)",
                    "cross-domain timing closure (#184, #185) and electrical repair (#173)",
                ]
            )

        elif rid == "20":
            drc = signoff_layout["drc"]
            lvs = signoff_layout["lvs"]
            erc = signoff_layout["erc"]
            ctrl_ev.extend(
                {
                    "kind": kind,
                    "scope": signoff_layout["scope"],
                    "source_path": source,
                    "source_fields": list(values),
                    "condition_or_corner": "n/a (physical geometry)",
                    "clock_assumption": None,
                    "netlist_or_layout_identity": identity,
                    "values": values,
                }
                for kind, source, identity, values in [
                    (
                        "layout_drc",
                        drc["source_path"],
                        {"gds_path": drc["gds_path"], "gds_sha256": drc["gds_sha256"]},
                        {"status": drc["status"], "violation_count": drc["violation_count"]},
                    ),
                    (
                        "layout_lvs",
                        lvs["source_path"],
                        {
                            "gds_path": ROUTED_GDS,
                            "gds_sha256": lvs["gds_sha256"],
                            "gds_binding_source": lvs["gds_binding_source"],
                            "gds_binding_fields": lvs["gds_binding_fields"],
                            "reference_verilog_path": lvs["reference_verilog_path"],
                            "extracted_spice_path": lvs["extracted_spice_path"],
                            "extracted_spice_sha256": lvs["extracted_spice_sha256"],
                        },
                        {"status": lvs["status"], "power_connectivity.status": lvs["power_connectivity_status"]},
                    ),
                    (
                        "layout_erc",
                        erc["source_path"],
                        {"gds_path": erc["gds_path"], "gds_sha256": erc["gds_sha256"]},
                        {"erc_status": erc["erc_status"], "erc_finding_count": erc["erc_finding_count"],
                         "status": erc["antenna_status"]},
                    ),
                ]
            )
            verdict_basis = (
                "The controller-core records report DRC, LVS, supply ERC and antenna results. "
                "Spec ratification and I/O pad ring integration are still pending."
            )
            unresolved.extend(
                [
                    "provisional only until spec ratification (#2)",
                    "routed layout electrical and antenna finding #173",
                    "excludes I/O pad ring integration",
                ]
            )

        out.append(
            {
                "row_id": rid,
                "parameter": row["parameter"],
                "target": row["target"],
                "fallback": row["fallback"],
                "stretch": row["stretch"],
                "proof": row["proof"],
                "declared_corners": row["declared_corners"],
                "spec_ratified": False,
                "verdict": verdict,
                "verdict_basis": verdict_basis,
                "controller_only_evidence": ctrl_ev,
                "pad_wrapper_evidence": pad_ev,
                "unresolved_items": unresolved,
            }
        )
    return out


def derive_characterization(root: Path) -> dict:
    root = Path(root)
    spec_rows = parse_spec_rows(root)
    row_to_tests, cross_row_tests = discover_bench_tests(root)

    manifest = load_json(root, MANIFEST_PATH)
    signoff = load_json(root, SIGNOFF_PATH)
    item8_signoff = next((i for i in signoff.get("items", []) if i.get("id") == 8), None)
    if item8_signoff is None:
        raise CharacterizationError(f"{SIGNOFF_PATH} has no T1 item 8 entry")

    sta_rel = extract_sta_reading(
        root,
        req_rel=STA_PR_REQ,
        rec_rel=STA_PR_REC,
        relationship="related_synchronous",
        scope="controller_core_only_routed",
        expect_def=True,
        manifest=manifest,
    )
    sta_async = extract_sta_reading(
        root,
        req_rel=STA_PR_AREQ,
        rec_rel=STA_PR_AREC,
        relationship="asynchronous_clock_groups",
        scope="controller_core_only_routed",
        expect_def=True,
        manifest=manifest,
    )
    sta_pre = extract_sta_reading(
        root,
        req_rel=STA_PRE_REQ,
        rec_rel=STA_PRE_REC,
        relationship="single_clock_ideal",
        scope="controller_core_only_synthesized",
        expect_def=False,
        manifest=manifest,
    )
    area = extract_area(root)
    sdf_fv = extract_sdf_functional(root)
    gl_fv = extract_gl_functional(root)
    delay = extract_delay_chain(root)
    pad = extract_pad_wrapper(root)
    signoff_layout = extract_layout_signoff(root)
    interfaces = extract_interface_comparisons(root)
    ck_trace = extract_ck_trace(root)

    discovered_names = set()
    for info in row_to_tests.values():
        discovered_names.update(info["tests"])
    for info in cross_row_tests.values():
        discovered_names.update(info["tests"])
    # A declared-stale route's SDF run may predate benches added since; it may
    # not name a test the tree no longer has. Gate level must still match exactly.
    sdf_names = set(sdf_fv["_by_name"])
    sdf_names_ok = sdf_names <= discovered_names if "route_state" in area else sdf_names == discovered_names
    if not sdf_names_ok or discovered_names != set(gl_fv["_by_name"]):
        raise CharacterizationError(
            "discovered verification/ctrl tests disagree with committed SDF/GL functional reports"
        )

    spec_row_entries = build_spec_row_entries(
        spec_rows,
        row_to_tests,
        sta_rel,
        sta_async,
        sta_pre,
        area,
        sdf_fv,
        gl_fv,
        delay,
        pad,
        signoff_layout,
        interfaces,
        ck_trace,
    )

    scoreboard_name = "random_traffic_scoreboard"
    scoreboard_sdf = sdf_fv["_by_name"].get(scoreboard_name)
    scoreboard_gl = gl_fv["_by_name"].get(scoreboard_name)
    if scoreboard_sdf is None or scoreboard_gl is None:
        raise CharacterizationError(f"missing {scoreboard_name} entry in functional reports")

    sdf_public = {k: v for k, v in sdf_fv.items() if not k.startswith("_")}
    gl_public = {k: v for k, v in gl_fv.items() if not k.startswith("_")}

    doc = {
        "schema": "sky130-hyperram-ctrl.characterization/1",
        "block": manifest.get("block"),
        "kind": manifest.get("kind"),
        "spec": {
            "path": SPEC_PATH,
            "sha256": sha256_file(root / SPEC_PATH),
            "status": "draft_unratified",
            "ratification_issue": "#2",
            "row_count": len(spec_row_entries),
        },
        "reproduce": {
            "generate_command": "python3 -I scripts/derive_characterization.py --write",
            "check_command": "python3 -I scripts/derive_characterization.py --check",
            "self_test_command": "python3 -I scripts/derive_characterization.py --self-test",
            "make_targets": ["make characterization", "make characterization-check"],
            "reruns_layout": False,
        },
        "item8_signoff_state": {
            "manifest_path": MANIFEST_PATH,
            "manifest_item8_present": "8" in (manifest.get("evidence") or {}),
            "signoff_record_path": SIGNOFF_PATH,
            "t1_item": 8,
            "status": item8_signoff.get("status"),
            "reason": item8_signoff.get("reason"),
            "citation": item8_signoff.get("citation"),
            "t1_met_count": signoff.get("t1_met_count"),
            "t1_item_count": signoff.get("t1_item_count"),
            "note": "Signoff state intentionally preserved unchanged until passing, ratified evidence supports an item 8 citation.",
        },
        "open_issues": [
            {"id": "#2", "role": "spec_and_corner_ratification", "scope": "target-spec.md, C1-C4, budgets, sourced ModelParams"},
            {"id": "#5", "role": "t1_tracker", "scope": "overall T1 gap tracker (kept open)"},
            {"id": "#173", "role": "routed_electrical_and_antenna", "scope": "max_transition, max_capacitance and antenna violations on routed controller"},
            {"id": "#184", "role": "postroute_setup_violation", "scope": "u_cap -> wb_dat_r setup violation under related clocks"},
            {"id": "#185", "role": "postroute_hold_violation", "scope": "hb_rwds_i -> u_fsm hold violation under related clocks"},
            {"id": "2AMLogic/sky130-io-ring#7", "role": "pad_characterization", "scope": "pad delay min/max spread, e_pad matching, OE timing, slew, sequencing"},
            {"id": "2AMLogic/sky130-pll#332", "role": "clock_phase_interface", "scope": "CLK90 phase proposal ruling"},
            {"id": "2AMLogic/sky130-pll#232", "role": "clock_output_drive", "scope": "clock output buffer and characterization load"},
        ],
        "controller_only": {
            "sta_postroute_related": sta_rel,
            "sta_postroute_async": sta_async,
            "sta_prelayout": sta_pre,
            "area": area,
            "functional_verification": {
                "post_route_sdf": sdf_public,
                "pre_layout_gl_zero_delay": gl_public,
                "cross_row_scoreboard": {
                    "module": "verification/ctrl/test_random_traffic.py",
                    "test_name": scoreboard_name,
                    "post_route_sdf_entry": scoreboard_sdf,
                    "pre_layout_gl_entry": scoreboard_gl,
                },
            },
            "delay_chain_ngspice": delay,
            "layout_signoff": signoff_layout,
        },
        "pad_wrapper_distinct": pad,
        "interface_comparisons": interfaces,
        "spec_rows": spec_row_entries,
        "outstanding_inputs_for_item8": [
            {
                "id": "spec_ratification",
                "owner": "#2",
                "requirement": "Ratify spec/target-spec.md rows, decision 0004 corner set, conflicts C1/C2, gap C3 (tCSM at +125 C), choice C4 (clk/hb_rwds_i clock-group relationship), area/power/margin budgets, and sourced ModelParams.",
            },
            {
                "id": "passing_post_route_sdf",
                "owner": "T1 item 7",
                "requirement": "Demonstrate a passing functional run with complete SDF annotation and ratified ModelParams (reproducer: make post-route-verify).",
            },
            {
                "id": "post_route_timing_and_electrical_closure",
                "owner": "#173, #184, #185",
                "requirement": "Close in-window post-route setup (#184) and hold (#185) timing under the ratified C4 clock relationship, resolve max_transition/max_capacitance/antenna violations (#173), and address SPEF bracket-net annotation loss (klayout-tools#7401).",
            },
            {
                "id": "sta_netlist_and_spef_provenance",
                "owner": "flow / klt",
                "requirement": "Establish unbroken provenance from RTL through synthesized netlist to routed DEF, SPEF and Verilog, including digests for the routed artifacts.",
            },
            {
                "id": "pad_and_seam_characterization",
                "owner": "2AMLogic/sky130-io-ring#7, 2AMLogic/sky130-pll#332",
                "requirement": "Obtain ngspice fast/min and slow/max pad delays across the I/O supply window, pad-to-pad matching e_pad, OE timing, achievable slew rate, power-up sequencing, post-layout klt pex of hr_tap_delay, and DQ-vs-RWDS STA constraint support (klayout-tools#7399).",
            },
            {
                "id": "workload_power_and_budget",
                "owner": "#2 (row 18)",
                "requirement": "Ratify a power budget and collect workload-driven switching power including I/O pads.",
            },
            {
                "id": "item8_attestation_and_manifest_citation",
                "owner": "#5 (T1 item 8)",
                "requirement": "Once every prerequisite above passes against a ratified spec, generate an item 8 attestation (klt signoff --attest 8) or envelope, cite it in manifests/sky130-hyperram-ctrl.json, and regenerate manifests/sky130-hyperram-ctrl.signoff.json.",
            },
        ],
    }
    if "route_state" in area:
        doc["layout_route_state"] = area["route_state"]
    return doc


def render_json(doc: dict) -> bytes:
    return (json.dumps(doc, indent=2) + "\n").encode("utf-8")


def _stage_fixture(src_root: Path, dst_root: Path) -> None:
    copy_paths = [
        SPEC_PATH,
        CLOCK_IF_PATH,
        PAD_IF_PATH,
        MANIFEST_PATH,
        SIGNOFF_PATH,
        ITEM1_EVIDENCE,
        STA_PR_REQ,
        STA_PR_REC,
        STA_PR_AREQ,
        STA_PR_AREC,
        STA_PR_NOTE,
        STA_PRE_REQ,
        STA_PRE_REC,
        STALE_MARKER,
        AREA_REC,
        PNR_REC,
        SYNTH_STAT_REC,
        SYNTH_NETLIST,
        ROUTED_NETLIST,
        ROUTED_DEF,
        ROUTED_SPEF,
        ROUTED_GDS,
        ROUTED_SDF,
        STA_SDF_REC,
        SDF_CHECKSUMS,
        SDF_REPORT,
        SDF_REQ,
        GL_REPORT,
        GL_REQ,
        CK_TRACE_NOTE,
        DELAY_REPORT,
        DELAY_CORNERS,
        DELAY_NETLIST,
        PAD_RECORD,
        PAD_NETLIST,
        PAD_INVENTORY,
        PAD_KLT_PROBE,
        DRC_REC,
        LVS_REC,
        LVS_EXTRACT_REC,
        LVS_SPICE,
        ERC_REC,
        DEFAULT_OUT,
    ] + [entry[0] for entry in PAD_OPENSTA_RUNS]

    if (src_root / ITEM1_EVIDENCE).is_file():
        evidence = load_json(src_root, ITEM1_EVIDENCE)
        binding = (evidence.get("provenance") or {}).get("input") or {}
        for member in binding.get("paths") or []:
            path = member.get("path") or {}
            rel = path.get("path")
            if path.get("scope") == "repo" and isinstance(rel, str) and not Path(rel).is_absolute():
                if (src_root / rel).resolve().is_relative_to(src_root.resolve()):
                    copy_paths.append(rel)

    for rel in dict.fromkeys(copy_paths):
        src = src_root / rel
        dst = dst_root / rel
        if not src.exists():
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)

    src_ctrl = src_root / "verification/ctrl"
    dst_ctrl = dst_root / "verification/ctrl"
    dst_ctrl.mkdir(parents=True, exist_ok=True)
    for py_path in sorted(src_ctrl.glob("test_*.py")):
        shutil.copyfile(py_path, dst_ctrl / py_path.name)


def _load_2ff11a6_routed_verilog(repo_root: Path, require_git: bool) -> tuple:
    proc = subprocess.run(
        ["git", "-C", str(repo_root), "show", f"2ff11a6:{ROUTED_NETLIST}"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if proc.returncode == 0 and proc.stdout:
        return proc.stdout, "git:2ff11a6"
    if require_git:
        raise AssertionError(
            f"--require-git-2ff11a6 was set, but `git show 2ff11a6:{ROUTED_NETLIST}` failed: "
            f"{proc.stderr.decode('utf-8', errors='replace').strip()}"
        )
    fallback = (repo_root / ROUTED_NETLIST).read_bytes() + b"\n// synthetic stale fallback (shallow clone)\n"
    return fallback, "synthetic_shallow_fallback"


def run_self_test(repo_root: Path, require_git_2ff11a6: bool = False) -> None:
    passed = 0
    with tempfile.TemporaryDirectory(prefix="char-selftest-") as tmp:
        tmp_path = Path(tmp)

        baseline_root = tmp_path / "baseline"
        _stage_fixture(repo_root, baseline_root)
        baseline_doc = derive_characterization(baseline_root)
        baseline_bytes = render_json(baseline_doc)
        assert len(baseline_doc["spec_rows"]) == 21, f"expected 21 spec rows, got {len(baseline_doc['spec_rows'])}"
        assert baseline_doc["item8_signoff_state"]["status"] == "unmet"
        assert baseline_doc["item8_signoff_state"]["reason"] == "no_evidence"
        assert baseline_doc["item8_signoff_state"]["manifest_item8_present"] is False
        assert (
            baseline_doc["controller_only"]["sta_postroute_related"]["clock_assumption"]["clock_groups"] == []
            and baseline_doc["controller_only"]["sta_postroute_async"]["clock_assumption"]["clock_groups"]
            == [["clk"], ["hb_rwds_i"]]
        )
        assert (
            baseline_doc["controller_only"]["sta_postroute_related"]["netlist_or_layout_identity"][
                "source_to_netlist_binding"
            ]
            == "unresolved"
        )
        prelayout_identity = baseline_doc["controller_only"]["sta_prelayout"]["netlist_or_layout_identity"]
        assert prelayout_identity["source_to_netlist_binding"] == "attested_via_item1"
        assert prelayout_identity["source_to_netlist_binding_evidence"]["attestation_path"] == ITEM1_EVIDENCE
        assert baseline_doc["pad_wrapper_distinct"]["distinct_from_controller_only"] is True
        assert baseline_doc["pad_wrapper_distinct"]["liberty_corner_coverage"]["fast_in_window_corner_count"] == 0
        for interface in baseline_doc["interface_comparisons"].values():
            assert re.fullmatch(r"[0-9a-f]{40}", interface["compared_commit"]), interface
        passed += 1

        baseline_rows = {row["row_id"]: row for row in baseline_doc["spec_rows"]}
        for row in baseline_rows.values():
            for evidence in row["controller_only_evidence"] + row["pad_wrapper_evidence"]:
                path = evidence["source_path"]
                assert (baseline_root / path).is_file(), path
                if not path.endswith(".json"):
                    continue
                source = load_json(baseline_root, path)
                entry = evidence.get("source_entry")
                if entry is not None:
                    source = source[entry]
                for record in source if isinstance(source, list) else [source]:
                    for field in evidence.get("source_fields", []):
                        value = record
                        for key in field.split("."):
                            assert key in value, f"row {row['row_id']}: {path} missing {field}"
                            value = value[key]
        assert {e["source_path"] for e in baseline_rows["20"]["controller_only_evidence"]} == {
            DRC_REC, LVS_REC, ERC_REC,
        }
        passed += 1

        sb = baseline_doc["controller_only"]["functional_verification"]["cross_row_scoreboard"]["post_route_sdf_entry"]
        sdf_report_raw = json.loads((baseline_root / SDF_REPORT).read_text(encoding="utf-8"))
        gl_report_raw = json.loads((baseline_root / GL_REPORT).read_text(encoding="utf-8"))
        sdf_checksums_raw = json.loads((baseline_root / SDF_CHECKSUMS).read_text(encoding="utf-8"))
        traced = sdf_report_raw["tests"][sb["test_index"]]
        assert traced["name"] == "random_traffic_scoreboard"
        assert traced["status"] == "failed"
        assert traced["error_message"].startswith("op 1: read 24 at 0x3018: ")
        assert sb["error_message_summary"] == traced["error_message"].splitlines()[0]
        assert sb["report_sha256"] == sdf_checksums_raw["report"]["sha256"]
        assert sha256_file(baseline_root / SDF_REPORT) == sb["report_sha256"]
        sdf_blk = baseline_doc["controller_only"]["functional_verification"]["post_route_sdf"]
        assert sdf_blk["verdict"] == "fail"
        assert sdf_blk["counts"]["failed_count"] == sdf_report_raw["failed_count"]
        assert sdf_blk["counts"]["passed_count"] == sdf_report_raw["passed_count"]
        assert sdf_blk["counts"]["test_count"] == len(sdf_report_raw["tests"])
        assert sdf_blk["annotation"]["partial"] is True
        assert sdf_blk["offline_freshness_check"]["status"] == "pass"
        assert sdf_blk["condition"]["ck_sampling_offset"] == {
            "value": 0.0, "unit": "ns", "status": "recorded", "source_path": SDF_REPORT,
            "source_entry": "environment.env.HRBENCH_SAMPLE_NS",
        }
        gl_blk = baseline_doc["controller_only"]["functional_verification"]["pre_layout_gl_zero_delay"]
        assert gl_blk["verdict"] == "pass" and gl_blk["counts"]["passed_count"] == len(gl_report_raw["tests"])
        passed += 1

        expected_clocks = [
            {"clock_period_ns": 20.0, "clock_frequency_mhz": 50.0},
            {"clock_period_ns": 40.0, "clock_frequency_mhz": 25.0},
        ]
        for run in (sdf_blk, gl_blk):
            assert run["condition"]["clock_conditions"] == expected_clocks
        row7_evidence = {e["source_path"]: e for e in baseline_rows["7"]["controller_only_evidence"]}
        for report_path, report in ((SDF_REPORT, sdf_report_raw), (GL_REPORT, gl_report_raw)):
            tests = {test["name"]: test for test in row7_evidence[report_path]["tests"]}
            for suffix, clock in zip(("50mhz", "25mhz"), expected_clocks):
                test = tests[f"cr0_write_leaves_rwds_hi_z_{suffix}"]
                raw_test = report["tests"][test["test_index"]]
                assert (test["name"], test["status"]) == (raw_test["name"], raw_test["status"])
                assert {key: test[key] for key in clock} == clock, (report_path, test)
        passed += 1

        missing_corner_root = tmp_path / "missing-corner-related"
        _stage_fixture(repo_root, missing_corner_root)
        sta_path = missing_corner_root / STA_PR_REC
        sta_doc = json.loads(sta_path.read_text(encoding="utf-8"))
        before_len = len(sta_doc["corners"])
        sta_doc["corners"] = [c for c in sta_doc["corners"] if c.get("corner") != "tt_025C_1v80"]
        assert len(sta_doc["corners"]) == before_len - 1
        sta_path.write_text(json.dumps(sta_doc, indent=2) + "\n", encoding="utf-8")
        try:
            derive_characterization(missing_corner_root)
        except CharacterizationError as exc:
            msg = str(exc)
            assert STA_PR_REC in msg and "tt_025C_1v80" in msg, f"unexpected error: {msg}"
        else:
            raise AssertionError("missing corner tt_025C_1v80 in sta-postroute.json silently passed")
        passed += 1

        missing_async_root = tmp_path / "missing-corner-async"
        _stage_fixture(repo_root, missing_async_root)
        sta_a_path = missing_async_root / STA_PR_AREC
        sta_a_doc = json.loads(sta_a_path.read_text(encoding="utf-8"))
        sta_a_doc["corners"] = [c for c in sta_a_doc["corners"] if c.get("corner") != "tt_025C_1v80"]
        sta_a_path.write_text(json.dumps(sta_a_doc, indent=2) + "\n", encoding="utf-8")
        try:
            derive_characterization(missing_async_root)
        except CharacterizationError as exc:
            msg = str(exc)
            assert STA_PR_AREC in msg and "tt_025C_1v80" in msg, f"unexpected error: {msg}"
        else:
            raise AssertionError("missing corner tt_025C_1v80 in sta-postroute-async.json silently passed")
        passed += 1

        stale_net_root = tmp_path / "stale-netlist-2ff11a6"
        _stage_fixture(repo_root, stale_net_root)
        old_verilog_bytes, old_source = _load_2ff11a6_routed_verilog(repo_root, require_git_2ff11a6)
        old_sha = "sha256:" + hashlib.sha256(old_verilog_bytes).hexdigest()
        cur_sha = sha256_file(baseline_root / ROUTED_NETLIST)
        assert old_sha != cur_sha, "stale routed netlist fixture must differ from HEAD"
        (stale_net_root / ROUTED_NETLIST).write_bytes(old_verilog_bytes)
        try:
            derive_characterization(stale_net_root)
        except CharacterizationError as exc:
            msg = str(exc)
            assert ROUTED_NETLIST in msg and old_sha in msg, f"unexpected error: {msg}"
        else:
            raise AssertionError("stale routed netlist (2ff11a6) silently passed")
        passed += 1

        script_path = Path(__file__).resolve()
        incomplete_checksums_root = tmp_path / "incomplete-checksums"
        _stage_fixture(repo_root, incomplete_checksums_root)
        checksums_path = incomplete_checksums_root / SDF_CHECKSUMS
        (incomplete_checksums_root / ROUTED_NETLIST).write_bytes(old_verilog_bytes)
        for missing_input in (ROUTED_NETLIST, ROUTED_SDF):
            incomplete_book = {
                **sdf_checksums_raw,
                "inputs": [e for e in sdf_checksums_raw["inputs"] if e["path"] != missing_input],
            }
            checksums_path.write_text(json.dumps(incomplete_book), encoding="utf-8")
            for mode in ("--write", "--check"):
                output = tmp_path / "incomplete-checksums.json"
                run = subprocess.run(
                    [sys.executable, "-I", str(script_path), "--root", str(incomplete_checksums_root),
                     "--output", str(output), mode],
                    capture_output=True, text=True, check=False,
                )
                assert run.returncode == 1, run.stderr
                assert SDF_CHECKSUMS in run.stderr and missing_input in run.stderr, run.stderr
                assert not output.exists()
            passed += 1

        nonmonotonic_root = tmp_path / "nonmonotonic-delay"
        _stage_fixture(repo_root, nonmonotonic_root)
        for edge in ("rise", "fall"):
            report = load_json(baseline_root, DELAY_REPORT)
            corner = report["corners"][0]
            measurements = {m["name"]: m for m in corner["measurements"]}
            tap1 = measurements[f"tap1_{edge}"]["crossings"]["times"]
            measurements[f"tap2_{edge}"]["crossings"]["times"][0] = tap1[0] - 0.01e-9
            (nonmonotonic_root / DELAY_REPORT).write_text(json.dumps(report), encoding="utf-8")
            rows = derive_characterization(nonmonotonic_root)["spec_rows"]
            row11 = next(row for row in rows if row["row_id"] == "11")
            values = row11["controller_only_evidence"][0]["values"]
            assert row11["verdict"] == "fail" and "44/45" in row11["verdict_basis"]
            assert values["monotonic_corners"] == 44 and values["measurement_failed_corners"] == 0
            assert values["nonmonotonic_corner_ids"] == [corner["corner_id"]]
            assert report["passed"] == values["total_corners"] == 45
            passed += 1

        def expect_error(root: Path, *needles: str) -> None:
            try:
                derive_characterization(root)
            except CharacterizationError as exc:
                assert all(n in str(exc) for n in needles), f"unexpected error: {exc}"
            else:
                raise AssertionError(f"mixed evidence silently passed: {needles}")

        spef_root = tmp_path / "stale-spef"
        _stage_fixture(repo_root, spef_root)
        spef_path = spef_root / ROUTED_SPEF
        spef_path.write_bytes(spef_path.read_bytes() + b"\n* drifted\n")
        expect_error(spef_root, STA_PR_NOTE, "SPEF")
        passed += 1

        pad_root = tmp_path / "swapped-pad-log"
        _stage_fixture(repo_root, pad_root)
        swapped_log = PAD_OPENSTA_RUNS[1][0]
        (pad_root / swapped_log).write_bytes((pad_root / PAD_OPENSTA_RUNS[3][0]).read_bytes())
        expect_error(pad_root, swapped_log, "pad Liberty")
        passed += 1

        corner_root = tmp_path / "wrong-delay-corner"
        _stage_fixture(repo_root, corner_root)
        report = load_json(baseline_root, DELAY_REPORT)
        report["corners"][0]["temperature_c"] = 0
        (corner_root / DELAY_REPORT).write_text(json.dumps(report), encoding="utf-8")
        expect_error(corner_root, DELAY_REPORT, DELAY_CORNERS)
        passed += 1

        skipped_root = tmp_path / "skipped-functional"
        _stage_fixture(repo_root, skipped_root)
        for rel in (SDF_REPORT, GL_REPORT):
            report = load_json(baseline_root, rel)
            for t in report["tests"]:
                t["status"] = "skipped"
            report.update(status="skipped", passed_count=0, failed_count=0, skipped_count=len(report["tests"]))
            (skipped_root / rel).write_text(json.dumps(report), encoding="utf-8")
        book = load_json(baseline_root, SDF_CHECKSUMS)
        book["report"]["sha256"] = sha256_file(skipped_root / SDF_REPORT)
        (skipped_root / SDF_CHECKSUMS).write_text(json.dumps(book), encoding="utf-8")
        skipped_doc = derive_characterization(skipped_root)
        assert skipped_doc["controller_only"]["functional_verification"]["post_route_sdf"]["failed_tests"] == []
        functional_rows = [
            row for row in skipped_doc["spec_rows"]
            if any(e["kind"] == "functional_post_route_sdf" for e in row["controller_only_evidence"])
        ]
        assert functional_rows
        for row in functional_rows:
            sdf_ev = next(e for e in row["controller_only_evidence"] if e["kind"] == "functional_post_route_sdf")
            gl_ev = next(e for e in row["controller_only_evidence"] if e["kind"] == "functional_pre_layout_gl_zero_delay")
            for ev in (sdf_ev, gl_ev):
                assert ev["values"]["failed_count"] == 0 and ev["values"]["passed_count"] == 0
                assert ev["values"]["skipped_count"] == ev["values"]["test_count"]
            assert row["verdict"] == "unresolved" and "skipped" in row["verdict_basis"]
        passed += 1

        def expect_cli_refusal(root: Path, *needles: str) -> None:
            output = tmp_path / "refused-output.json"
            for mode in ("--write", "--check"):
                run = subprocess.run(
                    [sys.executable, "-I", str(script_path), "--root", str(root),
                     "--output", str(output), mode],
                    capture_output=True, text=True, check=False,
                )
                assert run.returncode == 1, f"{mode} returned {run.returncode}: {run.stderr}"
                assert all(n in run.stderr for n in needles), run.stderr
                assert not output.exists(), f"{mode} wrote output despite the error"

        def write_functional_report(root: Path, rel: str, report: dict) -> None:
            (root / rel).write_text(json.dumps(report), encoding="utf-8")
            if rel == SDF_REPORT:
                book = load_json(baseline_root, SDF_CHECKSUMS)
                book["report"]["sha256"] = sha256_file(root / rel)
                (root / SDF_CHECKSUMS).write_text(json.dumps(book), encoding="utf-8")

        for rel in (SDF_REPORT, GL_REPORT):
            counts_root = tmp_path / f"drifted-counts-{Path(rel).stem}"
            _stage_fixture(repo_root, counts_root)
            variants = []
            for field in ("test_count", "passed_count", "failed_count", "skipped_count"):
                report = load_json(baseline_root, rel)
                report[field] += 1
                variants.append((field, report))
            report = load_json(baseline_root, rel)
            next(t for t in report["tests"] if t["status"] != "skipped")["status"] = "skipped"
            variants.append(("skipped_count", report))
            for field, report in variants:
                write_functional_report(counts_root, rel, report)
                expect_cli_refusal(counts_root, rel, field)
            passed += 1

        for rel, prose in (
            (CLOCK_IF_PATH, "`2AMLogic/sky130-pll` commit"),
            (PAD_IF_PATH, "`2AMLogic/sky130-io-ring` at commit"),
        ):
            reworded_root = tmp_path / f"reworded-{Path(rel).stem}"
            _stage_fixture(repo_root, reworded_root)
            spec_path = reworded_root / rel
            text = spec_path.read_text(encoding="utf-8")
            assert text.count(prose) == 1, prose
            spec_path.write_text(text.replace(prose, prose.replace("` ", "`, ", 1)), encoding="utf-8")
            expect_error(reworded_root, rel, "compared commit")
            passed += 1

        unbound_root = tmp_path / "unbound-interface-lists"
        for rel, old, new, diagnostic in (
            (CLOCK_IF_PATH, "`2AMLogic/sky130-pll#232`", "`2AMLogic/sky130-pll#999`", "open_gaps"),
            (PAD_IF_PATH, "## Gap filing\n", "## Gap filing\n\n`2AMLogic/sky130-io-ring#12` — a new filing.\n", "open_gaps"),
            (PAD_IF_PATH, "### C2 — ", "### K2 — ", "open_conflicts"),
        ):
            _stage_fixture(repo_root, unbound_root)
            spec_path = unbound_root / rel
            text = spec_path.read_text(encoding="utf-8")
            assert text.count(old) == 1, old
            spec_path.write_text(text.replace(old, new), encoding="utf-8")
            expect_error(unbound_root, rel, diagnostic)
        passed += 1

        electrical_root = tmp_path / "electrical-coverage"
        _stage_fixture(repo_root, electrical_root)
        committed_summary = baseline_doc["controller_only"]["sta_prelayout"]["in_window_summary"]
        assert committed_summary["in_window_electrical_violations"] is None
        assert committed_summary["in_window_electrical_checks_coverage"]["status"] == "unresolved"
        pre = load_json(baseline_root, STA_PRE_REC)
        for corner in pre["corners"]:
            corner["electrical_checks"] = {
                "max_transition": {"violation_count": 0},
                "max_capacitance": {"violation_count": 0},
            }
        (electrical_root / STA_PRE_REC).write_text(json.dumps(pre), encoding="utf-8")
        checked_summary = derive_characterization(electrical_root)["controller_only"]["sta_prelayout"]["in_window_summary"]
        assert checked_summary["in_window_electrical_violations"] == []
        assert checked_summary["in_window_electrical_checks_coverage"]["status"] == "checked"
        passed += 1

        changed_records_root = tmp_path / "changed-measurements"
        _stage_fixture(repo_root, changed_records_root)
        for path in (STA_PR_REC, STA_PR_AREC):
            report = load_json(changed_records_root, path)
            tt = next(c for c in report["corners"] if c["corner"] == "tt_025C_1v80")
            tt["estimated_power_mw"] = 4.0
            tt["constraint_completeness"]["unconstrained_endpoints"]["count"] = 100
            (changed_records_root / path).write_text(json.dumps(report), encoding="utf-8")
        drc = load_json(changed_records_root, DRC_REC)
        drc.update(status="violations", violation_count=1)
        (changed_records_root / DRC_REC).write_text(json.dumps(drc), encoding="utf-8")
        erc = load_json(changed_records_root, ERC_REC)
        erc.update(erc_status="violations", erc_finding_count=1)
        (changed_records_root / ERC_REC).write_text(json.dumps(erc), encoding="utf-8")
        inventory_path = changed_records_root / PAD_INVENTORY
        inventory = inventory_path.read_text(encoding="utf-8")
        fast_pad = next(line for line in inventory.splitlines() if "\ttop_gpiov2\tff_" in line and "\t5v50\t" in line)
        inventory_path.write_text(inventory + fast_pad.replace("5v50", "3v30") + "\n", encoding="utf-8")
        doc = derive_characterization(changed_records_root)
        rows = {row["row_id"]: row for row in doc["spec_rows"]}
        for evidence in rows["18"]["controller_only_evidence"][:2]:
            assert evidence["values"]["tt_025C_1v80"]["value"] == 4.0
        for evidence in rows["19"]["controller_only_evidence"]:
            assert evidence["values"]["unconstrained_endpoint_counts_by_corner"]["tt_025C_1v80"] == 100
        assert rows["20"]["controller_only_evidence"][0]["values"]["violation_count"] == 1
        assert rows["20"]["controller_only_evidence"][2]["values"]["erc_finding_count"] == 1
        erc_evidence = doc["controller_only"]["layout_signoff"]["erc"]
        assert erc_evidence["erc_status"] == "violations" and "clean" not in json.dumps(erc_evidence)
        coverage = doc["pad_wrapper_distinct"]["liberty_corner_coverage"]
        assert coverage["fast_in_window_corner_count"] == 1 and coverage["coverage_gap"] is None
        for row_id in ("1", "2"):
            assert not any("fast-corner" in gap for gap in rows[row_id]["unresolved_items"])
        for row_id in ("18", "19", "20"):
            assert rows[row_id]["verdict_basis"] == baseline_rows[row_id]["verdict_basis"]
        passed += 1

        mixed_root = tmp_path / "mixed-evidence"
        _stage_fixture(repo_root, mixed_root)
        mixed_area = load_json(baseline_root, AREA_REC)
        mixed_area.update(core_area_um2=80417.1, core_area_mm2=0.08042, die_area_um2=86668.4,
                          utilization_pct=32.7156, synth_stdcell_area_um2=24264.5216)
        area_raw = load_json(baseline_root, AREA_REC)
        lvs_extract = load_json(baseline_root, LVS_EXTRACT_REC)
        lvs_extract["netlist_sha256"] = "0" * 64
        for rel, variant, diagnostic in (
            (AREA_REC, mixed_area, "core_area_um2"),
            (AREA_REC, {**area_raw, "core_area_mm2": 0.0}, "core_area_mm2"),
            (AREA_REC, {**area_raw, "within_row17_budget": False}, "within_row17_budget"),
            (STA_PR_REC, load_json(baseline_root, STA_PR_AREC), "clock settings"),
            (LVS_EXTRACT_REC, lvs_extract, "netlist_sha256"),
        ):
            path = mixed_root / rel
            path.write_text(json.dumps(variant), encoding="utf-8")
            output = tmp_path / "mixed-evidence.json"
            for mode in ("--write", "--check"):
                run = subprocess.run(
                    [sys.executable, "-I", str(script_path), "--root", str(mixed_root),
                     "--output", str(output), mode],
                    capture_output=True, text=True, check=False,
                )
                assert run.returncode == 1, run.stderr
                assert rel in run.stderr and diagnostic in run.stderr, run.stderr
                assert not output.exists()
            shutil.copyfile(baseline_root / rel, path)
            passed += 1

        report = load_json(baseline_root, SDF_REPORT)
        for setting, expected_offset in (({}, None), ({"HRBENCH_SAMPLE_NS": "5"}, 5.0)):
            report["environment"]["env"] = setting
            (mixed_root / SDF_REPORT).write_text(json.dumps(report), encoding="utf-8")
            checksums = load_json(baseline_root, SDF_CHECKSUMS)
            checksums["report"]["sha256"] = sha256_file(mixed_root / SDF_REPORT)
            (mixed_root / SDF_CHECKSUMS).write_text(json.dumps(checksums), encoding="utf-8")
            doc = derive_characterization(mixed_root)
            sdf = doc["controller_only"]["functional_verification"]["post_route_sdf"]
            sampling = sdf["condition"]["ck_sampling_offset"]
            assert sampling["value"] == expected_offset
            assert sampling["status"] == ("unresolved" if expected_offset is None else "recorded")
            assert sdf["counts"]["failed_count"] == sdf_report_raw["failed_count"] and sdf["annotation"]["partial"] is True
            passed += 1

        routed_sta = load_json(baseline_root, STA_PR_REC)
        routed_sta["verilog_path"] = {"path": "layout/records/missing.v", "scope": "repo"}
        (mixed_root / STA_PR_REC).write_text(json.dumps(routed_sta), encoding="utf-8")
        manifest = load_json(baseline_root, MANIFEST_PATH)
        citation = manifest["evidence"].pop("1")
        for item1 in (None, {**citation, "content_hash": "sha256:" + "0" * 64}):
            if item1 is not None:
                manifest["evidence"]["1"] = item1
            (mixed_root / MANIFEST_PATH).write_text(json.dumps(manifest), encoding="utf-8")
            controller = derive_characterization(mixed_root)["controller_only"]
            for sta_key in ("sta_postroute_related", "sta_prelayout"):
                assert controller[sta_key]["netlist_or_layout_identity"]["source_to_netlist_binding"] == "unresolved"
            passed += 1

        manifest["evidence"]["1"] = citation
        (mixed_root / MANIFEST_PATH).write_text(json.dumps(manifest), encoding="utf-8")
        inventory = mixed_root / ITEM1_INVENTORY
        inventory.write_bytes(inventory.read_bytes() + b"\n")
        prelayout = derive_characterization(mixed_root)["controller_only"]["sta_prelayout"]
        assert prelayout["netlist_or_layout_identity"]["source_to_netlist_binding"] == "unresolved"
        passed += 1

        stale_out_root = tmp_path / "stale-output"
        _stage_fixture(repo_root, stale_out_root)
        (stale_out_root / DEFAULT_OUT).write_bytes(baseline_bytes + b"\n")
        assert render_json(derive_characterization(stale_out_root)) != (stale_out_root / DEFAULT_OUT).read_bytes()
        passed += 1

        cli_baseline_out = tmp_path / "cli-baseline.json"
        r_ok = subprocess.run(
            [sys.executable, "-I", str(script_path), "--root", str(baseline_root), "--output", str(cli_baseline_out), "--write"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=False,
        )
        assert r_ok.returncode == 0, f"CLI baseline --write failed: {r_ok.stderr}"
        assert cli_baseline_out.read_bytes() == baseline_bytes
        r_chk = subprocess.run(
            [sys.executable, "-I", str(script_path), "--root", str(baseline_root), "--output", str(cli_baseline_out), "--check"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=False,
        )
        assert r_chk.returncode == 0, f"CLI baseline --check failed: {r_chk.stderr}"

        cli_missing_out = tmp_path / "cli-missing.json"
        r_miss = subprocess.run(
            [sys.executable, "-I", str(script_path), "--root", str(missing_corner_root), "--output", str(cli_missing_out), "--write"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=False,
        )
        assert r_miss.returncode == 1, f"CLI missing corner returned {r_miss.returncode}, expected 1"
        assert STA_PR_REC in r_miss.stderr and "tt_025C_1v80" in r_miss.stderr
        assert not cli_missing_out.exists(), "missing-corner failure must not write output"

        cli_stale_out = tmp_path / "cli-stale-netlist.json"
        r_stale = subprocess.run(
            [sys.executable, "-I", str(script_path), "--root", str(stale_net_root), "--output", str(cli_stale_out), "--write"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=False,
        )
        assert r_stale.returncode == 1, f"CLI stale netlist returned {r_stale.returncode}, expected 1"
        assert ROUTED_NETLIST in r_stale.stderr and old_sha in r_stale.stderr
        assert not cli_stale_out.exists(), "stale-netlist failure must not write output"

        r_drift = subprocess.run(
            [sys.executable, "-I", str(script_path), "--root", str(stale_out_root), "--check"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=False,
        )
        assert r_drift.returncode == 3, f"CLI drifted output returned {r_drift.returncode}, expected 3"
        passed += 1

        assert render_json(derive_characterization(baseline_root)) == baseline_bytes
        passed += 1

        # A route older than the netlist is accepted only when declared by the marker.
        marker_root = tmp_path / "stale-route"
        _stage_fixture(repo_root, marker_root)
        marker_path = marker_root / STALE_MARKER
        marker_path.unlink(missing_ok=True)
        netlist_path = marker_root / SYNTH_NETLIST
        netlist_path.write_bytes(netlist_path.read_bytes() + b"// newer than the route\n")
        # Pin the synthesized area to the route's record, so only the netlist differs.
        synth_doc = load_json(marker_root, SYNTH_STAT_REC)
        synth_doc["area_um2"] = load_json(marker_root, AREA_REC)["synth_stdcell_area_um2"]
        (marker_root / SYNTH_STAT_REC).write_text(json.dumps(synth_doc), encoding="utf-8")

        def area_error(*needles: str) -> None:
            try:
                extract_area(marker_root)
            except CharacterizationError as exc:
                assert all(needle in str(exc) for needle in needles), str(exc)
                return
            raise AssertionError(f"extract_area accepted a stale route: {needles}")

        area_error(SYNTH_NETLIST, PNR_REC)
        marker_path.parent.mkdir(parents=True, exist_ok=True)
        marker_path.write_text(json.dumps({"netlist_hash": "sha256:" + "0" * 64, "issue": "#1"}))
        area_error(STALE_MARKER)
        marker_path.write_text(json.dumps({"netlist_hash": sha256_file(netlist_path), "issue": "#1"}))
        stale_area = extract_area(marker_root)
        assert stale_area["route_state"]["status"] == "stale"
        assert stale_area["route_state"]["rebuild_issue"] == "#1"
        assert stale_area["route_state"]["committed_netlist_sha256"] == sha256_file(netlist_path)
        assert "synthesized_stdcell_area" not in {f["area_type"] for f in stale_area["figures"]}
        assert "synth_instance_count" not in stale_area["pnr_power_and_electrical_context"]
        passed += 1

    print(
        f"derive_characterization.py self-test: {passed}/{passed} cases passed "
        f"(stale-netlist source: {old_source})"
    )


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Derive and verify the T1 item 8 characterization table.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--write", action="store_true", help="Write the derived characterization table to --output")
    mode.add_argument("--check", action="store_true", help="Check that --output matches a fresh derivation byte-for-byte")
    mode.add_argument("--self-test", action="store_true", help="Run offline baseline, missing-corner, stale-netlist and SDF-trace checks")
    parser.add_argument("--root", type=Path, default=REPO, help="Repository root containing committed records")
    parser.add_argument("--output", type=Path, default=None, help=f"Output JSON path (default: <root>/{DEFAULT_OUT})")
    parser.add_argument(
        "--require-git-2ff11a6",
        action="store_true",
        help="With --self-test, fail unless git commit 2ff11a6 routed Verilog is available locally",
    )
    args = parser.parse_args(argv)

    root = args.root.resolve()
    out_path = (args.output if args.output is not None else root / DEFAULT_OUT).resolve()

    if args.self_test:
        run_self_test(root, require_git_2ff11a6=args.require_git_2ff11a6)
        return 0

    try:
        doc = derive_characterization(root)
    except CharacterizationError as exc:
        print(f"::error::{exc}", file=sys.stderr)
        return 1

    payload = render_json(doc)

    if args.check:
        if not out_path.is_file():
            print(f"::error::{out_path} is missing; run `python3 -I scripts/derive_characterization.py --write`", file=sys.stderr)
            return 3
        committed = out_path.read_bytes()
        if committed != payload:
            print(
                f"::error::{out_path.relative_to(root) if out_path.is_relative_to(root) else out_path} "
                "is stale; regenerate with `python3 -I scripts/derive_characterization.py --write`",
                file=sys.stderr,
            )
            return 3
        print(f"characterization table is fresh: {out_path.relative_to(root) if out_path.is_relative_to(root) else out_path}")
        return 0

    if args.write:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(payload)
        print(f"wrote {out_path.relative_to(root) if out_path.is_relative_to(root) else out_path}")
        return 0

    sys.stdout.buffer.write(payload)
    return 0


if __name__ == "__main__":
    sys.exit(main())
