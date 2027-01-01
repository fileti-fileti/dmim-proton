#!/usr/bin/env python3
"""Test errors of the MACE models: G1 (ID-2) and the learning curve (ID-1).

Definitions and rules: docs/mlip-validation.md, "Reading rule" (fixed 2026-12-24). Reads the
test files of the label datasets (--ref DIR: every *.test.extxyz of its MANIFEST.json, sha256
checked) and, per model, the mace_eval_configs output on those same frames (--model NAME=FILE,
MACE_energy, MACE_forces, and MACE_stress if --compute_stress was used). The frames of FILE
must be exactly the test frames, with their labels. Per model it prints, against REF_*:
- RMSE of the force components (meV/A): all atoms; transferable H (H whose nearest heavy atom
  is an N); each element. In the Im set every N-H counts, N1-H included;
- energy per atom (meV/atom): RMSE and mean error (a constant offset per composition cancels
  in the dynamics); stress RMSE (GPa), reported only;
- one row per source (config_type), one for G1's pool (every HFSI:DMIm test frame) and one for
  its frames near the transfer (an H+ with R_NN <= 2.8 A and |delta| < 0.2 A, definitions of
  src/dimer_census.py), reported only.
G1: pool RMSE <= 60 meV/A (all atoms) and <= 80 meV/A (transferable H). With the models f050
and f100, ID-1: "still improving at 100 %" if RMSE(f050) - RMSE(f100) > 0.10 x RMSE(f100), all
atoms of the pool. Test errors are computed once, after the three trainings.
Standard library only; Python >= 3.6.
"""
import argparse
import json
import math
import re
import sys
from collections import OrderedDict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from dimer_census import DELTA_RNN_MAX, HEAVY, N3_BOND, census_frame  # noqa: E402
from extract_labels import GPA_EV_A3, VOIGT  # noqa: E402
from label_test_report import sha256  # noqa: E402
from swap_na_h import find_n3, mic, norm  # noqa: E402

G1_ALL, G1_H = 60.0, 80.0    # meV/A (M7)
ID1_FRACTION = 0.10
DELTA_NEAR = 0.2             # A
REF_TOL = 1e-6               # eV, eV/A: labels in the model file vs the test file
ELEMENTS = ("C", "H", "N", "O", "F", "S", "Na")
POOL, NEAR = "G1 pool", "near transfer"
INFO = re.compile(r'(\w+)=(?:"([^"]*)"|(\S+))')


# ---------------------------------------------------------------- files
def read_extxyz(path):
    """Frames as {"info": {key: text}, "species": [...], "<column>": [[floats], ...]}."""
    out = []
    with open(str(path)) as f:
        for line in f:
            if not line.strip():
                continue
            nat = int(line)
            info = {k: a or b for k, a, b in INFO.findall(f.readline())}
            cols, i = [], 0
            p = info["Properties"].split(":")
            for name, _, n in zip(p[0::3], p[1::3], p[2::3]):
                cols.append((name, i, i + int(n)))
                i += int(n)
            rows = [f.readline().split() for _ in range(nat)]
            if any(len(r) != i for r in rows):
                raise SystemExit("refusing: {}: {}: rows without {} columns".format(
                    path, info.get("frame"), i))
            fr = {"info": info}
            for name, a, b in cols:
                fr[name] = ([r[a] for r in rows] if name == "species" else
                            [[float(x) for x in r[a:b]] for r in rows])
            out.append(fr)
    return out


def read_refs(dirs):
    """{frame: test frame} over the datasets, files checked against their MANIFEST.json."""
    refs = OrderedDict()
    for d in map(Path, dirs):
        files = json.loads((d / "MANIFEST.json").read_text())["files"]
        names = sorted(n for n in files if n.endswith(".test.extxyz"))
        if not names:
            raise SystemExit("refusing: {}: no test file in MANIFEST.json".format(d))
        for n in names:
            if sha256(d / n) != files[n]["sha256"]:
                raise SystemExit("refusing: {}: sha256 differs from MANIFEST.json".format(d / n))
            for fr in read_extxyz(d / n):
                if fr["info"]["set"] != "test" or fr["info"]["frame"] in refs:
                    raise SystemExit("refusing: {}: {}: not a test frame, or repeated".format(
                        d / n, fr["info"]["frame"]))
                refs[fr["info"]["frame"]] = fr
    return refs


