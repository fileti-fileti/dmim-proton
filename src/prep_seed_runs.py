#!/usr/bin/env python3
"""Create the Phase 0b seed run directories (docs/phase0b-seeds.md).

For each composition (HFSI:DMIm 1:1, 1:4, 1:8; HFSI:Im 1:4): Na -> H swap of the paper-1
final frame (src/swap_na_h.py, with the base's N3 rule), the CP2K
inputs of inputs/phase0b-seeds/, cell.inc, job.sh (node, layout and CP2K module filled in)
and RUN_INFO.json (commit, source frame, checksums). Refuses a dirty tree and an existing
run directory. Nothing is submitted. Standard library only; Python >= 3.6.
"""
import argparse
import datetime
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
import machine_config  # noqa: E402
import swap_na_h  # noqa: E402

FRAMES = ROOT / "data" / "legacy-inputs" / "paper1-final-frames"
TEMPLATES = ROOT / "inputs" / "phase0b-seeds"
RUNS = ROOT / "runs" / "phase0b-seeds"
# composition -> (cubic cell in A from the legacy PRODUCTION.inp, node, MPI ranks, threads)
# node and layout as the owner's legacy REFTRAJ jobs: 2910 (n10, 64x2), 2919 (n09, 64x2),
# 2920 (n11, 48x2); see docs/legacy-data.md. im-1-4: legacy imidazol/PRODUCTION.inp (ABC
# 17.210), on n10 at 64x2 as seed 4618 (owner's ok 2026-12-17).
COMPS = {
    "1-1": (19.46, "n10", 64, 2),
    "1-4": (18.20, "n09", 64, 2),
    "1-8": (17.53, "n11", 48, 2),
    "im-1-4": (17.21, "n10", 64, 2),
}


def base_of(comp):
    return "Im" if comp.startswith("im-") else "DMIm"


def ratio_of(comp):
    return comp[3:] if comp.startswith("im-") else comp


def run_name(comp):
    return "hfsi-{}-{}".format(base_of(comp).lower(), ratio_of(comp))


INPUTS = ["force_eval.inc", "GEO.inp", "EQUIL.inp", "EQUIL-cont.inp", "PROD.inp",
          "PROD-cont.inp"]


def git(*args):
    return subprocess.check_output(["git"] + list(args), cwd=str(ROOT),
                                   universal_newlines=True).strip()


def sha256(path):
    with open(str(path), "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def prepare(comp, commit, module, machine):
    cell, node, ntasks, cpt = COMPS[comp]
    run = RUNS / run_name(comp)
    if run.exists():
        raise SystemExit("refusing: {} exists".format(run))
    frame = FRAMES / "{}.xyz".format(comp)
    run.mkdir(parents=True)
    rc = swap_na_h.main([str(frame), "--cell", str(cell), "--out", str(run / "seed"),
                         "--base", base_of(comp)])
    if rc:
        raise SystemExit("swap failed for {}".format(comp))
    nat = int((run / "seed.xyz").read_text().split("\n", 1)[0])
    for name in INPUTS:
        shutil.copy(str(TEMPLATES / name), str(run / name))
    (run / "cell.inc").write_text("ABC {0:.4f} {0:.4f} {0:.4f}\n".format(cell))
    job = (TEMPLATES / "job.sh").read_text()
    for key, val in (("JOBNAME", "seed-" + comp), ("NTASKS", ntasks), ("CPT", cpt),
                     ("NODE", node), ("MODULE", module), ("NAT", nat)):
        job = job.replace("@{}@".format(key), str(val))
    (run / "job.sh").write_text(job)
    info = {"commit": commit, "created": datetime.datetime.now().isoformat(timespec="seconds"),
            "machine": machine,
            "composition": "HFSI:{} {}".format(base_of(comp), ratio_of(comp).replace("-", ":")),
            "node": node, "layout": "{} MPI x {} threads".format(ntasks, cpt),
            "cp2k_module": module, "n_atoms": nat, "cell_A": cell,
            "source_frame": str(frame.relative_to(ROOT)), "source_sha256": sha256(frame),
            "inputs_sha256": {n: sha256(run / n) for n in INPUTS + ["job.sh", "cell.inc",
                                                                     "seed.inc"]}}
    (run / "RUN_INFO.json").write_text(json.dumps(info, indent=1) + "\n")
    print("{}: ready ({} atoms, {}, {} MPI x {})".format(run, nat, node, ntasks, cpt))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("comps", nargs="*", help="subset of {} (default: all)".format(sorted(COMPS)))
    a = ap.parse_args(argv)
    bad = [c for c in a.comps if c not in COMPS]
    if bad:
        raise SystemExit("unknown composition(s): {}".format(bad))
    a.comps = a.comps or sorted(COMPS)
    if git("status", "--porcelain"):
        raise SystemExit("refusing: uncommitted changes (runs record a clean commit)")
    commit = git("rev-parse", "HEAD")
    machine = machine_config.detect(ROOT)
    module = machine_config.load(machine, ROOT)["modules"]["cp2k"]
    if module == "unknown":
        raise SystemExit("refusing: CP2K module unknown for {}".format(machine))
    for comp in a.comps:
        prepare(comp, commit, module, machine)
    return 0


if __name__ == "__main__":
    sys.exit(main())
