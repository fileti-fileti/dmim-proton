#!/usr/bin/env python3
"""Create a biased-run directory (docs/phase1-dataset.md, dimer bias).

Start frame per run (RUNS): positions and velocities from a 400 K restart (EXT_RESTART with
new counters, thermostat and restraints) or positions of a PROD frame with velocities drawn
at 400 K. Pairs, in the start frame: donor = N3 whose acidic H (seed.json) lies within
1.2 A; acceptor = an N3 that is the nearest N3 of no acidic H; each atom in one pair only;
the N atoms of different pairs >= 7 A apart (minimum image); windows filled shortest first
with the pair whose R_NN is closest to the target, pairs with the N_d-H* bond within 60 deg
of N_d->N_a first. Up to four pairs; windows left over are reported, not run. Pull: each
target moves from its start R_NN to its window in 1,000 steps, then is held 4,000 steps.

Writes runs/phase1-bias/<run>/: seed FORCE_EVAL + @INCLUDE colvar.inc, colvar.inc,
collective.inc, cell.inc, coords.inc, start.restart (restart starts), BIAS.inp,
BIAS-cont.inp, job.sh, RUN_INFO.json. --check prints the pairs and writes nothing.
Partition, node and layout come from the command line (the owner's choice; never guessed).
Refuses a dirty tree, an unfinished source stage and an existing run directory. Nothing is
submitted. Standard library only; Python >= 3.6.
"""
import argparse
import datetime
import json
import math
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
import machine_config  # noqa: E402
from dimer_census import N3_BOND, first_elements  # noqa: E402
from prep_400k_runs import elements, fill, geo_ended  # noqa: E402
from prep_seed_runs import git, sha256  # noqa: E402
from prep_toy_restraint import force_eval_with_colvar  # noqa: E402
from rnn_series import frames  # noqa: E402
from swap_na_h import find_n3, mic, norm  # noqa: E402

SOURCES = ROOT / "runs" / "phase1-400k"
SEED_TEMPLATES = ROOT / "inputs" / "phase0b-seeds"
TEMPLATES = ROOT / "inputs" / "phase1-bias"
RUNS_DIR = ROOT / "runs" / "phase1-bias"

# docs/phase1-dataset.md, runs table (training windows changed 2026-12-15 after the census;
# 1-4-B 4.6 and 1-8-A 4.3 dropped and 1-4-B excludes the atoms of the 1-4-A pairs, owner
# 2026-12-15)
RUNS = {
    "1-4-A": {"box": "1-4", "start": ("restart", "EQUIL", 5000),
              "windows": (3.2, 3.6, 4.0, 4.4), "use": "training"},
    "1-4-B": {"box": "1-4", "start": ("frame", "PROD", 3500),
              "windows": (3.4, 3.8, 4.2), "use": "training", "exclude": "1-4-A"},
    "1-8-A": {"box": "1-8", "start": ("restart", "EQUIL", 5000),
              "windows": (3.1, 3.5, 3.9), "use": "training"},
    "1-4-T": {"box": "1-4", "start": ("restart", "PROD", 10000),
              "windows": (2.65, 2.85, 3.2, 4.0), "use": "test only"},
}
DONOR_NH = 1.2      # A
ALIGN_DEG = 60.0    # deg
PAIR_SEP = 7.0      # A
MAX_PAIRS = 4
PULL_STEPS = 1000
TIMESTEP = 0.5      # fs, as BIAS.inp
MAX_RATE = 0.005    # A/fs, the rate the toy check verified (job 4650)
K = 40.0            # kcal/mol/A^2, form K(x - x0)^2

START_RESTART = """# Start: positions and velocities of start.restart; new counters, thermostat and restraints.
&EXT_RESTART
  EXTERNAL_FILE start.restart
  RESTART_COUNTERS .FALSE.
  RESTART_THERMOSTAT .FALSE.
  RESTART_CONSTRAINT .FALSE.
&END"""
START_FRAME = "# Start: positions of coords.inc; velocities drawn at 400 K."
START_CONT = """# Continuation after a kill: everything from BIAS-1.restart, the grown targets included.
&EXT_RESTART
  EXTERNAL_FILE BIAS-1.restart
&END"""