def read_model(path, refs):
    """{frame: {"energy", "forces", "stress" or None}}; the same frames and labels as refs."""
    out = {}
    for fr in read_extxyz(path):
        name = fr["info"].get("frame")
        if name not in refs or name in out:
            raise SystemExit("refusing: {}: {}: not a test frame, or repeated".format(path, name))
        ref = refs[name]
        same = fr["species"] == ref["species"] and \
            abs(float(fr["info"]["REF_energy"]) - float(ref["info"]["REF_energy"])) <= REF_TOL \
            and all(abs(a - b) <= REF_TOL for u, v in zip(fr["REF_forces"], ref["REF_forces"])
                    for a, b in zip(u, v))
        if not same:
            raise SystemExit("refusing: {}: {}: atoms or labels differ from the test file".format(
                path, name))
        s = fr["info"].get("MACE_stress")
        m = {"energy": float(fr["info"]["MACE_energy"]), "forces": fr["MACE_forces"],
             "stress": voigt(s) if s else None}
        if not all(math.isfinite(x) for x in
                   [m["energy"]] + [x for row in m["forces"] for x in row] + (m["stress"] or [])):
            raise SystemExit("refusing: {}: {}: non-finite model output".format(path, name))
        out[name] = m
    if len(out) != len(refs):
        raise SystemExit("refusing: {}: {} of the {} test frames missing".format(
            path, len(refs) - len(out), len(refs)))
    return out


def voigt(text):
    """xx yy zz yz xz xy from the 3x3 tensor as ASE writes it: '_JSON [[..], [..], [..]]'."""
    if not text.startswith("_JSON "):
        raise SystemExit("refusing: MACE_stress is not a _JSON 3x3 tensor: {}".format(text[:40]))
    s = json.loads(text[len("_JSON "):])
    return [0.5 * (s[i][j] + s[j][i]) for i, j in VOIGT]


# ---------------------------------------------------------------- geometry
def describe(fr, n3):
    """({"all", "H+", element: atom indices}, H+ off N, near the transfer?) of a test frame."""
    els, pos = fr["species"], fr["pos"]
    cell = float(fr["info"]["Lattice"].split()[0])
    heavy = [i for i, e in enumerate(els) if e in HEAVY]
    on_n, off = [], []
    for h in (i for i, e in enumerate(els) if e == "H"):
        host = min(heavy, key=lambda k: norm(mic(pos[h], pos[k], cell)))
        if els[host] == "N":
            on_n.append(h)
        elif els[host] != "C":
            off.append(h)
    idx = {"all": range(len(els)), "H+": on_n}
    idx.update((e, [i for i, x in enumerate(els) if x == e]) for e in ELEMENTS)
    near = False
    if in_pool(fr):
        acidic = sorted(on_n + off)
        if 2 * len(acidic) != els.count("S"):
            raise SystemExit("refusing: {}: {} H+ for {} S".format(
                fr["info"]["frame"], len(acidic), els.count("S")))
        if len(n3) > len(acidic):     # 1:1 has no neutral DMIm
            near = any(r is not None and r <= DELTA_RNN_MAX and d < DELTA_NEAR
                       for _, r, d in census_frame(pos, acidic, n3, heavy, cell))
    return idx, len(off), near


def in_pool(fr):
    return fr["info"]["composition"].startswith("HFSI:DMIm ")


def describe_all(refs):
    """{frame: describe()}; the N3 are found once per source."""
    out, n3 = {}, {}
    for name, fr in refs.items():
        src = fr["info"]["config_type"]
        if src not in n3:
            cell = float(fr["info"]["Lattice"].split()[0])
            n3[src] = find_n3(list(zip(fr["species"], fr["pos"])), cell, N3_BOND)
        out[name] = describe(fr, n3[src])
    return out


# ---------------------------------------------------------------- errors
def rmse(x):
    return math.sqrt(sum(v * v for v in x) / len(x)) if x else None


