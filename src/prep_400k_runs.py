#!/usr/bin/env python3
"""Create a Phase 1 400 K run directory from a finished seed GEO_OPT (docs/phase1-dataset.md).

Takes the last frame of runs/phase0b-seeds/hfsi-dmim-<c>/GEO-pos-1.xyz (the geometry the
300 K EQUIL started from), checks its atom order against the seed, and writes
runs/phase1-400k/hfsi-dmim-<c>/ with the seed FORCE_EVAL (inputs/phase0b-seeds/
force_eval.inc, unchanged), the 400 K stage inputs of inputs/phase1-400k/, cell.inc,
start.inc, job.sh and RUN_INFO.json (commit, source checksums, input checksums).
Partition, node and layout come from the command line (the owner's choice; never guessed).
Refuses a dirty tree, an unfinished GEO_OPT and an existing run directory. Nothing is
submitted. Standard library only; Python >= 3.6.
"""
import argparse
import datetime
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
import machine_config  # noqa: E402
from prep_seed_runs import COMPS, git, sha256  # noqa: E402

SEEDS = ROOT / "runs" / "phase0b-seeds"
SEED_TEMPLATES = ROOT / "inputs" / "phase0b-seeds"
TEMPLATES = ROOT / "inputs" / "phase1-400k"
RUNS = ROOT / "runs" / "phase1-400k"
STAGE_INPUTS = ["EQUIL.inp", "EQUIL-cont.inp", "PROD.inp", "PROD-cont.inp"]


def last_frame(xyz_text):
    """Atom lines of the last frame of a multi-frame xyz text (count from line 1)."""
    lines = xyz_text.rstrip("\n").split("\n")
    nat = int(lines[0].split()[0])
    if len(lines) % (nat + 2):
        raise ValueError("xyz has {} lines, not a multiple of {}".format(len(lines), nat + 2))
    return lines[-nat:]


def elements(atom_lines):
    return [l.split()[0] for l in atom_lines if l.strip()]


def geo_ended(geo_out_text):
    return "PROGRAM ENDED AT" in geo_out_text


def fill(template, values):
    """Replace @KEY@ placeholders; refuse leftovers."""
    for key, val in values.items():
        template = template.replace("@{}@".format(key), str(val))
    left = re.findall(r"@[A-Z]+@", template)
    if left:
        raise ValueError("unfilled placeholders: {}".format(sorted(set(left))))
    return template


def prepare(comp, partition, node, ntasks, cpt, commit, module, machine):
    seed = SEEDS / "hfsi-dmim-{}".format(comp)
    run = RUNS / "hfsi-dmim-{}".format(comp)
    if run.exists():
        raise SystemExit("refusing: {} exists".format(run))
    geo_out = seed / "GEO.out"
    if not geo_out.exists() or not geo_ended(geo_out.read_text(errors="replace")):
        raise SystemExit("refusing: GEO_OPT of {} has not ended".format(seed))
    geo_pos = seed / "GEO-pos-1.xyz"
    frame = last_frame(geo_pos.read_text())
    seed_lines = [l for l in (seed / "seed.inc").read_text().split("\n") if l.strip()]
    if elements(frame) != elements(seed_lines):
        raise SystemExit("refusing: atom order of the GEO frame differs from seed.inc")
    cell = COMPS[comp][0]
    if (seed / "cell.inc").read_text() != "ABC {0:.4f} {0:.4f} {0:.4f}\n".format(cell):
        raise SystemExit("refusing: seed cell.inc differs from the seed table")
    run.mkdir(parents=True)
    (run / "start.inc").write_text("\n".join(frame) + "\n")
    shutil.copy(str(SEED_TEMPLATES / "force_eval.inc"), str(run / "force_eval.inc"))
    for name in STAGE_INPUTS:
        shutil.copy(str(TEMPLATES / name), str(run / name))
    shutil.copy(str(seed / "cell.inc"), str(run / "cell.inc"))
    job = fill((TEMPLATES / "job.sh").read_text(),
               {"JOBNAME": "400k-" + comp, "PARTITION": partition, "NODE": node,
                "NTASKS": ntasks, "CPT": cpt, "MODULE": module})
    (run / "job.sh").write_text(job)
    seed_info = json.loads((seed / "RUN_INFO.json").read_text())
    files = ["force_eval.inc"] + STAGE_INPUTS + ["job.sh", "cell.inc", "start.inc"]
    info = {"commit": commit, "created": datetime.datetime.now().isoformat(timespec="seconds"),
            "machine": machine, "composition": "HFSI:DMIm " + comp.replace("-", ":"),
            "temperature_K": 400, "partition": partition, "node": node,
            "layout": "{} MPI x {} threads".format(ntasks, cpt), "cp2k_module": module,
            "n_atoms": len(frame), "cell_A": cell,
            "source": {"seed_run": str(seed.relative_to(ROOT)),
                       "seed_commit": seed_info.get("commit"),
                       "geo_pos_sha256": sha256(geo_pos),
                       "frame": "last frame of GEO-pos-1.xyz (GEO_OPT final geometry)"},
            "inputs_sha256": {n: sha256(run / n) for n in files}}
    (run / "RUN_INFO.json").write_text(json.dumps(info, indent=1) + "\n")
    print("{}: ready ({} atoms, {} on {}, {} MPI x {})".format(
        run, len(frame), partition, node, ntasks, cpt))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("comp", help="one of {}".format(sorted(COMPS)))
    ap.add_argument("--partition", required=True)
    ap.add_argument("--node", required=True)
    ap.add_argument("--ntasks", type=int, required=True, help="MPI ranks")
    ap.add_argument("--cpt", type=int, required=True, help="OpenMP threads per rank")
    a = ap.parse_args(argv)
    if a.comp not in COMPS:
        raise SystemExit("unknown composition: {}".format(a.comp))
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
    prepare(a.comp, a.partition, a.node, a.ntasks, a.cpt, git("rev-parse", "HEAD"), module,
            machine)
    return 0


if __name__ == "__main__":
    sys.exit(main())