def read_restart(text):
    """(MD step, [(element, [x, y, z])]) from the &SUBSYS &COORD of a CP2K restart (A)."""
    m = re.search(r"^\s*STEP_START_VAL\s+(\d+)", text, re.M)
    if not m:
        raise ValueError("restart without STEP_START_VAL")
    sub = text.index("&SUBSYS")
    beg = text.index("&COORD", sub)
    end = text.index("&END COORD", beg)
    atoms = []
    for line in text[beg:end].split("\n")[1:]:
        p = line.split()
        if len(p) == 4:
            atoms.append((p[0], [float(p[1]), float(p[2]), float(p[3])]))
    return int(m.group(1)), atoms


def frame_at(lines, step):
    """Positions of the frame with the given MD step (stops there)."""
    for s, _, pos in frames(lines):
        if s == step:
            return pos
        if s > step:
            break
    raise ValueError("no frame at step {}".format(step))


def angle(a, b):
    c = sum(x * y for x, y in zip(a, b)) / (norm(a) * norm(b))
    return math.degrees(math.acos(max(-1.0, min(1.0, c))))


def candidate_pairs(pos, acidic, n3, cell):
    """Donor-acceptor pairs: dicts with d, h, a (0-based), r (R_NN), angle, aligned."""
    def d(i, j):
        return norm(mic(pos[i], pos[j], cell))
    host = {h: min(n3, key=lambda n: d(h, n)) for h in acidic}
    hosted = set(host.values())
    donors = [(host[h], h) for h in acidic if d(h, host[h]) <= DONOR_NH]
    acceptors = [n for n in n3 if n not in hosted]
    out = []
    for nd, h in donors:
        for na in acceptors:
            ang = angle(mic(pos[nd], pos[h], cell), mic(pos[nd], pos[na], cell))
            out.append({"d": nd, "h": h, "a": na, "r": d(nd, na), "angle": ang,
                        "aligned": ang <= ALIGN_DEG})
    return out


def exclude_atoms(pairs, taken):
    """Pairs that share no atom (donor N, H*, acceptor N) with the taken set."""
    return [p for p in pairs if not ({p["d"], p["h"], p["a"]} & taken)]


def choose(pairs, windows, pos, cell):
    """Greedy, shortest window first; returns ([(window, pair)], leftover windows)."""
    chosen, used, left = [], set(), []
    for w in sorted(windows):
        best = None
        for p in pairs:
            if {p["d"], p["h"], p["a"]} & used or len(chosen) >= MAX_PAIRS:
                continue
            if any(norm(mic(pos[i], pos[j], cell)) < PAIR_SEP
                   for _, q in chosen for i in (p["d"], p["a"]) for j in (q["d"], q["a"])):
                continue
            key = (not p["aligned"], abs(p["r"] - w), p["d"], p["a"])
            if best is None or key < best[0]:
                best = (key, p)
        if best is None:
            left.append(w)
            continue
        chosen.append((w, best[1]))
        used |= {best[1]["d"], best[1]["h"], best[1]["a"]}
    return chosen, left


def pull(r0, window):
    """(TARGET, TARGET_GROWTH in A/fs, TARGET_LIMIT), rounded as written to the input."""
    t0 = round(r0, 4)
    g = round((window - t0) / (PULL_STEPS * TIMESTEP), 8)
    if abs(g) > MAX_RATE:
        raise ValueError("pull rate {:.5f} A/fs above the verified {} A/fs".format(g, MAX_RATE))
    return t0, g, window


def colvar_text(chosen):
    return "".join("    &COLVAR\n      &DISTANCE\n        ATOMS {} {}\n      &END DISTANCE\n"
                   "    &END COLVAR\n".format(p["d"] + 1, p["a"] + 1) for _, p in chosen)


def collective_text(chosen):
    out = []
    for k, (w, p) in enumerate(chosen, 1):
        t0, g, lim = pull(p["r"], w)
        out.append("    &COLLECTIVE\n      COLVAR {}\n      INTERMOLECULAR .TRUE.\n"
                   "      TARGET [angstrom] {:.4f}\n"
                   "      TARGET_GROWTH [angstrom*fs^-1] {:.8f}\n"
                   "      TARGET_LIMIT [angstrom] {:.4f}\n"
                   "      &RESTRAINT\n        K [kcalmol*angstrom^-2] {:.1f}\n"
                   "      &END RESTRAINT\n    &END COLLECTIVE\n".format(k, t0, g, lim, K))
    return "".join(out)