def errors(refs, desc, model):
    """{group: {"frames", "F": {subset: RMSE}, "E", "E_mean", "S"}}; sources, pool, near."""
    groups = OrderedDict()
    for name, fr in refs.items():
        groups.setdefault(fr["info"]["config_type"], []).append(name)
    groups[POOL] = [n for n, fr in refs.items() if in_pool(fr)]
    groups[NEAR] = [n for n in groups[POOL] if desc[n][2]]
    res = OrderedDict()
    for g, names in groups.items():
        df = {k: [] for k in ("all", "H+") + ELEMENTS}
        de, ds = [], []
        for n in names:
            ref, m = refs[n], model[n]
            d = [[1000.0 * (a - b) for a, b in zip(u, v)]
                 for u, v in zip(m["forces"], ref["REF_forces"])]
            for k, idx in desc[n][0].items():
                df[k].extend(x for i in idx for x in d[i])
            de.append(1000.0 * (m["energy"] - float(ref["info"]["REF_energy"])) / len(d))
            if m["stress"]:
                r = [float(x) for x in ref["info"]["REF_stress"].split()]
                ds.extend((a - b) / GPA_EV_A3 for a, b in zip(m["stress"], r))
        res[g] = {"frames": len(names), "F": {k: rmse(v) for k, v in df.items()},
                  "E": rmse(de), "E_mean": sum(de) / len(de) if de else None, "S": rmse(ds)}
    return res


def g1(res):
    f = res[POOL]["F"]
    return f["all"] <= G1_ALL and f["H+"] <= G1_H


def still_improving(rmse50, rmse100):
    return rmse50 - rmse100 > ID1_FRACTION * rmse100


# ---------------------------------------------------------------- report
def num(x, decimals=2):
    return "{:>8s}".format("-" if x is None else "{:.{}f}".format(x, decimals))


def report(refs, desc, models):
    """Prints the tables and the rules; returns {model: errors()}."""
    print("test frames: {}; H+ off N (not in the H+ column): {}".format(
        len(refs), sum(d[1] for d in desc.values())))
    cols = ("all", "H+") + ELEMENTS
    width = max(len(g) for g in [NEAR] + [fr["info"]["config_type"] for fr in refs.values()])
    out = OrderedDict()
    for name, model in models.items():
        res = out[name] = errors(refs, desc, model)
        print("\nmodel {}: force RMSE (meV/A) | energy RMSE, mean (meV/atom) | stress RMSE (GPa)"
              .format(name))
        print("{:{}s} frames".format("set", width) + "".join("{:>8s}".format(c) for c in cols) +
              " |{:>8s}{:>8s} |{:>8s}".format("E", "mean", "stress"))
        for g, r in res.items():
            print("{:{}s} {:6d}".format(g, width, r["frames"]) +
                  "".join(num(r["F"][c]) for c in cols) + " |" + num(r["E"]) +
                  num(r["E_mean"]) + " |" + num(r["S"], 3))
        f = res[POOL]["F"]
        print("G1 {}: all atoms {:.2f} (<= {:g}), transferable H {:.2f} (<= {:g}): {}".format(
            name, f["all"], G1_ALL, f["H+"], G1_H, "pass" if g1(res) else "fail"))
    if "f050" in out and "f100" in out:
        a, b = (out[k][POOL]["F"]["all"] for k in ("f050", "f100"))
        print("\nID-1: RMSE(f050) - RMSE(f100) = {:.2f} meV/A, {:.1f} % of RMSE(f100) "
              "(limit {:g} %): {}".format(a - b, 100 * (a - b) / b, 100 * ID1_FRACTION,
                                          "still improving at 100 %" if still_improving(a, b)
                                          else "not still improving at 100 %"))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ref", nargs="+", required=True, metavar="DIR", help="label dataset dirs")
    ap.add_argument("--model", action="append", required=True, metavar="NAME=FILE",
                    help="mace_eval_configs output on the test frames; f025, f050, f100")
    a = ap.parse_args(argv)
    refs = read_refs(a.ref)
    models = OrderedDict()
    for m in a.model:
        name, _, path = m.partition("=")
        if not name or not path or name in models:
            raise SystemExit("refusing: --model {}: NAME=FILE, each name once".format(m))
        models[name] = read_model(path, refs)
    report(refs, describe_all(refs), models)
    return 0


if __name__ == "__main__":
    sys.exit(main())
