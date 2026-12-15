#!/usr/bin/env python3
"""Create the toy check of the R_NN restraint (docs/phase1-dataset.md, dimer bias).

Cuts a neutral [DMImH][FSI] + DMIm cluster (40 atoms) from the last frame of the 1:4 400 K
EQUIL (runs/phase1-400k/hfsi-dmim-1-4/EQUIL-pos-1.xyz; the start frame of run 1-4-A):
donor = the DMImH+ whose N-H hydrogen is closest to an FSI atom; FSI = that FSI; acceptor =
the neutral DMIm whose N3 is closest to the donor N3 (minimum image). The three molecules are
made whole around the donor N3 and centred in a cubic box. Writes runs/phase1-toy/
rnn-restraint/ with the seed FORCE_EVAL plus one line (@INCLUDE colvar.inc in &SUBSYS),
colvar.inc (R_NN), the two toy inputs filled from inputs/phase1-toy/TOY.inp (target
shortened and lengthened), job.sh and RUN_INFO.json. --check prints the selection and
writes nothing. Partition, node and layout come from the command line (the owner's choice;
never guessed). Refuses a dirty tree, an unfinished EQUIL and an existing run directory.
Nothing is submitted. Standard library only; Python >= 3.6.
"""
import argparse
import datetime
import json
import re
import shutil
import sys
from collections import Counter
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
import machine_config  # noqa: E402
from prep_400k_runs import elements, fill, geo_ended  # noqa: E402
from prep_seed_runs import git, sha256  # noqa: E402
from swap_na_h import find_n3, mic, norm  # noqa: E402

SOURCE = ROOT / "runs" / "phase1-400k" / "hfsi-dmim-1-4"
SEED_TEMPLATES = ROOT / "inputs" / "phase0b-seeds"
TEMPLATES = ROOT / "inputs" / "phase1-toy"
RUN = ROOT / "runs" / "phase1-toy" / "rnn-restraint"

HEAVY_BOND = 1.9   # A, heavy-heavy bond cutoff (S-N, S-F, S-O, C-N, C-C)
H_BOND = 1.25      # A, H-heavy bond cutoff
KINDS = {"C5H9N2": "DMImH+", "C5H8N2": "DMIm", "F2N1O4S2": "FSI"}
BOX = 15.0         # A, cubic box of the cluster (docs/phase1-dataset.md)
MIN_GAP = 3.0      # A, smallest allowed distance between the cluster and its images
RATE = 0.005       # A/fs, |TARGET_GROWTH|
SHIFT = 0.3        # A, |TARGET_LIMIT - TARGET|
TIMESTEP = 0.5     # fs, as TOY.inp
RUNS = (("TOY-short", -1), ("TOY-long", +1))


def tail_frame(path):
    """(comment, atom lines) of the last frame of a multi-frame xyz, read from the end."""
    with open(str(path), "rb") as f:
        nat = int(f.readline().split()[0])
        f.seek(0, 2)
        pos, data = f.tell(), b""
        while data.count(b"\n") < nat + 3 and pos > 0:
            step = min(1 << 16, pos)
            pos -= step
            f.seek(pos)
            data = f.read(step) + data
    lines = data.decode().rstrip("\n").split("\n")[-(nat + 2):]
    if len(lines) != nat + 2 or lines[0].split() != [str(nat)]:
        raise ValueError("{}: last frame is not {} atoms".format(path, nat))
    return lines[1], lines[2:]


def parse_atoms(atom_lines):
    out = []
    for line in atom_lines:
        p = line.split()
        out.append((p[0], [float(p[1]), float(p[2]), float(p[3])]))
    return out


def molecules(atoms, cell):
    """Connected components of the bond graph (minimum image); (molecules, adjacency)."""
    n = len(atoms)
    adj = [[] for _ in range(n)]
    for i in range(n):
        ei, ri = atoms[i]
        for j in range(i + 1, n):
            ej, rj = atoms[j]
            if ei == "H" and ej == "H":
                continue
            cut = H_BOND if "H" in (ei, ej) else HEAVY_BOND
            if norm(mic(ri, rj, cell)) < cut:
                adj[i].append(j)
                adj[j].append(i)
    mol_of, mols = [-1] * n, []
    for i in range(n):
        if mol_of[i] >= 0:
            continue
        stack, mol = [i], []
        mol_of[i] = len(mols)
        while stack:
            k = stack.pop()
            mol.append(k)
            for j in adj[k]:
                if mol_of[j] < 0:
                    mol_of[j] = len(mols)
                    stack.append(j)
        mols.append(sorted(mol))
    return mols, adj


def formula(atoms, mol):
    c = Counter(atoms[k][0] for k in mol)
    return "".join("{}{}".format(el, c[el]) for el in sorted(c))