def bias_input(template, start_block):
    return fill(template, {"START": start_block})


def start_frame(name):
    """(source dir, info, elements, positions, restart path or None, frame label)."""
    spec = RUNS[name]
    src = SOURCES / "hfsi-dmim-{}".format(spec["box"])
    kind, stage, step = spec["start"]
    out = src / "{}.out".format(stage)
    if not out.exists() or not geo_ended(out.read_text(errors="replace")):
        raise SystemExit("refusing: {} of {} has not ended".format(stage, src))
    info = json.loads((src / "RUN_INFO.json").read_text())
    start = [l for l in (src / "start.inc").read_text().split("\n") if l.strip()]
    if kind == "restart":
        rst = src / "{}-1.restart".format(stage)
        got, atoms = read_restart(rst.read_text())
        if got != step:
            raise SystemExit("refusing: {} is at step {}, not {}".format(rst, got, step))
        els, pos = [a[0] for a in atoms], [a[1] for a in atoms]
        label = "{} (step {}): positions and velocities".format(rst.name, step)
    else:
        rst = None
        xyz = src / "{}-pos-1.xyz".format(stage)
        els = first_elements(xyz)
        with open(str(xyz)) as f:
            pos = frame_at(f, step)
        label = "{} step {}: positions; velocities drawn at 400 K".format(xyz.name, step)
    if els != elements(start):
        raise SystemExit("refusing: atom order of the start frame differs from start.inc")
    return src, info, els, pos, rst, label


def select(name):
    src, info, els, pos, rst, label = start_frame(name)
    cell = info["cell_A"]
    seed = ROOT / info["source"]["seed_run"]
    acidic = [p["h_index_out"] for p in json.loads((seed / "seed.json").read_text())["pairs"]]
    if any(els[h] != "H" for h in acidic):
        raise SystemExit("an acidic index of seed.json is not an H")
    n3 = find_n3(list(zip(els, pos)), cell, N3_BOND)
    if len(n3) * 5 != els.count("C"):
        raise SystemExit("found {} N3 for {} C".format(len(n3), els.count("C")))
    pairs = candidate_pairs(pos, acidic, n3, cell)
    excl = RUNS[name].get("exclude")
    if excl:
        if RUNS[excl]["box"] != RUNS[name]["box"]:
            raise SystemExit("refusing: {} excludes pairs of another box".format(name))
        taken = {x for _, p in select(excl)[7] for x in (p["d"], p["h"], p["a"])}
        pairs = exclude_atoms(pairs, taken)
    chosen, left = choose(pairs, RUNS[name]["windows"], pos, cell)
    for w, p in chosen:
        pull(p["r"], w)  # rate check before anything is written
    return src, info, els, pos, rst, label, cell, chosen, left


def summary(name, label, chosen, left):
    lines = ["{} ({}): start {}".format(name, RUNS[name]["use"], label)]
    if RUNS[name].get("exclude"):
        lines.append("  atoms of the {} pairs excluded".format(RUNS[name]["exclude"]))
    for w, p in chosen:
        t0, g, _ = pull(p["r"], w)
        lines.append("  window {:.2f}: donor N {} (H {}), acceptor N {}, R_NN {:.4f}, "
                     "angle {:.0f} deg{}, rate {:+.5f} A/fs".format(
                         w, p["d"] + 1, p["h"] + 1, p["a"] + 1, p["r"], p["angle"],
                         "" if p["aligned"] else " (not aligned)", g))
    if left:
        lines.append("  LEFT OVER (no pair): {}".format(", ".join("{:.2f}".format(w)
                                                                   for w in left)))
    return "\n".join(lines)


