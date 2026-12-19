#!/usr/bin/env python3
"""Select, filter and lay out the Phase 1 label frames (docs/phase1-dataset.md).

Frame selection fixed 2026-12-19 (owner's ok): a 50 fs grid (every 100 steps) over the
training pool and the test block of each AIMD source; the legacy NaFSI:DMIm frames evenly
spaced over the paper-1 pool, plus a 100-step grid over its test block; a transfer subset on a
10 fs grid. Every selected frame passes the physical filter below, whose thresholds were fixed
before any frame was selected. A frame that fails is dropped and counted, not replaced. A frame
that already has an R single point in runs/phase0a-labels/ (F1-F6) takes that output as its
label, after the checks in reuse_of().

Writes runs/phase1-labels/:
  <source>/sNNNNNN/    label.inp (inputs/labels/label_hplus.inp or label_na.inp, unchanged),
                       coords.inc, cell.inc; label.out already present for a reused frame
  <source>/RUN_INFO.json  source file and checksum, cell, topology, every selected frame
                       (set, filter result, transfer record, reuse)
  chunks/<source>-NN.txt  frame directories one job runs in sequence
  job-<node>.sh        one per --layout NODE:PARTITION:NTASKS:CPT (the owner's layouts)
  RUN_INFO.json        commit, label inputs, thresholds, layouts, chunks, counts
--check selects and filters, prints the counts and writes nothing. Refuses a dirty tree,
label inputs that differ from src/write_label_input.py, a source without the steps it needs and
an existing runs/phase1-labels/. Nothing is submitted. Standard library only; Python >= 3.6.
"""
import argparse
import datetime
import hashlib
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
import write_label_input  # noqa: E402
from dimer_census import DELTA_RNN_MAX, HEAVY, N3_BOND, census_frame  # noqa: E402
from prep_400k_runs import fill  # noqa: E402
from prep_seed_runs import git  # noqa: E402
from rnn_series import HEADER  # noqa: E402
from swap_na_h import find_n3, mic, norm, symbol  # noqa: E402

RUNS_DIR = ROOT / "runs" / "phase1-labels"
PHASE0A = ROOT / "runs" / "phase0a-labels"
LABEL_INPUTS = ROOT / "inputs" / "labels"
TEMPLATE = ROOT / "inputs" / "phase1-labels" / "job.sh"
FINAL_FRAMES = ROOT / "data" / "legacy-inputs" / "paper1-final-frames"

# Selection (docs/phase1-dataset.md, Frame selection), in MD steps of 0.5 fs
STRIDE = 100                    # 50 fs grid
PROD_POOL = (STRIDE, 7000)      # steps 100, ..., 7,000: 70 per run
PROD_TEST = (8100, 10000)       # steps 8,100, ..., 10,000: 20 per run
BIAS_STEPS = (STRIDE, 5000)     # steps 100, ..., 5,000: 50 per run
LEGACY_POOL_FRAMES = 100        # evenly spaced over steps <= N - LEGACY_POOL_GAP
LEGACY_POOL_GAP = 3000
LEGACY_TEST = (2000, 100)       # steps N - 2,000, ..., N - 100: 20 per box
TRANSFER_STRIDE = 20            # 10 fs grid; steps on the 50 fs grid are not taken twice
TRANSFER_MAX = 50               # per run, evenly spaced over its candidates
TRANSFER_DELTA = 0.2            # A: an acidic H with R_NN <= DELTA_RNN_MAX and |delta| < this
CHUNK = 20                      # frames per job (default of --chunk)

# Physical filter (fixed before any frame is selected; ADR-0105). Topology: the bonds of the
# first frame of each source file, found with BOND_MAX, minus the acidic H; their number must
# match the formula (FSI: 2 S-F, 4 S-O, 2 S-N; DMIm: 5 C-N, 2 C-C, 8 C-H). A frame fails if a
# topology bond is longer than BOND_MAX, an H has no heavy atom within H_HEAVY_MAX (an H shared
# by two N passes), or two atoms are closer than MIN_DIST.
BOND_MAX = {("F", "S"): 2.0, ("N", "S"): 2.0, ("O", "S"): 1.8,
            ("C", "N"): 1.8, ("C", "C"): 1.8, ("C", "H"): 1.4}   # A