def select(atoms, cell):
    """Donor DMImH+, its FSI and the acceptor DMIm, as in the module docstring."""
    mols, adj = molecules(atoms, cell)
    by_kind = {k: [] for k in KINDS.values()}
    for m in mols:
        f = formula(atoms, m)
        if f not in KINDS:
            raise ValueError("unexpected molecule {} (first atom {})".format(f, m[0] + 1))
        by_kind[KINDS[f]].append(m)
    n3 = set(find_n3(atoms, cell, HEAVY_BOND))

    def dist(i, j):
        return norm(mic(atoms[i][1], atoms[j][1], cell))

    best = None
    for m in by_kind["DMImH+"]:
        h = [k for k in m if atoms[k][0] == "H" and any(atoms[j][0] == "N" for j in adj[k])]
        if len(h) != 1:
            raise ValueError("DMImH+ at atom {} has {} N-H".format(m[0] + 1, len(h)))
        nd = [j for j in adj[h[0]] if atoms[j][0] == "N"][0]
        if nd not in n3:
            raise ValueError("acidic H {} is not on an N3".format(h[0] + 1))
        for f in by_kind["FSI"]:
            d = min(dist(h[0], k) for k in f)
            if best is None or d < best[0]:
                best = (d, m, h[0], nd, f)
    d_hf, donor, h, nd, fsi = best
    acc = []
    for m in by_kind["DMIm"]:
        na = [k for k in m if k in n3]
        if len(na) != 1:
            raise ValueError("DMIm at atom {} has {} N3".format(m[0] + 1, len(na)))
        acc.append((dist(nd, na[0]), na[0], m))
    r_nn, na, acceptor = min(acc)
    return {"donor": donor, "fsi": fsi, "acceptor": acceptor, "n_donor": nd, "h": h,
            "n_acceptor": na, "d_h_fsi": d_hf, "r_nn": r_nn, "adj": adj}


def cut_cluster(atoms, cell, sel, box):
    """Cluster atoms (donor, FSI, acceptor order), whole and centred in the box."""
    order = sel["donor"] + sel["fsi"] + sel["acceptor"]
    ref = atoms[sel["n_donor"]][1]
    pos = {k: [a + b for a, b in zip(ref, mic(ref, atoms[k][1], cell))] for k in order}
    for i in order:
        for j in sel["adj"][i]:
            if norm([a - b for a, b in zip(pos[i], pos[j])]) >= HEAVY_BOND:
                raise ValueError("bond {}-{} broken after unwrapping".format(i + 1, j + 1))
    lo = [min(pos[k][a] for k in order) for a in range(3)]
    hi = [max(pos[k][a] for k in order) for a in range(3)]
    shift = [box / 2 - (l + h) / 2 for l, h in zip(lo, hi)]
    out = [(atoms[k][0], [x + s for x, s in zip(pos[k], shift)]) for k in order]
    gap = min(norm([ri[a] - rj[a] - box * n[a] for a in range(3)])
              for _, ri in out for _, rj in out
              for n in product((-1, 0, 1), repeat=3) if n != (0, 0, 0))
    index = {k: i for i, k in enumerate(order)}
    return out, gap, index


def force_eval_with_colvar(seed_text):
    """Seed FORCE_EVAL with one added line: @INCLUDE colvar.inc before &END SUBSYS."""
    end = "  &END SUBSYS\n"
    if seed_text.count(end) != 1:
        raise ValueError("seed force_eval.inc must hold exactly one '&END SUBSYS'")
    return seed_text.replace(end, "    @INCLUDE colvar.inc\n" + end)


def colvar_text(i, j):
    return ("    &COLVAR\n      &DISTANCE\n        ATOMS {} {}\n      &END DISTANCE\n"
            "    &END COLVAR\n".format(i, j))


def toy_input(template, project, r0, sign):
    return fill(template, {"PROJECT": project, "TARGET": "{:.4f}".format(r0),
                           "GROWTH": "{:.4f}".format(sign * RATE),
                           "LIMIT": "{:.4f}".format(r0 + sign * SHIFT)})


def source_frame():
    out = SOURCE / "EQUIL.out"
    if not out.exists() or not geo_ended(out.read_text(errors="replace")):
        raise SystemExit("refusing: EQUIL of {} has not ended".format(SOURCE))
    steps = int(re.search(r"^\s*STEPS\s+(\d+)", (SOURCE / "EQUIL.inp").read_text(), re.M).group(1))
    xyz = SOURCE / "EQUIL-pos-1.xyz"
    comment, lines = tail_frame(xyz)
    m = re.match(r"\s*i\s*=\s*(\d+)", comment)
    if not m or int(m.group(1)) != steps:
        raise SystemExit("refusing: last frame is not EQUIL step {}: {}".format(steps, comment))
    start = [l for l in (SOURCE / "start.inc").read_text().split("\n") if l.strip()]
    if elements(lines) != elements(start):
        raise SystemExit("refusing: atom order of the EQUIL frame differs from start.inc")
    cell = json.loads((SOURCE / "RUN_INFO.json").read_text())["cell_A"]
    if (SOURCE / "cell.inc").read_text() != "ABC {0:.4f} {0:.4f} {0:.4f}\n".format(cell):
        raise SystemExit("refusing: cell.inc of {} differs from RUN_INFO.json".format(SOURCE))
    return xyz, comment, parse_atoms(lines), cell


