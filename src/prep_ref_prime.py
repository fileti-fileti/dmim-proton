#!/usr/bin/env python3
"""Add R' (TZV2P-MOLOPT-GTH 800/60 Ry) to the Phase 0a (i) frame directories.

docs/phase0a-label-settings.md, Reference check: S3 vs S4 failed (report at 43156fb,
results/phase0a-label-settings/), so R' runs on every frame and becomes the reference, and R
joins the candidates. The single point is the one of src/prep_label_test.py (ATOMIC guess,
EPS_SCF 1e-7, analytical stress, print keys, D3 off for every pair with Na) at 800/60 Ry,
on the frame's own geometry (coords.inc and cell.inc, checked against RUN_INFO.json).

Writes, per frame, only new files: Rp.inp, job-Rp.sh (log Rp-slurm-<id>.out, so the logs of
the 112 x 2 runs stay apart) and RUN_INFO-Rp.json (commit, layout, checksums, sha256 of the
frame's RUN_INFO.json). Never touches an existing file. Partition, node and layout come from
the command line (the owner's choice; never guessed). Refuses a dirty tree, a missing frame
directory, a geometry that differs from RUN_INFO.json and existing R' files. Nothing is
submitted. Standard library only; Python >= 3.6.
"""
import argparse
import datetime
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
import machine_config  # noqa: E402
import prep_label_test as base  # noqa: E402
from prep_400k_runs import fill  # noqa: E402
from prep_seed_runs import git, sha256  # noqa: E402

NAME = "Rp"
SETTING = ("TZV2P-MOLOPT-GTH", 800, 60)   # doc, Settings: R' = TZV2P 800/60 Ry
LOG = "Rp-slurm-%j"
NEW_FILES = ["Rp.inp", "job-Rp.sh", "RUN_INFO-Rp.json"]
RUNS_DIR = base.RUNS_DIR


def describe():
    return "{} {}/{} Ry, stress ANALYTICAL (R', the reference after the failed reference " \
           "check)".format(*SETTING)


def elements(run):
    return [l.split()[0] for l in (run / "coords.inc").read_text().split("\n") if l.strip()]


def check_frame(run):
    """RUN_INFO.json of an existing frame dir whose geometry is unchanged."""
    if not (run / "RUN_INFO.json").exists():
        raise SystemExit("refusing: {} has no RUN_INFO.json".format(run))
    info = json.loads((run / "RUN_INFO.json").read_text())
    for n in ("coords.inc", "cell.inc"):
        if sha256(run / n) != info["inputs_sha256"][n]:
            raise SystemExit("refusing: {} differs from RUN_INFO.json".format(run / n))
    if len(elements(run)) != info["n_atoms"]:
        raise SystemExit("refusing: atom count of {} differs".format(run / "coords.inc"))
    there = [n for n in NEW_FILES if (run / n).exists()]
    if there:
        raise SystemExit("refusing: {} already has {}".format(run, " ".join(there)))
    return info


def inputs(run, info, partition, node, ntasks, cpt, module):
    """(Rp.inp text, job-Rp.sh text, D3_EXCLUDE_KIND or None) for one frame dir."""
    els = elements(run)
    fe = base.force_eval_text((base.SEED_TEMPLATES / "force_eval.inc").read_text(), *SETTING,
                              stress="ANALYTICAL", with_na="Na" in els, d3_on_na=False)
    m = re.search(r"D3_EXCLUDE_KIND (\d+)", fe)
    kind = int(m.group(1)) if m else None
    if kind != info["d3_exclude_kind"]:
        raise SystemExit("refusing: D3_EXCLUDE_KIND {} differs from the frame's {}".format(
            kind, info["d3_exclude_kind"]))
    inp = fill((base.TEMPLATES / "SP.inp").read_text(), {
        "FRAME": info["frame"], "RUN": NAME, "DESCRIPTION": describe(), "FORCEEVAL": fe})
    job = fill((base.TEMPLATES / "job.sh").read_text(), {
        "JOBNAME": "labels-{}-Rp".format(info["frame"]), "PARTITION": partition, "NODE": node,
        "NTASKS": ntasks, "CPT": cpt, "MODULE": module, "SETTINGS": NAME})
    job = base.replace_once(job, "slurm-%j", LOG, count=2)
    return inp, job, kind


def add(name, partition, node, ntasks, cpt, commit, module, machine):
    run = RUNS_DIR / name
    if not run.is_dir():
        raise SystemExit("refusing: {} does not exist".format(run))
    info = check_frame(run)
    inp, job, kind = inputs(run, info, partition, node, ntasks, cpt, module)
    (run / "Rp.inp").write_text(inp)
    (run / "job-Rp.sh").write_text(job)
    files = ["coords.inc", "cell.inc", "Rp.inp", "job-Rp.sh"]
    rp = {"commit": commit, "created": datetime.datetime.now().isoformat(timespec="seconds"),
          "machine": machine, "frame": name, "partition": partition, "node": node,
          "layout": "{} MPI x {} threads".format(ntasks, cpt), "cp2k_module": module,
          "n_atoms": info["n_atoms"], "cell_A": info["cell_A"],
          "runs": {NAME: dict(zip(("basis", "cutoff_Ry", "rel_cutoff_Ry", "stress",
                                   "d3_on_na"), SETTING + ("ANALYTICAL", False)))},
          "run_order": [NAME], "scf": info["scf"], "d3_exclude_kind": kind,
          "frame_run_info_sha256": sha256(run / "RUN_INFO.json"),
          "inputs_sha256": {n: sha256(run / n) for n in files}}
    (run / "RUN_INFO-Rp.json").write_text(json.dumps(rp, indent=1) + "\n")
    print("{}: Rp.inp, job-Rp.sh ready; {} on {}, {} MPI x {}".format(
        run, partition, node, ntasks, cpt))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("frames", nargs="*", help="frames, F1-F8 (default: all)")
    ap.add_argument("--partition", required=True)
    ap.add_argument("--node", required=True)
    ap.add_argument("--ntasks", type=int, required=True, help="MPI ranks")
    ap.add_argument("--cpt", type=int, required=True, help="OpenMP threads per rank")
    a = ap.parse_args(argv)
    names = a.frames or sorted(base.FRAMES)
    unknown = [n for n in names if n not in base.FRAMES]
    if unknown:
        raise SystemExit("unknown frames: {}".format(" ".join(unknown)))
    if a.ntasks < 1 or a.cpt < 1:
        raise SystemExit("--ntasks and --cpt must be >= 1")
    if git("status", "--porcelain"):
        raise SystemExit("refusing: uncommitted changes (runs record a clean commit)")
    machine = machine_config.detect(ROOT)
    cfg = machine_config.load(machine, ROOT)
    if a.partition not in cfg["partitions"]:
        raise SystemExit("unknown partition {} for {}".format(a.partition, machine))
    module = cfg["modules"]["cp2k"]
    if module == "unknown":
        raise SystemExit("refusing: CP2K module unknown for {}".format(machine))
    for n in names:   # every frame checked before any file is written
        check_frame(RUNS_DIR / n)
    commit = git("rev-parse", "HEAD")
    for n in names:
        add(n, a.partition, a.node, a.ntasks, a.cpt, commit, module, machine)
    return 0


if __name__ == "__main__":
    sys.exit(main())
