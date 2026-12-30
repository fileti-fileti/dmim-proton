#!/usr/bin/env python3
"""Training data of model 0 and its learning curve (docs/mlip-validation.md, M2, M3, M5).

Reads the extracted labels (src/extract_labels.py): DATASETS, training side only (pool and
transfer); a test frame is never read into an output.
- Valid (M3), per source: the last 10 % of its pool frames by step (at least 2), and every
  transfer frame whose step lies between the first and the last step of that block.
- Train (M5), per source: the other pool and transfer frames, by step; subsets of every
  frame (f100), every 2nd (f050) and every 4th (f025), each from the first frame, so nested.
- Epochs (M5): f100 runs FULL_EPOCHS; a subset gets the epochs that fit in the same
  optimizer steps (batch BATCH, incomplete last batch dropped [Inf, not checked in MACE]).
  MACE counts patience in epochs, so patience and scheduler_patience (PATIENCE at f100) are
  multiplied by 2 (f050) and 4 (f025): about the same number of steps in every run.

--check prints the split and checks configs/mace/dmim_m0*.yaml (equal except name,
train_file, max_num_epochs and the two patiences, which must be as above), writes nothing. --out DIR also writes
train_f100/f050/f025.extxyz, valid.extxyz, MANIFEST.json and SHA256SUMS (read by
scripts/prep_mace_train.py); it refuses a dirty tree and an existing DIR. Both refuse a data
file whose checksum or frame count differs from its manifest. Frames are copied as they are.
Standard library only; Python >= 3.6.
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
from label_test_report import git, sha256  # noqa: E402
from prep_mace_train import get, read_flat_yaml  # noqa: E402

DATASETS = (ROOT / "data" / "phase1-labels-v2", ROOT / "data" / "phase1-labels-im")
CONFIG_DIR = ROOT / "configs" / "mace"
CONFIGS = {"f100": "dmim_m0.yaml", "f050": "dmim_m0_f050.yaml", "f025": "dmim_m0_f025.yaml"}
SUBSETS = (("f100", 1), ("f050", 2), ("f025", 4))
VALID_DIV, VALID_MIN = 10, 2
FULL_EPOCHS, BATCH = 150, 2
PATIENCE = {"patience": 40, "scheduler_patience": 10}   # epochs, at f100 (M4)
VARY = ("name", "train_file", "max_num_epochs") + tuple(PATIENCE)
HEAD = re.compile(r'config_type=(\S+) set=(\S+) step=(\d+) .*?frame="([^"]+)"')


def read_frames(path):
    """[{source, set, step, frame, text}] of one extxyz written by src/extract_labels.py."""
    lines, out, i = path.read_text().split("\n"), [], 0
    while i < len(lines) and lines[i].strip():
        n = int(lines[i])
        m = HEAD.search(lines[i + 1])
        block = lines[i:i + n + 2]
        if not m or len(block) != n + 2 or not block[-1].strip():
            raise SystemExit("refusing: {}:{}: not a labelled frame".format(path, i + 1))
        out.append({"source": m.group(1), "set": m.group(2), "step": int(m.group(3)),
                    "frame": m.group(4), "text": "\n".join(block) + "\n"})
        i += n + 2
    return out


def load(datasets):
    """Training-side frames of every dataset, and what was read (for the manifest)."""
    frames, used = [], []
    for d in datasets:
        man = json.loads((d / "MANIFEST.json").read_text())
        for name, rec in sorted(man["files"].items()):
            if name.endswith(".test.extxyz"):
                continue
            if sha256(d / name) != rec["sha256"]:
                raise SystemExit("refusing: {} differs from its manifest".format(d / name))
            fs = read_frames(d / name)
            if len(fs) != rec["frames"]:
                raise SystemExit("refusing: {}: {} frames, manifest {}".format(
                    d / name, len(fs), rec["frames"]))
            frames += fs
        used.append({"dir": str(d.resolve()), "commit": man["commit"],
                     "manifest_sha256": sha256(d / "MANIFEST.json")})
    bad = [f["frame"] for f in frames if f["set"] not in ("pool", "transfer")]
    if bad:
        raise SystemExit("refusing: not training side: {}".format(", ".join(bad[:5])))
    if len(set(f["frame"] for f in frames)) != len(frames):
        raise SystemExit("refusing: a frame appears twice")
    return frames, used


def split(frames):
    """({"valid": [...], "f100": ..., "f050": ..., "f025": ...}, per-source rows)."""
    out = {"valid": []}
    out.update((k, []) for k, _ in SUBSETS)
    rows = []
    for src in sorted(set(f["source"] for f in frames)):
        fs = sorted((f for f in frames if f["source"] == src), key=lambda f: f["step"])
        pool = [f for f in fs if f["set"] == "pool"]
        block = pool[-max(VALID_MIN, len(pool) // VALID_DIV):]
        if len(block) == len(pool):
            raise SystemExit("refusing: {}: no pool frame left to train on".format(src))
        lo, hi = block[0]["step"], block[-1]["step"]
        valid = [f for f in fs if lo <= f["step"] <= hi]
        train = [f for f in fs if not lo <= f["step"] <= hi]
        out["valid"] += valid
        for key, every in SUBSETS:
            out[key] += train[::every]
        rows.append({"source": src, "valid_steps": [lo, hi], "valid_pool": len(block),
                     "valid_transfer": len(valid) - len(block),
                     "train": {k: len(train[::n]) for k, n in SUBSETS}})
    return out, rows


def epochs(sets):
    """{subset: epochs} for the optimizer steps of FULL_EPOCHS epochs of f100."""
    steps = FULL_EPOCHS * (len(sets["f100"]) // BATCH)
    return {k: steps // (len(sets[k]) // BATCH) for k, _ in SUBSETS}


def check_configs(want, config_dir):
    """The three configs: same keys and values, except VARY; those as the split asks."""
    base, every = None, dict(SUBSETS)
    for key, name in sorted(CONFIGS.items(), reverse=True):
        path = config_dir / name
        ent = read_flat_yaml(path.read_text(), str(path))
        rest = {k: v for k, v, _ in ent
                if k and k not in VARY}
        if get(ent, "name") != path.stem:
            raise SystemExit("refusing: {}: name is not {}".format(path, path.stem))
        if Path(get(ent, "train_file")).name != "train_{}.extxyz".format(key):
            raise SystemExit("refusing: {}: train_file is not {}".format(path, key))
        if get(ent, "max_num_epochs") != str(want[key]):
            raise SystemExit("refusing: {}: max_num_epochs {}, the split gives {}".format(
                path, get(ent, "max_num_epochs"), want[key]))
        for k, n in PATIENCE.items():
            if get(ent, k) != str(n * every[key]):
                raise SystemExit("refusing: {}: {} {}, expected {}".format(
                    path, k, get(ent, k), n * every[key]))
        base = rest if base is None else base
        if rest != base:
            raise SystemExit("refusing: {} differs from {} beyond {}".format(
                path, CONFIGS["f100"], ", ".join(VARY)))
    if base["batch_size"] != str(BATCH):
        raise SystemExit("refusing: batch_size {} != {}".format(base["batch_size"], BATCH))


def summary(sets, rows, ep):
    L = ["source        valid steps      valid (pool+transfer)   train f100/f050/f025"]
    for r in rows:
        L.append("{:<12s}  {:>6d}-{:<6d}    {:>3d} + {:<3d}                {:>4d}/{:>3d}/{:>3d}".format(
            r["source"], r["valid_steps"][0], r["valid_steps"][1], r["valid_pool"],
            r["valid_transfer"], *[r["train"][k] for k, _ in SUBSETS]))
    L.append("total: valid {}; ".format(len(sets["valid"])) + ", ".join(
        "{} {} frames, {} epochs, {} steps".format(
            k, len(sets[k]), ep[k], ep[k] * (len(sets[k]) // BATCH)) for k, _ in SUBSETS))
    return "\n".join(L)


def write(out, sets, rows, ep, used, commit):
    out.mkdir(parents=True)
    files = {}
    for key in ["valid"] + [k for k, _ in SUBSETS]:
        name = "valid.extxyz" if key == "valid" else "train_{}.extxyz".format(key)
        (out / name).write_text("".join(f["text"] for f in sets[key]))
        files[name] = {"frames": len(sets[key]), "sha256": sha256(out / name),
                       "frame_ids": [f["frame"] for f in sets[key]]}
    (out / "MANIFEST.json").write_text(json.dumps({
        "commit": commit, "created": datetime.datetime.now().isoformat(timespec="seconds"),
        "doc": "docs/mlip-validation.md", "script": "src/prep_train_data.py",
        "datasets": used, "sources": rows, "max_num_epochs": ep, "batch_size": BATCH,
        "patience": {k: {p: n * e for p, n in PATIENCE.items()} for k, e in SUBSETS},
        "files": files}, indent=1) + "\n")
    (out / "SHA256SUMS").write_text("".join("{}  {}\n".format(sha256(out / n), n)
                                            for n in sorted(files) + ["MANIFEST.json"]))


def main(argv=None, datasets=DATASETS, config_dir=CONFIG_DIR):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--check", action="store_true", help="print the split, write nothing")
    g.add_argument("--out", help="write the training files to this new dir")
    a = ap.parse_args(argv)
    if a.out:
        if git("status", "--porcelain"):
            raise SystemExit("refusing: uncommitted changes (the manifest records a clean "
                             "commit)")
        if Path(a.out).exists():
            raise SystemExit("refusing: {} exists".format(a.out))
    frames, used = load(datasets)
    sets, rows = split(frames)
    ep = epochs(sets)
    print(summary(sets, rows, ep))
    check_configs(ep, config_dir)
    print("configs: ok")
    if a.out:
        write(Path(a.out), sets, rows, ep, used, git("rev-parse", "HEAD"))
        print("{}: 4 extxyz files, MANIFEST.json, SHA256SUMS".format(a.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
