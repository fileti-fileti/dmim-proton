#!/usr/bin/env python3
"""Create the run directories of the Phase 0a (i) label-settings test.

docs/phase0a-label-settings.md (approved 2026-12-16): eight frames (F1-F8), six basis/cutoff
settings (S0-S4 and the reference R), single points with ATOMIC guess, EPS_SCF 1e-7,
analytical stress, forces, Berry-phase dipole, Hirshfeld and Mulliken charges. Extra runs:
F3 at S0 with the diagonal numerical stress (stress check); F8 at S0 with D3 on Na (ADR-0106
artifact). D3 is off for every pair with Na in all other runs (ADR-0106).

Frames: F1-F6 seed PROD steps 3,500 and 7,000 (1:1, 1:4, 1:8, 300 K); F7 the 400 K 1:4
training-pool frame (steps 10-7,000 every 10) with the smallest |delta| over the H+ with
R_NN <= 2.8 A (definitions of src/dimer_census.py; ties: earliest step, then lowest H);
F8 the paper-1 NaFSI:DMIm 1:4 final frame.

Writes runs/phase0a-labels/<frame>/: coords.inc, cell.inc, one <run>.inp per run, job.sh,
RUN_INFO.json (commit, sources and checksums, atom subsets for the report). --check prints
the frames and writes nothing. Partition, node and layout come from the command line (the
owner's choice; never guessed). Refuses a dirty tree, an unfinished source run and an
existing run directory. Nothing is submitted. Standard library only; Python >= 3.6.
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
from dimer_census import DELTA_RNN_MAX, HEAVY, N3_BOND, census_frame, first_elements, pool  # noqa: E402
from prep_400k_runs import fill, geo_ended  # noqa: E402
from prep_bias_runs import frame_at  # noqa: E402
from prep_seed_runs import git, sha256  # noqa: E402
from rnn_series import frames  # noqa: E402
from swap_na_h import find_n3, mic, norm  # noqa: E402

SEED_TEMPLATES = ROOT / "inputs" / "phase0b-seeds"
TEMPLATES = ROOT / "inputs" / "phase0a-labels"
SEEDS = ROOT / "runs" / "phase0b-seeds"
HOT = ROOT / "runs" / "phase1-400k"
LEGACY_FRAME = ROOT / "data" / "legacy-inputs" / "paper1-final-frames" / "1-4.xyz"
RUNS_DIR = ROOT / "runs" / "phase0a-labels"

# docs/phase0a-label-settings.md, Settings (basis of C, H, N, O, F, S; CUTOFF; REL_CUTOFF)
SETTINGS = {
    "S0": ("DZVP-MOLOPT-SR-GTH", 350, 40),
    "S1": ("DZVP-MOLOPT-SR-GTH", 450, 60),
    "S2": ("DZVP-MOLOPT-SR-GTH", 600, 60),
    "S3": ("TZVP-MOLOPT-GTH", 450, 60),
    "S4": ("TZVP-MOLOPT-GTH", 600, 60),
    "R": ("TZV2P-MOLOPT-GTH", 600, 60),
}
ORDER = ["S0", "S1", "S2", "S3", "S4", "R"]
# extra runs: name -> (frame, base setting, stress, D3 on Na)
EXTRAS = {
    "S0-numstress": ("F3", "S0", "DIAGONAL_NUMERICAL", False),
    "S0-d3na": ("F8", "S0", "ANALYTICAL", True),
}
# docs/phase0a-label-settings.md, Frames
FRAMES = {
    "F1": ("seed", "1-1", 3500), "F2": ("seed", "1-1", 7000),
    "F3": ("seed", "1-4", 3500), "F4": ("seed", "1-4", 7000),
    "F5": ("seed", "1-8", 3500), "F6": ("seed", "1-8", 7000),
    "F7": ("shared", "1-4", None),
    "F8": ("legacy", "1-4", None),
}
NA_BASIS = "DZVP-MOLOPT-SR-GTH"   # the only Na MOLOPT basis in BASIS_MOLOPT (doc, Fixed)
NA_POTENTIAL = "GTH-BLYP-q9"
FIRST_SHELL = 3.0                 # A, O and N within this distance of a Na (doc, Quantities)
EPS_SCF = "1.0E-7"
KINDS = {"C", "H", "N", "O", "S", "F"}

DFT_PRINT = """    &PRINT
      &MOMENTS ON
        PERIODIC .TRUE.
      &END MOMENTS
      &HIRSHFELD ON
      &END HIRSHFELD
      &MULLIKEN ON
      &END MULLIKEN
    &END PRINT
"""
FE_PRINT = """  &PRINT
    &FORCES ON
    &END FORCES
    &STRESS_TENSOR ON
    &END STRESS_TENSOR
  &END PRINT