H_HEAVY_MAX = 1.6               # A
MIN_DIST = 0.8                  # A, any two atoms
PER_FSI = {("F", "S"): 2, ("O", "S"): 4, ("N", "S"): 2}
PER_BASE = {("C", "N"): 5, ("C", "C"): 2, ("C", "H"): 8}       # DMIm, C5H8N2

SEEDS = "runs/phase0b-seeds/hfsi-dmim-{}"
HOT = "runs/phase1-400k/hfsi-dmim-{}"
BIAS = "runs/phase1-bias/{}"
# (name, kind, run dir or final-frame name, xyz in the run dir, plan, transfer subset)
SOURCES = [
    ("seed-1-1", "run", SEEDS.format("1-1"), "PROD-pos-1.xyz", "prod", False),
    ("seed-1-4", "run", SEEDS.format("1-4"), "PROD-pos-1.xyz", "prod", True),
    ("seed-1-8", "run", SEEDS.format("1-8"), "PROD-pos-1.xyz", "prod", True),
    ("400k-1-1", "run", HOT.format("1-1"), "PROD-pos-1.xyz", "prod", False),
    ("400k-1-4", "run", HOT.format("1-4"), "PROD-pos-1.xyz", "prod", True),
    ("400k-1-8", "run", HOT.format("1-8"), "PROD-pos-1.xyz", "prod", True),
    ("bias-1-4-A", "run", BIAS.format("1-4-A"), "BIAS-pos-1.xyz", "bias-train", True),
    ("bias-1-4-B", "run", BIAS.format("1-4-B"), "BIAS-pos-1.xyz", "bias-train", True),
    ("bias-1-8-A", "run", BIAS.format("1-8-A"), "BIAS-pos-1.xyz", "bias-train", True),
    ("bias-1-4-T", "run", BIAS.format("1-4-T"), "BIAS-pos-1.xyz", "bias-test", False),
    ("na-1-1", "legacy", "1-1.xyz", None, "legacy", False),
    ("na-1-4", "legacy", "1-4.xyz", None, "legacy", False),
    ("na-1-8", "legacy", "1-8.xyz", None, "legacy", False),
]
SOURCE_LINE = re.compile(r"^(\S+): last (\d+) lines of (\S+) \(i = +(\d+),.*"
                         r"cubic cell ([\d.]+) A")


# ---------------------------------------------------------------- selection (pure)
def grid(first, last, stride=STRIDE):
    return list(range(first, last + 1, stride))


def evenly(items, k):
    """k items evenly spaced over a list, both ends kept; all of them if there are <= k."""
    n = len(items)
    if n <= k:
        return list(items)
    if k == 1:
        return [items[0]]
    return [items[int(math.floor(i * (n - 1) / (k - 1) + 0.5))] for i in range(k)]


def plan_steps(plan, steps):
    """{step: set} of the uniform selection of one source; steps = steps in the file."""
    if plan == "prod":
        out = {s: "pool" for s in grid(*PROD_POOL)}
        out.update({s: "test" for s in grid(*PROD_TEST)})
    elif plan == "bias-train":
        out = {s: "pool" for s in grid(*BIAS_STEPS)}
    elif plan == "bias-test":
        out = {s: "test" for s in grid(*BIAS_STEPS)}
    elif plan == "legacy":
        last = max(steps)
        pool = sorted(s for s in steps if s <= last - LEGACY_POOL_GAP)
        out = {s: "pool" for s in evenly(pool, LEGACY_POOL_FRAMES)}
        back, stride = LEGACY_TEST
        out.update({s: "test" for s in range(last - back, last, stride)})
    else:
        raise ValueError("unknown plan {}".format(plan))
    missing = sorted(s for s in out if s not in steps)
    if missing:
        raise ValueError("steps not in the file: {}{}".format(
            missing[:5], " ..." if len(missing) > 5 else ""))
    return out


def transfer_grid(plan):
    """Candidate steps of the transfer subset: pool steps on the 10 fs grid, off the 50 fs grid."""
    last = {"prod": PROD_POOL[1], "bias-train": BIAS_STEPS[1]}[plan]
    return [s for s in grid(TRANSFER_STRIDE, last, TRANSFER_STRIDE) if s % STRIDE]