def prepare(name, partition, node, ntasks, cpt, commit, module, machine):
    run = RUNS_DIR / name
    if run.exists():
        raise SystemExit("refusing: {} exists".format(run))
    src, info, els, pos, rst, label, cell, chosen, left = select(name)
    run.mkdir(parents=True)
    with open(str(run / "coords.inc"), "w") as f:
        for el, r in zip(els, pos):
            f.write("  {:<2s} {:16.6f} {:16.6f} {:16.6f}\n".format(el, *r))
    shutil.copy(str(src / "cell.inc"), str(run / "cell.inc"))
    if rst is not None:
        shutil.copy(str(rst), str(run / "start.restart"))
    (run / "colvar.inc").write_text(colvar_text(chosen))
    (run / "collective.inc").write_text(collective_text(chosen))
    (run / "force_eval.inc").write_text(
        force_eval_with_colvar((SEED_TEMPLATES / "force_eval.inc").read_text()))
    template = (TEMPLATES / "BIAS.inp").read_text()
    (run / "BIAS.inp").write_text(bias_input(template, START_RESTART if rst else START_FRAME))
    (run / "BIAS-cont.inp").write_text(bias_input(template, START_CONT))
    (run / "job.sh").write_text(fill((TEMPLATES / "job.sh").read_text(),
                                     {"JOBNAME": "bias-" + name, "PARTITION": partition,
                                      "NODE": node, "NTASKS": ntasks, "CPT": cpt,
                                      "MODULE": module}))
    files = ["force_eval.inc", "colvar.inc", "collective.inc", "cell.inc", "coords.inc",
             "BIAS.inp", "BIAS-cont.inp", "job.sh"] + (["start.restart"] if rst else [])
    pairs = []
    for w, p in chosen:
        t0, g, lim = pull(p["r"], w)
        pairs.append({"window_A": w, "donor_N": p["d"] + 1, "H": p["h"] + 1,
                      "acceptor_N": p["a"] + 1, "r_nn_start_A": round(p["r"], 4),
                      "angle_deg": round(p["angle"], 1), "aligned": p["aligned"],
                      "target_A": t0, "growth_A_per_fs": g, "limit_A": lim})
    info_out = {"commit": commit,
                "created": datetime.datetime.now().isoformat(timespec="seconds"),
                "machine": machine, "run": name, "use": RUNS[name]["use"],
                "composition": "HFSI:DMIm " + RUNS[name]["box"].replace("-", ":"),
                "temperature_K": 400, "partition": partition, "node": node,
                "layout": "{} MPI x {} threads".format(ntasks, cpt), "cp2k_module": module,
                "n_atoms": len(els), "cell_A": cell,
                "source": {"run": str(src.relative_to(ROOT)), "start": label,
                           "file_sha256": sha256(rst) if rst else
                           sha256(src / "{}-pos-1.xyz".format(RUNS[name]["start"][1]))},
                "protocol": {"pull_steps": PULL_STEPS, "hold_steps": 4000,
                             "timestep_fs": TIMESTEP, "K_kcalmol_A2": K},
                "pairs": pairs, "leftover_windows": left,
                "excluded_atoms_of": RUNS[name].get("exclude"),
                "inputs_sha256": {n: sha256(run / n) for n in files}}
    (run / "RUN_INFO.json").write_text(json.dumps(info_out, indent=1) + "\n")
    print(summary(name, label, chosen, left))
    print("{}: ready; {} on {}, {} MPI x {}".format(run, partition, node, ntasks, cpt))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("run", choices=sorted(RUNS))
    ap.add_argument("--check", action="store_true", help="print the pairs, write nothing")
    ap.add_argument("--partition")
    ap.add_argument("--node")
    ap.add_argument("--ntasks", type=int, help="MPI ranks")
    ap.add_argument("--cpt", type=int, help="OpenMP threads per rank")
    a = ap.parse_args(argv)
    if a.check:
        _, _, _, _, _, label, _, chosen, left = select(a.run)
        print(summary(a.run, label, chosen, left))
        return 0
    if None in (a.partition, a.node, a.ntasks, a.cpt):
        raise SystemExit("--partition, --node, --ntasks and --cpt are required")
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
    prepare(a.run, a.partition, a.node, a.ntasks, a.cpt, git("rev-parse", "HEAD"), module,
            machine)
    return 0


if __name__ == "__main__":
    sys.exit(main())