def build():
    xyz, comment, atoms, cell = source_frame()
    sel = select(atoms, cell)
    cluster, gap, index = cut_cluster(atoms, cell, sel, BOX)
    if gap < MIN_GAP:
        raise SystemExit("refusing: cluster-image gap {:.2f} A < {} A".format(gap, MIN_GAP))
    i, j = index[sel["n_donor"]] + 1, index[sel["n_acceptor"]] + 1
    r0 = norm(mic(cluster[i - 1][1], cluster[j - 1][1], BOX))
    return xyz, comment, cell, sel, cluster, gap, (i, j), r0


def summary(sel, cluster, gap, pair, r0):
    return ("cluster {} atoms: donor N3 {} (H {}), FSI from atom {}, acceptor N3 {} "
            "(source indices, 1-based); H...FSI {:.2f} A; R_NN {:.4f} A (colvar atoms {} {}); "
            "box {} A, image gap {:.2f} A".format(
                len(cluster), sel["n_donor"] + 1, sel["h"] + 1, sel["fsi"][0] + 1,
                sel["n_acceptor"] + 1, sel["d_h_fsi"], r0, pair[0], pair[1], BOX, gap))


def prepare(partition, node, ntasks, cpt, commit, module, machine):
    if RUN.exists():
        raise SystemExit("refusing: {} exists".format(RUN))
    xyz, comment, cell, sel, cluster, gap, pair, r0 = build()
    RUN.mkdir(parents=True)
    with open(str(RUN / "coords.inc"), "w") as f:
        for el, r in cluster:
            f.write("  {:<2s} {:16.6f} {:16.6f} {:16.6f}\n".format(el, *r))
    (RUN / "cell.inc").write_text("ABC {0:.4f} {0:.4f} {0:.4f}\n".format(BOX))
    (RUN / "colvar.inc").write_text(colvar_text(*pair))
    (RUN / "force_eval.inc").write_text(
        force_eval_with_colvar((SEED_TEMPLATES / "force_eval.inc").read_text()))
    template = (TEMPLATES / "TOY.inp").read_text()
    for project, sign in RUNS:
        (RUN / (project + ".inp")).write_text(toy_input(template, project, r0, sign))
    (RUN / "job.sh").write_text(fill((TEMPLATES / "job.sh").read_text(),
                                     {"JOBNAME": "toy-rnn", "PARTITION": partition,
                                      "NODE": node, "NTASKS": ntasks, "CPT": cpt,
                                      "MODULE": module}))
    files = ["force_eval.inc", "colvar.inc", "cell.inc", "coords.inc", "job.sh"] + \
        [p + ".inp" for p, _ in RUNS]
    limit_step = int(round(SHIFT / RATE / TIMESTEP))
    info = {"commit": commit, "created": datetime.datetime.now().isoformat(timespec="seconds"),
            "machine": machine, "partition": partition, "node": node,
            "layout": "{} MPI x {} threads".format(ntasks, cpt), "cp2k_module": module,
            "source": {"run": str(SOURCE.relative_to(ROOT)),
                       "xyz": str(xyz.relative_to(ROOT)), "xyz_sha256": sha256(xyz),
                       "frame": comment.strip(), "cell_A": cell,
                       "donor_atoms": [k + 1 for k in sel["donor"]],
                       "fsi_atoms": [k + 1 for k in sel["fsi"]],
                       "acceptor_atoms": [k + 1 for k in sel["acceptor"]],
                       "n_donor": sel["n_donor"] + 1, "h": sel["h"] + 1,
                       "n_acceptor": sel["n_acceptor"] + 1,
                       "d_h_fsi_A": round(sel["d_h_fsi"], 3)},
            "cluster": {"n_atoms": len(cluster), "box_A": BOX, "image_gap_A": round(gap, 3),
                        "colvar_atoms": list(pair), "r_nn_start_A": round(r0, 4)},
            "expected_if_A_per_fs": {
                p: {"target_A": "{:.4f} {:+.4f} * t_fs until step {}, then {:.4f}".format(
                    r0, s * RATE, limit_step, r0 + s * SHIFT)} for p, s in RUNS},
            "inputs_sha256": {n: sha256(RUN / n) for n in files}}
    (RUN / "RUN_INFO.json").write_text(json.dumps(info, indent=1) + "\n")
    print("{}: ready; {}; {} on {}, {} MPI x {}".format(
        RUN, summary(sel, cluster, gap, pair, r0), partition, node, ntasks, cpt))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true", help="print the selection, write nothing")
    ap.add_argument("--partition")
    ap.add_argument("--node")
    ap.add_argument("--ntasks", type=int, help="MPI ranks")
    ap.add_argument("--cpt", type=int, help="OpenMP threads per rank")
    a = ap.parse_args(argv)
    if a.check:
        _, comment, _, sel, cluster, gap, pair, r0 = build()
        print("{} | {}".format(comment.strip(), summary(sel, cluster, gap, pair, r0)))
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
    prepare(a.partition, a.node, a.ntasks, a.cpt, git("rev-parse", "HEAD"), module, machine)
    return 0


if __name__ == "__main__":
    sys.exit(main())
