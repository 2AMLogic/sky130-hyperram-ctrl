#!/usr/bin/env python3
"""Offline gate: was the committed layout built from the committed netlist? (#274)

scripts/check_ci.sh runs this with no klt, no yosys and no PDK. It compares two
pairs of hashes, read from files and never hard-coded:

  1. sim/hyperram/records/hyperram_ctrl.netlist.v against
     provenance.input.content_hash (role `netlist`) in
     layout/records/place-and-route.response.json;
  2. layout/records/hyperram_ctrl.gds against provenance.input.content_hash in
     evidence/item2.json.

A missing or malformed hash field fails; it is never treated as a match.

Limits of the chain. The response records its input netlist and item2.json
records the GDS, but no field links that response to that GDS (`make layout`
writes both from one run), so this is not end-to-end proof. It also does not
check RTL to netlist: re-synthesis freshness stays local_only.

Stale marker: how an RTL fix lands before its layout is rebuilt. Commit
layout/STALE.json:

    {"netlist_hash": "sha256:<hash of the committed netlist>",
     "issue": "#<issue that tracks the rebuild>"}

While it is present, check 1 is expected to fail, and in exchange

  * netlist_hash must be the committed netlist's hash (a further netlist change
    needs the marker updated),
  * the rows for items 2, 3, 4 and 11 in docs/ROADMAP.md's status table must
    say **stale**,
  * README.md must carry the README_BANNER line below (editing README.md means
    re-attesting item 10).

Check 2 is not excused. Once the netlist matches the response again, a marker
left in place fails. CI is offline, so the named issue's state is not checked.
The signoff record is grader output and keeps reporting `met` under a marker.
"""

import hashlib
import json
import re
import sys
import tempfile
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
NETLIST = "sim/hyperram/records/hyperram_ctrl.netlist.v"
RESPONSE = "layout/records/place-and-route.response.json"
GDS = "layout/records/hyperram_ctrl.gds"
ITEM2 = "evidence/item2.json"
MARKER = "layout/STALE.json"
ROADMAP = "docs/ROADMAP.md"
README = "README.md"
LAYOUT_ITEMS = (2, 3, 4, 11)
README_BANNER = f"**Layout STALE** ({MARKER}): items 2, 3, 4 and 11 are not current."

HASH_RE = re.compile(r"sha256:[0-9a-f]{64}")
ISSUE_RE = re.compile(r"(?:[\w.-]+/[\w.-]+)?#[1-9]\d*")


class Failure(Exception):
    pass


def digest(path):
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def read_bytes_digest(root, name):
    try:
        return digest(root / name)
    except OSError as exc:
        raise Failure(f"{name}: cannot read ({exc.strerror})") from exc


def load_json(root, name):
    try:
        return json.loads((root / name).read_text())
    except (OSError, ValueError) as exc:
        raise Failure(f"{name}: cannot read as JSON ({exc})") from exc


def recorded_input(root, name, role=None):
    doc = load_json(root, name)
    try:
        entry = doc["provenance"]["input"]
        value = entry["content_hash"]
        found_role = entry.get("role")
    except (KeyError, TypeError, AttributeError) as exc:
        raise Failure(f"{name}: no provenance.input.content_hash") from exc
    if not (isinstance(value, str) and HASH_RE.fullmatch(value)):
        raise Failure(f"{name}: provenance.input.content_hash is malformed: {value!r}")
    if role and found_role != role:
        raise Failure(f"{name}: provenance.input.role is {found_role!r}, not {role!r}")
    return value


def check_marker(root, netlist_hash):
    """Validate the stale marker and the surfaces it obliges; return its issue."""
    marker = load_json(root, MARKER)
    if not isinstance(marker, dict):
        raise Failure(f"{MARKER}: not a JSON object")
    named = marker.get("netlist_hash")
    if named != netlist_hash:
        raise Failure(f"{MARKER}: netlist_hash is {named!r}, but {NETLIST} is {netlist_hash}")
    issue = marker.get("issue")
    if not (isinstance(issue, str) and ISSUE_RE.fullmatch(issue)):
        raise Failure(f"{MARKER}: issue must be '#N' or 'owner/repo#N', got {issue!r}")

    try:
        roadmap = (root / ROADMAP).read_text()
        readme = (root / README).read_text()
    except OSError as exc:
        raise Failure(f"cannot read {exc.filename} ({exc.strerror})") from exc
    for item in LAYOUT_ITEMS:
        rows = re.findall(rf"^\|[ \t]*{item}[ \t][^|\n]*\|([^|\n]*)\|", roadmap, re.M)
        if not rows:
            raise Failure(f"{ROADMAP}: no status row for item {item}")
        if any("**stale**" not in state for state in rows):
            raise Failure(f"{ROADMAP}: item {item} is presented as current while {MARKER} "
                          "is present; its State cell must say **stale**")
    if README_BANNER not in readme.splitlines():
        raise Failure(f"{README}: presents the layout as current while {MARKER} is present; "
                      f"add this line on its own: {README_BANNER}")
    return issue