"""
NA_KIND = """    &KIND Na
      BASIS_SET {}
      POTENTIAL {}
    &END KIND
""".format(NA_BASIS, NA_POTENTIAL)
SCF_RESTART_AIMD = """        &RESTART
           &EACH
             MD 0
           &END EACH
        &END
"""
SCF_RESTART_OFF = """        &RESTART OFF
        &END
"""


def replace_once(text, old, new, count=1):
    if text.count(old) != count:
        raise ValueError("expected {} x {!r} in the template, found {}".format(
            count, old, text.count(old)))
    return text.replace(old, new)


def kind_order(text):
    return re.findall(r"^\s*&KIND\s+(\w+)", text, re.M)


def force_eval_text(template, basis, cutoff, rel_cutoff, stress="ANALYTICAL",
                    with_na=False, d3_on_na=False):
    """The seed FORCE_EVAL turned into a label single point (doc, Fixed and Print keys)."""
    body = "\n".join(l for l in template.split("\n") if not l.startswith("#"))
    t = replace_once(body, "  METHOD Quickstep\n",
                     "  METHOD Quickstep\n  STRESS_TENSOR {}\n".format(stress))
    t = replace_once(t, "      CUTOFF 350\n", "      CUTOFF {}\n".format(cutoff))
    t = replace_once(t, "      REL_CUTOFF 40\n", "      REL_CUTOFF {}\n".format(rel_cutoff))
    t = replace_once(t, "SCF_GUESS RESTART", "SCF_GUESS ATOMIC")
    t = replace_once(t, "EPS_SCF 1.0E-6", "EPS_SCF " + EPS_SCF, count=2)
    t = replace_once(t, SCF_RESTART_AIMD, SCF_RESTART_OFF)
    t = replace_once(t, "  &END DFT\n", DFT_PRINT + "  &END DFT\n")
    t = replace_once(t, "BASIS_SET DZVP-MOLOPT-SR-GTH", "BASIS_SET " + basis, count=6)
    if set(kind_order(t)) != KINDS:
        raise ValueError("template kinds {} differ from {}".format(kind_order(t), sorted(KINDS)))
    if with_na:
        t = replace_once(t, "  &END SUBSYS\n", NA_KIND + "  &END SUBSYS\n")
        if not d3_on_na:
            k = kind_order(t).index("Na") + 1
            t = replace_once(t, "           REFERENCE_FUNCTIONAL BLYP\n",
                             "           REFERENCE_FUNCTIONAL BLYP\n"
                             "           D3_EXCLUDE_KIND {}\n".format(k))
    t = replace_once(t, "&END FORCE_EVAL", FE_PRINT + "&END FORCE_EVAL")
    return t.strip("\n") + "\n"


def run_order(frame):
    """Runs of a frame: S0, its extras, then S1..R."""
    extras = [n for n, (f, _, _, _) in sorted(EXTRAS.items()) if f == frame]
    return ["S0"] + extras + ORDER[1:]


def run_spec(name):
    """(basis, cutoff, rel_cutoff, stress, d3_on_na) of a run name."""
    if name in SETTINGS:
        return SETTINGS[name] + ("ANALYTICAL", False)
    _, base, stress, d3na = EXTRAS[name]
    return SETTINGS[base] + (stress, d3na)


def describe(name):
    basis, cut, rel, stress, d3na = run_spec(name)
    out = "{} {}/{} Ry, stress {}".format(basis, cut, rel, stress)
    return out + (", D3 on Na (ADR-0106 artifact check)" if d3na else "")


def shared_key(rec):
    step, h, _, dl = rec
    return (round(dl, 9), step, h)


def shared_choice(records):
    """Smallest |delta| over (step, h, R_NN, |delta|) with R_NN <= 2.8 A; ties: step, h.
    None if no record qualifies."""
    ok = [r for r in records if r[2] is not None and r[2] <= DELTA_RNN_MAX]
    return min(ok, key=shared_key) if ok else None


def first_shell(els, pos, cell, cutoff=FIRST_SHELL):
    """0-based O and N atoms within cutoff of any Na (minimum image)."""
    na = [i for i, e in enumerate(els) if e == "Na"]
    return [j for j, e in enumerate(els) if e in ("O", "N")
            and any(norm(mic(pos[i], pos[j], cell)) < cutoff for i in na)]


def acidic_of(seed_run):
    return [p["h_index_out"] for p in json.loads((seed_run / "seed.json").read_text())["pairs"]]


def require_ended(out):
    if not out.exists() or not geo_ended(out.read_text(errors="replace")):
        raise SystemExit("refusing: {} has not ended".format(out))


def load_frame(name):
    """dict: elements, positions, cell, temperature, source, acidic (0-based) or [], extra."""
    kind, box, step = FRAMES[name]
    if kind == "seed":
        run = SEEDS / "hfsi-dmim-{}".format(box)
        require_ended(run / "PROD.out")
        info = json.loads((run / "RUN_INFO.json").read_text())
        xyz = run / "PROD-pos-1.xyz"
        els = first_elements(xyz)
        with open(str(xyz)) as f:
            pos = frame_at(f, step)
        return {"els": els, "pos": pos, "cell": info["cell_A"], "T": 300,
                "composition": "HFSI:DMIm " + box.replace("-", ":"),
                "source": {"run": str(run.relative_to(ROOT)), "file": xyz.name, "step": step,
                           "file_sha256": sha256(xyz)},
                "acidic": acidic_of(run), "extra": {}}
    if kind == "shared":
        run = HOT / "hfsi-dmim-{}".format(box)
        require_ended(run / "PROD.out")
        info = json.loads((run / "RUN_INFO.json").read_text())
        cell = info["cell_A"]
        acidic = acidic_of(ROOT / info["source"]["seed_run"])
        xyz = run / "PROD-pos-1.xyz"
        els = first_elements(xyz)
        heavy = [i for i, e in enumerate(els) if e in HEAVY]
        best, keep, n3, n_frames = None, None, None, 0
        with open(str(xyz)) as f:
            for s, pos in pool(f):
                if n3 is None:
                    n3 = find_n3(list(zip(els, pos)), cell, N3_BOND)
                n_frames += 1
                c = shared_choice([(s, h, r, dl) for h, r, dl
                                   in census_frame(pos, acidic, n3, heavy, cell)])
                if c is not None and (best is None or shared_key(c) < shared_key(best)):
                    best, keep = c, pos
        if best is None:
            raise SystemExit("refusing: no H+ with R_NN <= {} A in {}".format(DELTA_RNN_MAX, xyz))
        step, h, rnn, dl = best
        return {"els": els, "pos": keep, "cell": cell, "T": 400,
                "composition": "HFSI:DMIm " + box.replace("-", ":"),
                "source": {"run": str(run.relative_to(ROOT)), "file": xyz.name, "step": step,
                           "file_sha256": sha256(xyz)},
                "acidic": acidic,
                "extra": {"shared_proton": {"H": h + 1, "R_NN_A": round(rnn, 4),
                                            "abs_delta_A": round(dl, 4),
                                            "frames_read": n_frames}}}
    seed = json.loads((SEEDS / "hfsi-dmim-{}".format(box) / "RUN_INFO.json").read_text())
    if seed["source_frame"] != str(LEGACY_FRAME.relative_to(ROOT)):
        raise SystemExit("refusing: the 1:4 seed was not built from {}".format(LEGACY_FRAME))
    if sha256(LEGACY_FRAME) != seed["source_sha256"]:
        raise SystemExit("refusing: checksum of {} differs from the seed record".format(
            LEGACY_FRAME))
    with open(str(LEGACY_FRAME)) as f:
        step, _, pos = next(frames(f))
    els = first_elements(LEGACY_FRAME)
    return {"els": els, "pos": pos, "cell": seed["cell_A"], "T": 300,
            "composition": "NaFSI:DMIm " + box.replace("-", ":"),
            "source": {"file": str(LEGACY_FRAME.relative_to(ROOT)), "step": step,
                       "file_sha256": seed["source_sha256"]},
            "acidic": [], "extra": {}}


def subsets(fr):
    """1-based atom subsets for the report (doc, Quantities)."""
    els, pos, cell = fr["els"], fr["pos"], fr["cell"]
    n3 = find_n3(list(zip(els, pos)), cell, N3_BOND)
    if len(n3) * 5 != els.count("C"):
        raise SystemExit("found {} N3 for {} C".format(len(n3), els.count("C")))
    if any(els[h] != "H" for h in fr["acidic"]):
        raise SystemExit("an acidic index of seed.json is not an H")
    out = {"acidic_H": [h + 1 for h in fr["acidic"]], "N3": [n + 1 for n in n3]}
    if "Na" in els:
        out["Na"] = [i + 1 for i, e in enumerate(els) if e == "Na"]
        out["Na_first_shell_O_N"] = [j + 1 for j in first_shell(els, pos, cell)]
    return out


def summary(name, fr):
    src = fr["source"]
    line = "{}: {} at {} K, {} step {} ({} atoms)".format(
        name, fr["composition"], fr["T"], src.get("run", src["file"]), src["step"],
        len(fr["els"]))
    sp = fr["extra"].get("shared_proton")
    if sp:
        line += "; shared H {} R_NN {:.3f} A |delta| {:.3f} A ({} frames read)".format(
            sp["H"], sp["R_NN_A"], sp["abs_delta_A"], sp["frames_read"])
    return line + "; runs " + " ".join(run_order(name))


def prepare(name, fr, partition, node, ntasks, cpt, commit, module, machine):
    run = RUNS_DIR / name
    els, pos, cell = fr["els"], fr["pos"], fr["cell"]
    allowed = KINDS | ({"Na"} if "Na" in els else set())
    if not set(els) <= allowed:
        raise SystemExit("refusing: elements {} not in the kinds".format(sorted(set(els))))
    run.mkdir(parents=True)
    with open(str(run / "coords.inc"), "w") as f:
        for el, r in zip(els, pos):
            f.write("  {:<2s} {:16.6f} {:16.6f} {:16.6f}\n".format(el, *r))
    (run / "cell.inc").write_text("ABC {0:.4f} {0:.4f} {0:.4f}\n".format(cell))
    fe_template = (SEED_TEMPLATES / "force_eval.inc").read_text()
    sp_template = (TEMPLATES / "SP.inp").read_text()
    runs, d3_kind = run_order(name), None
    for r in runs:
        basis, cut, rel, stress, d3na = run_spec(r)
        fe = force_eval_text(fe_template, basis, cut, rel, stress, "Na" in els, d3na)
        m = re.search(r"D3_EXCLUDE_KIND (\d+)", fe)
        if m:
            d3_kind = int(m.group(1))
        (run / "{}.inp".format(r)).write_text(fill(sp_template, {
            "FRAME": name, "RUN": r, "DESCRIPTION": describe(r), "FORCEEVAL": fe}))
    (run / "job.sh").write_text(fill((TEMPLATES / "job.sh").read_text(), {
        "JOBNAME": "labels-" + name, "PARTITION": partition, "NODE": node, "NTASKS": ntasks,
        "CPT": cpt, "MODULE": module, "SETTINGS": " ".join(runs)}))
    files = ["coords.inc", "cell.inc", "job.sh"] + ["{}.inp".format(r) for r in runs]
    info = {"commit": commit, "created": datetime.datetime.now().isoformat(timespec="seconds"),
            "machine": machine, "frame": name, "composition": fr["composition"],
            "temperature_K": fr["T"], "partition": partition, "node": node,
            "layout": "{} MPI x {} threads".format(ntasks, cpt), "cp2k_module": module,
            "n_atoms": len(els), "cell_A": cell, "source": fr["source"],
            "runs": {r: dict(zip(("basis", "cutoff_Ry", "rel_cutoff_Ry", "stress",
                                  "d3_on_na"), run_spec(r))) for r in runs},
            "run_order": runs, "scf": {"guess": "ATOMIC", "eps_scf": EPS_SCF},
            "fftw_plan_type": "ESTIMATE (CP2K default)", "d3_exclude_kind": d3_kind,
            "atoms_1based": subsets(fr), "inputs_sha256": {n: sha256(run / n) for n in files}}
    info.update(fr["extra"])
    (run / "RUN_INFO.json").write_text(json.dumps(info, indent=1) + "\n")
    print(summary(name, fr))
    print("{}: ready; {} on {}, {} MPI x {}".format(run, partition, node, ntasks, cpt))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("frames", nargs="*", help="frames to prepare, F1-F8 (default: all)")
    ap.add_argument("--check", action="store_true", help="print the frames, write nothing")
    ap.add_argument("--partition")
    ap.add_argument("--node")
    ap.add_argument("--ntasks", type=int, help="MPI ranks")
    ap.add_argument("--cpt", type=int, help="OpenMP threads per rank")
    a = ap.parse_args(argv)
    names = a.frames or sorted(FRAMES)
    unknown = [n for n in names if n not in FRAMES]
    if unknown:
        raise SystemExit("unknown frames: {}".format(" ".join(unknown)))
    if a.check:
        for n in names:
            print(summary(n, load_frame(n)))
        return 0
    if None in (a.partition, a.node, a.ntasks, a.cpt):
        raise SystemExit("--partition, --node, --ntasks and --cpt are required")
    if a.ntasks < 1 or a.cpt < 1:
        raise SystemExit("--ntasks and --cpt must be >= 1")
    if git("status", "--porcelain"):
        raise SystemExit("refusing: uncommitted changes (runs record a clean commit)")
    for n in names:
        if (RUNS_DIR / n).exists():
            raise SystemExit("refusing: {} exists".format(RUNS_DIR / n))
    machine = machine_config.detect(ROOT)
    cfg = machine_config.load(machine, ROOT)
    if a.partition not in cfg["partitions"]:
        raise SystemExit("unknown partition {} for {}".format(a.partition, machine))
    module = cfg["modules"]["cp2k"]
    if module == "unknown":
        raise SystemExit("refusing: CP2K module unknown for {}".format(machine))
    commit = git("rev-parse", "HEAD")
    for n in names:
        prepare(n, load_frame(n), a.partition, a.node, a.ntasks, a.cpt, commit, module,
                machine)
    return 0


if __name__ == "__main__":
    sys.exit(main())