def transfer_record(records):
    """The census record (h, R_NN, |delta|) that makes a frame a transfer candidate, or None:
    R_NN <= DELTA_RNN_MAX and |delta| < TRANSFER_DELTA; the smallest |delta| (then h) if several."""
    ok = [r for r in records if r[1] is not None and r[1] <= DELTA_RNN_MAX
          and r[2] < TRANSFER_DELTA]
    return min(ok, key=lambda r: (r[2], r[0])) if ok else None


def chunks(items, size):
    """Consecutive pieces of nearly equal length, none longer than size."""
    if not items:
        return []
    n = -(-len(items) // size)
    base, extra = divmod(len(items), n)
    out, start = [], 0
    for k in range(n):
        end = start + base + (1 if k < extra else 0)
        out.append(items[start:end])
        start = end
    return out


# ---------------------------------------------------------------- physical filter (pure)
def close_pairs(pos, cell, rc):
    """(i, j, d) for every pair i < j closer than rc (minimum image, cubic cell)."""
    nb = int(cell // rc)
    if nb < 3:
        for i in range(len(pos)):
            for j in range(i + 1, len(pos)):
                d = norm(mic(pos[i], pos[j], cell))
                if d < rc:
                    yield i, j, d
        return
    size = cell / nb
    bins = {}
    for i, p in enumerate(pos):
        bins.setdefault(tuple(int((x % cell) / size) % nb for x in p), []).append(i)
    shifts = [(a, b, c) for a in (-1, 0, 1) for b in (-1, 0, 1) for c in (-1, 0, 1)]
    for key, members in bins.items():
        for sh in shifts:
            other = bins.get(tuple((k + s) % nb for k, s in zip(key, sh)))
            if not other:
                continue
            for i in members:
                for j in other:
                    if j > i:
                        d = norm(mic(pos[i], pos[j], cell))
                        if d < rc:
                            yield i, j, d


def pair_kind(a, b):
    return tuple(sorted((a, b)))


def topology(els, pos, cell, acidic=()):
    """Bonds (i, j, kind) of one frame within BOND_MAX, acidic H left out."""
    skip = set(acidic)
    out = []
    for i, j, d in close_pairs(pos, cell, max(BOND_MAX.values())):
        k = pair_kind(els[i], els[j])
        if k in BOND_MAX and d <= BOND_MAX[k] and i not in skip and j not in skip:
            out.append((i, j, k))
    return out


def expected_bonds(els):
    """Bond counts from the formula: FSI from F, DMIm from C."""
    n_fsi, rem_f = divmod(els.count("F"), 2)
    n_base, rem_c = divmod(els.count("C"), 5)
    if rem_f or rem_c:
        raise ValueError("{} F and {} C do not make whole FSI and DMIm".format(
            els.count("F"), els.count("C")))
    out = {k: v * n_fsi for k, v in PER_FSI.items()}
    out.update({k: v * n_base for k, v in PER_BASE.items()})
    return out


def bond_counts(topo):
    out = {k: 0 for k in BOND_MAX}
    for _, _, k in topo:
        out[k] += 1
    return out


def check_frame(els, pos, cell, topo):
    """Failure strings of the physical filter for one frame (empty: passes)."""
    fails = []
    for i, j, k in topo:
        d = norm(mic(pos[i], pos[j], cell))
        if d > BOND_MAX[k]:
            fails.append("bond {}-{} {}-{} {:.3f} A > {}".format(
                k[0], k[1], i + 1, j + 1, d, BOND_MAX[k]))
    bound, short = set(), []
    for i, j, d in close_pairs(pos, cell, H_HEAVY_MAX):
        if d < MIN_DIST:
            short.append((d, i, j))
        for h, x in ((i, j), (j, i)):
            if els[h] == "H" and els[x] in HEAVY:
                bound.add(h)
    for h in (i for i, e in enumerate(els) if e == "H"):
        if h not in bound:
            fails.append("H {} has no heavy atom within {} A".format(h + 1, H_HEAVY_MAX))
    for d, i, j in sorted(short):
        fails.append("atoms {} {} at {:.3f} A < {}".format(i + 1, j + 1, d, MIN_DIST))
    return fails


# ---------------------------------------------------------------- files
def sha256(path):
    h = hashlib.sha256()
    with open(str(path), "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def index_xyz(path):
    """(atoms, {step: byte offset}, duplicates) of a multi-frame xyz; the last copy of a
    repeated step is kept (the one the restarted run continues from)."""
    offsets, dups, nat = {}, 0, None
    with open(str(path), "rb") as f:
        while True:
            off = f.tell()
            first = f.readline()
            if not first:
                break
            if not first.strip():
                continue
            n = int(first.split()[0])
            if nat is None:
                nat = n
            elif n != nat:
                raise ValueError("{}: frame at byte {} has {} atoms, not {}".format(
                    path, off, n, nat))
            m = HEADER.match(f.readline().decode())
            if not m:
                raise ValueError("{}: no 'i = ...' header at byte {}".format(path, off))
            if not all(f.readline().endswith(b"\n") for _ in range(n)):
                raise ValueError("{}: truncated frame at byte {}".format(path, off))
            step = int(m.group(1))
            dups += step in offsets
            offsets[step] = off
    return nat, offsets, dups


def read_frame(path, offset):
    """(elements, positions) of the frame at a byte offset."""
    with open(str(path), "rb") as f:
        f.seek(offset)
        nat = int(f.readline().split()[0])
        f.readline()
        rows = [f.readline().decode().split() for _ in range(nat)]
    if any(len(r) < 4 for r in rows):
        raise ValueError("{}: short frame at byte {}".format(path, offset))
    return [symbol(r[0]) for r in rows], [[float(x) for x in r[1:4]] for r in rows]


def coords_text(els, pos):
    """CP2K &COORD lines, as src/prep_label_test.py writes them."""
    return "".join("  {:<2s} {:16.6f} {:16.6f} {:16.6f}\n".format(e, *r)
                   for e, r in zip(els, pos))


def cell_text(cell):
    return "ABC {0:.4f} {0:.4f} {0:.4f}\n".format(cell)


def acidic_of(seed_run):
    return [p["h_index_out"] for p in
            json.loads((ROOT / seed_run / "seed.json").read_text())["pairs"]]


def legacy_sources():
    """{final-frame name: (trajectory path, last step, cell)} from SOURCE.txt."""
    out = {}
    for line in (FINAL_FRAMES / "SOURCE.txt").read_text().splitlines():
        m = SOURCE_LINE.match(line)
        if m:
            out[m.group(1)] = (Path(m.group(3)), int(m.group(4)), float(m.group(5)))
    return out


def load_source(entry, legacy):
    """dict with the file, its index, cell, acidic H and composition of one source."""
    name, kind, where, xyz_name, plan, transfer = entry
    if kind == "run":
        run = ROOT / where
        info = json.loads((run / "RUN_INFO.json").read_text())
        if "seed_run" in info.get("source", {}):
            seed_run = info["source"]["seed_run"]
        elif "run" in info.get("source", {}):
            hot = json.loads((ROOT / info["source"]["run"] / "RUN_INFO.json").read_text())
            seed_run = hot["source"]["seed_run"]
        else:
            seed_run = where
        xyz, cell, acidic = run / xyz_name, info["cell_A"], acidic_of(seed_run)
        comp, label = info["composition"], "label_hplus.inp"
        shown = str(xyz.relative_to(ROOT))
    else:
        path, last, cell = legacy[where]
        final = FINAL_FRAMES / where
        xyz, acidic, label, shown = path, [], "label_na.inp", str(path)
        comp = "NaFSI:DMIm " + where[:-4].replace("-", ":")
    nat, offsets, dups = index_xyz(xyz)
    if kind == "legacy":
        if max(offsets) != last:
            raise SystemExit("refusing: {} ends at step {}, SOURCE.txt says {}".format(
                xyz, max(offsets), last))
        with open(str(xyz), "rb") as f:
            f.seek(offsets[last])
            tail = f.read()
        if hashlib.sha256(tail).hexdigest() != sha256(final):
            raise SystemExit("refusing: last frame of {} differs from {}".format(xyz, final))
    return {"name": name, "kind": kind, "plan": plan, "transfer": transfer, "xyz": xyz,
            "shown": shown, "nat": nat, "offsets": offsets, "dups": dups, "cell": cell,
            "acidic": acidic, "composition": comp, "label": label,
            "seed_run": seed_run if kind == "run" else None}


def select(src):
    """Selected frames of one source: list of dicts (step, set, filter, transfer)."""
    xyz, cell, offsets = src["xyz"], src["cell"], src["offsets"]
    first = min(offsets)
    els, pos0 = read_frame(xyz, offsets[first])
    if any(els[h] != "H" for h in src["acidic"]):
        raise SystemExit("refusing: an acidic index of seed.json is not an H")
    topo = topology(els, pos0, cell, src["acidic"])
    want, got = expected_bonds(els), bond_counts(topo)
    if got != want:
        raise SystemExit("refusing: {} step {} bonds {} differ from the formula {}".format(
            src["name"], first, fmt_bonds(got), fmt_bonds(want)))
    try:
        chosen = plan_steps(src["plan"], set(offsets))
    except ValueError as e:
        raise SystemExit("refusing: {}: {}".format(src["name"], e))
    extra, n_cand = {}, 0
    if src["transfer"]:
        heavy = [i for i, e in enumerate(els) if e in HEAVY]
        n3 = find_n3(list(zip(els, pos0)), cell, N3_BOND)
        if len(n3) * 5 != els.count("C"):
            raise SystemExit("refusing: {} N3 for {} C".format(len(n3), els.count("C")))
        cands = []
        for s in transfer_grid(src["plan"]):
            if s not in offsets:
                raise SystemExit("refusing: {}: no step {}".format(src["name"], s))
            _, pos = read_frame(xyz, offsets[s])
            rec = transfer_record(census_frame(pos, src["acidic"], n3, heavy, cell))
            if rec:
                cands.append((s, rec))
        n_cand = len(cands)
        for s, (h, rnn, dl) in evenly(cands, TRANSFER_MAX):
            chosen[s] = "transfer"
            extra[s] = {"H": h + 1, "R_NN_A": round(rnn, 4), "abs_delta_A": round(dl, 4)}
    frames = []
    for s in sorted(chosen):
        e, pos = read_frame(xyz, offsets[s])
        if e != els:
            raise SystemExit("refusing: {} step {}: element order changed".format(xyz, s))
        fr = {"step": s, "set": chosen[s], "filter": check_frame(els, pos, cell, topo)}
        if s in extra:
            fr["transfer"] = extra[s]
        fr["_pos"] = pos
        frames.append(fr)
    return {"els": els, "topo_step": first, "bonds": fmt_bonds(got),
            "transfer_candidates": n_cand if src["transfer"] else None, "frames": frames}


def fmt_bonds(counts):
    return {"{}-{}".format(*k): v for k, v in sorted(counts.items())}


def reuse_of(src, step, coords, cell, label_text):
    """Path of a Phase 0a R output that is this frame's label, or None. Refuses a Phase 0a
    frame of the same source and step whose input, geometry or output does not qualify."""
    for info_path in sorted(PHASE0A.glob("F*/RUN_INFO.json")):
        info = json.loads(info_path.read_text())
        s = info.get("source", {})
        if (s.get("run"), s.get("file"), s.get("step")) != (
                str(src["xyz"].parent.relative_to(ROOT)) if src["kind"] == "run" else None,
                src["xyz"].name, step):
            continue
        d = info_path.parent
        problems = []
        if s.get("file_sha256") != src["sha256"]:
            problems.append("source checksum differs")
        if (write_label_input.force_eval_block((d / "R.inp").read_text())
                != write_label_input.force_eval_block(label_text)):
            problems.append("R.inp FORCE_EVAL differs from the label input")
        if (d / "coords.inc").read_text() != coords:
            problems.append("coords.inc differs")
        if (d / "cell.inc").read_text() != cell:
            problems.append("cell.inc differs")
        out = (d / "R.out").read_text(errors="replace") if (d / "R.out").exists() else ""
        if "PROGRAM ENDED AT" not in out or "SCF run converged" not in out \
                or "NOT converged" in out:
            problems.append("R.out has not ended converged")
        if problems:
            raise SystemExit("refusing: {} matches {} step {} but: {}".format(
                d, src["name"], step, "; ".join(problems)))
        return d / "R.out"
    return None


# ---------------------------------------------------------------- main
def parse_layout(text, partitions):
    parts = text.split(":")
    if len(parts) != 4:
        raise SystemExit("--layout {}: expected NODE:PARTITION:NTASKS:CPT".format(text))
    node, part, ntasks, cpt = parts
    if part not in partitions:
        raise SystemExit("--layout {}: unknown partition {}".format(text, part))
    if not (ntasks.isdigit() and cpt.isdigit() and int(ntasks) > 0 and int(cpt) > 0):
        raise SystemExit("--layout {}: NTASKS and CPT must be positive integers".format(text))
    return node, part, int(ntasks), int(cpt)


def counts_line(name, sel):
    c = {}
    for fr in sel["frames"]:
        key = fr["set"] + (" dropped" if fr["filter"] else "")
        c[key] = c.get(key, 0) + 1
    cand = sel["transfer_candidates"]
    return "{}: {}{}".format(name, ", ".join("{} {}".format(k, v) for k, v in sorted(c.items())),
                             "" if cand is None else "; transfer candidates {}".format(cand))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true",
                    help="select and filter, print the counts, write nothing")
    ap.add_argument("--layout", action="append", default=[],
                    metavar="NODE:PARTITION:NTASKS:CPT", help="one job script per node")
    ap.add_argument("--chunk", type=int, default=CHUNK, help="frames per job")
    ap.add_argument("--only", nargs="*", help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    machine = machine_config.detect(ROOT)
    cfg = machine_config.load(machine, ROOT)
    if not a.check:
        if not a.layout:
            raise SystemExit("--layout is required (the owner's node layouts)")
        if a.only:
            raise SystemExit("--only works with --check")
        if git("status", "--porcelain"):
            raise SystemExit("refusing: uncommitted changes (runs record a clean commit)")
        if RUNS_DIR.exists():
            raise SystemExit("refusing: {} exists".format(RUNS_DIR))
        module = cfg["modules"]["cp2k"]
        if module == "unknown":
            raise SystemExit("refusing: CP2K module unknown for {}".format(machine))
        layouts = [parse_layout(t, cfg["partitions"]) for t in a.layout]
    if a.chunk < 1:
        raise SystemExit("--chunk must be >= 1")
    labels = {}
    for name, with_na in write_label_input.VARIANTS.items():
        text = (LABEL_INPUTS / name).read_text()
        if text != write_label_input.text(with_na):
            raise SystemExit("refusing: {} differs from src/write_label_input.py".format(name))
        labels[name] = text
    legacy = legacy_sources()
    entries = [e for e in SOURCES if not a.only or e[0] in a.only]
    done = []
    for entry in entries:
        src = load_source(entry, legacy)
        src["sha256"] = sha256(src["xyz"])
        sel = select(src)
        print(counts_line(src["name"], sel), flush=True)
        for fr in sel["frames"]:
            if fr["filter"]:
                print("  step {} dropped: {}".format(fr["step"], "; ".join(fr["filter"][:3])))
        done.append((src, sel))
    total = {}
    for _, sel in done:
        for fr in sel["frames"]:
            key = (fr["set"], bool(fr["filter"]))
            total[key] = total.get(key, 0) + 1
    print("total: " + ", ".join("{}{} {}".format(s, " dropped" if f else "", n)
                                for (s, f), n in sorted(total.items())))
    if a.check:
        return 0
    commit = git("rev-parse", "HEAD")
    RUNS_DIR.mkdir(parents=True)
    (RUNS_DIR / "chunks").mkdir()
    chunk_info, n_reused = {}, 0
    for src, sel in done:
        sdir = RUNS_DIR / src["name"]
        sdir.mkdir()
        label_text, cell = labels[src["label"]], cell_text(src["cell"])
        to_run, frames_info = [], []
        for fr in sel["frames"]:
            rec = {k: v for k, v in fr.items() if k != "_pos"}
            if not fr["filter"]:
                fdir = sdir / "s{:06d}".format(fr["step"])
                fdir.mkdir()
                coords = coords_text(sel["els"], fr["_pos"])
                (fdir / "label.inp").write_text(label_text)
                (fdir / "coords.inc").write_text(coords)
                (fdir / "cell.inc").write_text(cell)
                rec["dir"] = str(fdir.relative_to(RUNS_DIR))
                old = reuse_of(src, fr["step"], coords, cell, label_text)
                if old:
                    shutil.copyfile(str(old), str(fdir / "label.out"))
                    rec["reused_from"] = {"file": str(old.relative_to(ROOT)),
                                          "sha256": sha256(old)}
                    n_reused += 1
                else:
                    to_run.append(rec["dir"])
            frames_info.append(rec)
        pieces = chunks(to_run, a.chunk)
        for k, piece in enumerate(pieces, 1):
            cname = "{}-{:02d}".format(src["name"], k)
            (RUNS_DIR / "chunks" / (cname + ".txt")).write_text("\n".join(piece) + "\n")
            chunk_info[cname] = len(piece)
        info = {"commit": commit, "source": src["name"], "composition": src["composition"],
                "file": src["shown"], "file_sha256": src["sha256"],
                "frames_in_file": len(src["offsets"]), "first_step": min(src["offsets"]),
                "last_step": max(src["offsets"]), "duplicate_steps": src["dups"],
                "cell_A": src["cell"], "seed_run": src["seed_run"],
                "acidic_H_1based": [h + 1 for h in src["acidic"]],
                "label_input": "inputs/labels/" + src["label"],
                "label_input_sha256": hashlib.sha256(label_text.encode()).hexdigest(),
                "topology_step": sel["topo_step"], "bonds": sel["bonds"],
                "transfer_candidates": sel["transfer_candidates"],
                "chunks": ["{}-{:02d}".format(src["name"], k) for k in range(1, len(pieces) + 1)],
                "frames": frames_info}
        (sdir / "RUN_INFO.json").write_text(json.dumps(info, indent=1) + "\n")
    template = TEMPLATE.read_text()
    jobs = {}
    for node, part, ntasks, cpt in layouts:
        path = RUNS_DIR / "job-{}.sh".format(node)
        path.write_text(fill(template, {"NODE": node, "PARTITION": part, "NTASKS": ntasks,
                                        "CPT": cpt, "MODULE": module}))
        jobs[path.name] = {"node": node, "partition": part,
                           "layout": "{} MPI x {} threads".format(ntasks, cpt),
                           "sha256": sha256(path)}
    top = {"commit": commit, "created": datetime.datetime.now().isoformat(timespec="seconds"),
           "machine": machine, "cp2k_module": module, "doc": "docs/phase1-dataset.md",
           "label_inputs_sha256": {n: hashlib.sha256(t.encode()).hexdigest()
                                   for n, t in sorted(labels.items())},
           "selection": {"stride_steps": STRIDE, "prod_pool": PROD_POOL, "prod_test": PROD_TEST,
                         "bias_steps": BIAS_STEPS, "legacy_pool_frames": LEGACY_POOL_FRAMES,
                         "legacy_pool_gap": LEGACY_POOL_GAP, "legacy_test": LEGACY_TEST,
                         "transfer_stride": TRANSFER_STRIDE, "transfer_max": TRANSFER_MAX,
                         "transfer_rnn_max_A": DELTA_RNN_MAX,
                         "transfer_abs_delta_lt_A": TRANSFER_DELTA},
           "filter": {"bond_max_A": fmt_bonds(BOND_MAX), "h_heavy_max_A": H_HEAVY_MAX,
                      "min_dist_A": MIN_DIST},
           "counts": {"{}{}".format(s, " dropped" if f else ""): n
                      for (s, f), n in sorted(total.items())},
           "reused": n_reused, "to_run": sum(chunk_info.values()),
           "chunk_size": a.chunk, "chunks": chunk_info, "jobs": jobs}
    (RUNS_DIR / "RUN_INFO.json").write_text(json.dumps(top, indent=1) + "\n")
    print("{}: {} frames to run in {} chunks, {} reused; job scripts {}".format(
        RUNS_DIR, top["to_run"], len(chunk_info), n_reused, " ".join(sorted(jobs))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