def check(root):
    netlist_hash = read_bytes_digest(root, NETLIST)
    routed_from = recorded_input(root, RESPONSE, role="netlist")
    gds_hash = read_bytes_digest(root, GDS)
    bound_gds = recorded_input(root, ITEM2)
    print(f"netlist {netlist_hash} ({NETLIST})\n   vs   {routed_from} ({RESPONSE})")
    print(f"GDS     {gds_hash} ({GDS})\n   vs   {bound_gds} ({ITEM2})")

    if gds_hash != bound_gds:
        raise Failure(f"{ITEM2} binds a different GDS than {GDS}; run `make layout`")

    marked = (root / MARKER).exists()
    if netlist_hash == routed_from:
        if marked:
            raise Failure(f"{MARKER} is present but {NETLIST} matches {RESPONSE}; delete it")
        print("layout binding holds: netlist and GDS match their records")
        return
    if not marked:
        raise Failure(f"{RESPONSE} was routed from a different netlist than {NETLIST}; "
                      f"run `make layout`, or commit {MARKER} (see {Path(__file__).name})")
    issue = check_marker(root, netlist_hash)
    print(f"::warning::layout is STALE, declared by {MARKER}; rebuild tracked in {issue}")


def fixture(root):
    """A consistent tree carrying the shapes the gate reads."""
    for name, body in ((NETLIST, b"sky130_fd_sc_hd__inv_1 u0 ();\n"), (GDS, b"gds")):
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_bytes(body)
    write_record(root, RESPONSE, {"content_hash": digest(root / NETLIST), "role": "netlist"})
    write_record(root, ITEM2, {"content_hash": digest(root / GDS)})
    (root / ROADMAP).parent.mkdir(parents=True, exist_ok=True)
    (root / ROADMAP).write_text("".join(f"| {i} Name | met | x |\n" for i in LAYOUT_ITEMS))
    (root / README).write_text("# fixture\n")


def write_record(root, name, entry):
    (root / name).parent.mkdir(parents=True, exist_ok=True)
    (root / name).write_text(json.dumps({"provenance": {"input": entry}}))


def go_stale(root, **override):
    """Change one cell, then declare it the way a valid marker does."""
    (root / NETLIST).write_bytes(b"sky130_fd_sc_hd__inv_2 u0 ();\n")
    marker = {"netlist_hash": digest(root / NETLIST), "issue": "#1", **override}
    (root / MARKER).write_text(json.dumps(marker))
    (root / ROADMAP).write_text(
        "".join(f"| {i} Name | met, **stale** | x |\n" for i in LAYOUT_ITEMS))
    (root / README).write_text(f"# fixture\n\n{README_BANNER}\n")


def present_as_current(root, item):
    go_stale(root)
    text = (root / ROADMAP).read_text()
    (root / ROADMAP).write_text(
        text.replace(f"| {item} Name | met, **stale** |", f"| {item} Name | met |"))


def self_test():
    def edit_netlist(r):
        (r / NETLIST).write_bytes(b"sky130_fd_sc_hd__inv_2 u0 ();\n")

    def stale_then(name, text):
        def mutate(r):
            go_stale(r)
            (r / name).write_text(text)
        return mutate

    zero = "sha256:" + "0" * 64
    # (name, mutation, substring the failure must carry; None = must pass)
    cases = [
        ("consistent tree", lambda r: None, None),
        ("one netlist cell changed", edit_netlist, RESPONSE),
        ("different GDS", lambda r: (r / GDS).write_bytes(b"other"), ITEM2),
        ("valid marker", go_stale, None),
        ("marker with wrong hash", lambda r: go_stale(r, netlist_hash=zero), MARKER),
        ("marker without issue", lambda r: go_stale(r, issue="later"), MARKER),
        ("malformed marker", stale_then(MARKER, "{"), MARKER),
        ("marker does not excuse GDS",
         lambda r: (go_stale(r), (r / GDS).write_bytes(b"other")), ITEM2),
        ("lingering marker",
         lambda r: (r / MARKER).write_text(json.dumps(
             {"netlist_hash": digest(r / NETLIST), "issue": "#1"})), "delete it"),
        ("README presents layout as current", stale_then(README, "# fixture\n"), README),
        ("roadmap rows missing", stale_then(ROADMAP, ""), ROADMAP),
    ]
    cases += [(f"item {i} presented as current",
               lambda r, i=i: present_as_current(r, i), f"item {i} is presented")
              for i in LAYOUT_ITEMS]
    for record, role in ((RESPONSE, "netlist"), (ITEM2, None)):
        for label, value in (("missing", None), ("malformed", "sha256:abc"), ("non-string", 7)):
            entry = {"role": role} if value is None else {"content_hash": value, "role": role}
            cases.append((f"{label} hash in {record}",
                          lambda r, n=record, e=entry: write_record(r, n, e), record))
    cases.append(("wrong response role",
                  lambda r: write_record(r, RESPONSE, {
                      "content_hash": digest(r / NETLIST), "role": "layout"}), "role"))

    bad = 0
    for name, mutate, want in cases:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fixture(root)
            mutate(root)
            got = None
            try:
                with redirect_stdout(StringIO()):
                    check(root)
            except Failure as exc:
                got = str(exc)
        ok = got is None if want is None else got is not None and want in got
        bad += not ok
        print(f"{'ok' if ok else 'FAIL'} {name}" + ("" if ok else f": {got!r}"))
    return 1 if bad else 0


def main(argv):
    if argv == ["--self-test"]:
        return self_test()
    if argv and (len(argv) != 2 or argv[0] != "--root"):
        print("usage: check_layout_binding.py [--self-test | --root DIR]", file=sys.stderr)
        return 2
    try:
        check(Path(argv[1]) if argv else REPO)
    except Failure as exc:
        print(f"::error::{exc}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
