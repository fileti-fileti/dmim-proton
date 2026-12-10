#!/usr/bin/env python3
"""Report idle CPUs on the nodes the owner wants busy (ADR-0101).

Owner's rule (2026-12-10): n09-n12 on neumann must never sit idle. This script reads
`sinfo` and prints, for each watched node with idle CPUs, how many are free. It never
submits anything: filling a node is a job, and jobs are ask-first (ADR-0005).

    python3 scripts/idle_nodes.py            # text report (exit 0)
    python3 scripts/idle_nodes.py --hook     # JSON for a Claude Code SessionStart hook;
                                             # prints nothing when all nodes are busy

Standard library only; Python >= 3.6. On a machine other than neumann it does nothing.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import machine_config  # noqa: E402

WATCH = {"neumann": ["n09", "n10", "n11", "n12"]}   # owner, 2026-12-10 (ADR-0101)
ALERT = "Eudão, tem máquinas paradas; vamos ocupá-las com algum job?"
SKIP_STATES = ("down", "drain", "fail", "maint", "reserved", "unknown", "not_responding")


def parse_sinfo(text):
    """Lines 'node|state|A/I/O/T' -> list of (node, state, idle_cpus, total_cpus)."""
    rows = []
    for line in text.splitlines():
        parts = line.strip().split("|")
        if len(parts) != 3:
            continue
        node, state, cpus = parts
        try:
            alloc, idle, other, total = (int(x) for x in cpus.split("/"))
        except ValueError:
            continue
        rows.append((node, state.lower(), idle, total))
    return rows


def idle_nodes(rows, watch):
    """Watched nodes with idle CPUs that the scheduler could use (not down/drained)."""
    seen = {}
    for node, state, idle, total in rows:
        if node not in watch or any(s in state for s in SKIP_STATES):
            continue
        if idle > 0:
            seen[node] = (state.rstrip("*~#"), idle, total)   # one row per node
    return [(n,) + seen[n] for n in watch if n in seen]


def report(found):
    parts = ["{} {}/{} CPUs livres ({})".format(n, i, t, s) for n, s, i, t in found]
    return "{} {}.".format(ALERT, "; ".join(parts))


def read_sinfo(nodes):
    p = subprocess.run(["sinfo", "-h", "-N", "-n", ",".join(nodes), "-o", "%N|%T|%C"],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       universal_newlines=True, timeout=20)
    if p.returncode != 0:
        raise RuntimeError(p.stderr.strip() or "sinfo failed")
    return p.stdout


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--hook", action="store_true", help="SessionStart hook JSON output")
    ap.add_argument("--sinfo-file", help="read sinfo output from a file (tests)")
    ap.add_argument("--machine", help="skip hostname detection (tests)")
    a = ap.parse_args(argv)
    try:
        machine = a.machine or machine_config.detect()
        watch = WATCH.get(machine)
        if not watch:
            return 0
        text = Path(a.sinfo_file).read_text() if a.sinfo_file else read_sinfo(watch)
        found = idle_nodes(parse_sinfo(text), watch)
    except Exception as exc:          # a hook must never break the session
        if not a.hook:
            print("idle_nodes: {}".format(exc), file=sys.stderr)
            return 1
        return 0
    if a.hook:
        if found:
            msg = report(found)
            print(json.dumps({
                "systemMessage": msg,
                "hookSpecificOutput": {
                    "hookEventName": "SessionStart",
                    "additionalContext": (
                        "Idle-node check (ADR-0101): " + msg + " Say this line to the owner "
                        "verbatim in your first reply and propose jobs from the status "
                        "block (Now/Later) to fill them; never submit without the owner's ok."),
                },
            }, ensure_ascii=False))
        return 0
    print(report(found) if found else "n09-n12 ocupados: nenhum CPU livre.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
