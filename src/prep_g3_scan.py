#!/usr/bin/env python3
"""Prepare the G3 delta-scan single points (docs/mlip-validation.md, M8 and ID-2/G3).

Frames: of the labelled test frames of run 1-4-T, for each G3 window (R_NN targets 2.65 and
2.85 A) the one whose restrained R_NN is closest to the target. In each frame the H of the
restrained pair is put on the N_d...N_a line at delta = d(N_d-H) - d(N_a-H) =
-HALF*STEP ... +HALF*STEP, i.e. at (R_NN + delta)/2 from N_d; every other atom keeps its
coordinates. The H leaves its off-line position, so the frame's own label is not a scan
point. Input: inputs/labels/label_hplus.inp (setting R), unchanged.

--check prints the frames and the geometry of the points and writes nothing. --layout
NODE:PARTITION:NTASKS:CPT writes runs/g3-delta-scan/ (refuses a dirty tree and an existing
dir): <window>/<point>/ with label.inp, coords.inc, cell.inc; chunks/g3.txt; job-<node>.sh;
RUN_INFO.json. Nothing is submitted. Standard library only; Python >= 3.6.
"""
import argparse
import datetime
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
import write_label_input  # noqa: E402
from extract_labels import read_cell, read_coords, read_label  # noqa: E402
from label_test_report import git, sha256  # noqa: E402
from prep_400k_runs import fill  # noqa: E402
from prep_label_retry import machine_info  # noqa: E402
from prep_labels import H_HEAVY_MAX, coords_text, parse_layout  # noqa: E402
from swap_na_h import mic, norm  # noqa: E402

SRC_RUNS = ROOT / "runs" / "phase1-labels"
SOURCE = "bias-1-4-T"
BIAS_INFO = ROOT / "runs" / "phase1-bias" / "1-4-T" / "RUN_INFO.json"
LABEL_INPUT = ROOT / "inputs" / "labels" / "label_hplus.inp"
TEMPLATE = ROOT / "inputs" / "phase1-labels" / "job.sh"
OUT = ROOT / "runs" / "g3-delta-scan"

WINDOWS = (2.65, 2.85)        # A, R_NN targets of 1-4-T (M8)
STEP, HALF = 0.15, 5          # A, points on each side of delta = 0 (G3: -0.75 ... +0.75 A)
TOL = 1e-5                    # A, delta read back from the written coordinates


def deltas():
    return [round(k * STEP, 4) for k in range(-HALF, HALF + 1)]


def point_name(delta):
    return "d{}{:03d}".format("m" if delta < 0 else "p", int(round(abs(delta) * 100)))


def pair_geometry(pos, pair, cell):
    """R_NN, d(N_d-H), d(N_a-H), delta of a (donor, H, acceptor) triple of 0-based indices."""
    d, h, a = pair
    dh, ah = norm(mic(pos[d], pos[h], cell)), norm(mic(pos[a], pos[h], cell))
    return {"R_NN": norm(mic(pos[d], pos[a], cell)), "d_DH": dh, "d_AH": ah, "delta": dh - ah}


def place(pos, pair, cell, delta):
    """Positions with the H on the N_d...N_a line at delta, in the periodic image nearest its
    old position."""
    d, h, a = pair
    v = mic(pos[d], pos[a], cell)
    r = norm(v)
    if abs(delta) >= r:
        raise ValueError("|delta| {} >= R_NN {:.4f}".format(delta, r))
    t = (r + delta) / 2.0 / r
    target = [x + t * y for x, y in zip(pos[d], v)]
    out = [list(p) for p in pos]
    out[h] = [x + y for x, y in zip(pos[h], mic(pos[h], target, cell))]
    return out


def closest_other(pos, pair, cell):
    """(distance, 0-based index) of the atom nearest the H, the pair's two N left out."""
    _, h, _ = pair
    return min((norm(mic(pos[h], p, cell)), i) for i, p in enumerate(pos) if i not in pair)


def read_frame(fdir):
    els, tokens = read_coords(fdir / "coords.inc")
    cell = [float(x) for x in read_cell(fdir / "cell.inc")]
    if len(set(cell)) != 1:
        raise SystemExit("refusing: {}: cell is not cubic".format(fdir))
    return els, [[float(x) for x in p] for p in tokens], cell[0]


def plan():
    """One dict per window: frame, pair, geometry and the scan points."""
    info = json.loads((SRC_RUNS / SOURCE / "RUN_INFO.json").read_text())
    pairs = {p["window_A"]: p for p in json.loads(BIAS_INFO.read_text())["pairs"]}
    steps = [f for f in info["frames"] if f["set"] == "test" and not f["filter"]]
    frames = [(f["dir"],) + read_frame(SRC_RUNS / f["dir"]) for f in steps]
    out = []
    for w in WINDOWS:
        p = pairs[w]
        pair = tuple(p[k] - 1 for k in ("donor_N", "H", "acceptor_N"))
        d, els, pos, cell = min(
            frames, key=lambda f: (abs(pair_geometry(f[2], pair, f[3])["R_NN"] - w), f[0]))
        if [els[i] for i in pair] != ["N", "H", "N"]:
            raise SystemExit("refusing: {}: the pair of window {} is not N, H, N".format(d, w))
        fdir = SRC_RUNS / d
        if sha256(fdir / "label.inp") != info["label_input_sha256"]:
            raise SystemExit("refusing: {}/label.inp differs from its RUN_INFO.json".format(d))
        lab, reasons = read_label(fdir)
        if lab is None:
            raise SystemExit("refusing: {} has no label: {}".format(d, "; ".join(reasons)))
        points = []
        for dl in deltas():
            new = place(pos, pair, cell, dl)
            near, i = closest_other(new, pair, cell)
            if near < H_HEAVY_MAX:
                raise SystemExit("refusing: {} delta {}: H at {:.3f} A from atom {}".format(
                    d, dl, near, i + 1))
            g = pair_geometry(new, pair, cell)
            points.append({"name": point_name(dl), "delta_A": dl, "d_DH_A": g["d_DH"],
                           "d_AH_A": g["d_AH"], "closest_other_A": near,
                           "closest_other": "{}{}".format(els[i], i + 1), "_pos": new})
        out.append({"window_A": w, "dir": "w{:.2f}".format(w), "frame": d, "pair": pair,
                    "els": els, "cell": cell, "start": pair_geometry(pos, pair, cell),
                    "points": points})
    return out


def show(rows):
    for r in rows:
        g, (d, h, a) = r["start"], r["pair"]
        print("window {:.2f} A: {} (N{} H{} N{}), R_NN {:.4f} A, frame delta {:+.3f} A".format(
            r["window_A"], r["frame"], d + 1, h + 1, a + 1, g["R_NN"], g["delta"]))
        for p in r["points"]:
            print("  {} delta {:+.2f}  N_d-H {:.3f}  N_a-H {:.3f}  closest other {} {:.3f}".format(
                p["name"], p["delta_A"], p["d_DH_A"], p["d_AH_A"], p["closest_other"],
                p["closest_other_A"]))
    print("{} single points".format(sum(len(r["points"]) for r in rows)))


def prepare(layout_text):
    if git("status", "--porcelain"):
        raise SystemExit("refusing: uncommitted changes (runs record a clean commit)")
    if OUT.exists():
        raise SystemExit("refusing: {} exists".format(OUT))
    machine, module, partitions = machine_info()
    if module == "unknown":
        raise SystemExit("refusing: CP2K module unknown for {}".format(machine))
    node, part, ntasks, cpt = parse_layout(layout_text, partitions)
    label = LABEL_INPUT.read_text()
    if label != write_label_input.text(False):
        raise SystemExit("refusing: {} differs from src/write_label_input.py".format(LABEL_INPUT))
    rows, commit = plan(), git("rev-parse", "HEAD")
    (OUT / "chunks").mkdir(parents=True)
    chunk, scans = [], []
    for r in rows:
        src = SRC_RUNS / r["frame"]
        for p in r["points"]:
            fdir = OUT / r["dir"] / p["name"]
            fdir.mkdir(parents=True)
            (fdir / "label.inp").write_text(label)
            (fdir / "coords.inc").write_text(coords_text(r["els"], p.pop("_pos")))
            (fdir / "cell.inc").write_text((src / "cell.inc").read_text())
            _, pos, cell = read_frame(fdir)
            if abs(pair_geometry(pos, r["pair"], cell)["delta"] - p["delta_A"]) > TOL:
                raise SystemExit("{}: delta read back differs".format(fdir))
            p["dir"] = str(fdir.relative_to(OUT))
            p["coords_sha256"] = sha256(fdir / "coords.inc")
            chunk.append(p["dir"])
        d, h, a = r["pair"]
        scans.append({"window_A": r["window_A"], "frame": r["frame"],
                      "frame_coords_sha256": sha256(src / "coords.inc"),
                      "donor_N": d + 1, "H": h + 1, "acceptor_N": a + 1,
                      "frame_geometry_A": r["start"], "points": r["points"]})
    (OUT / "chunks" / "g3.txt").write_text("\n".join(chunk) + "\n")
    job = OUT / "job-{}.sh".format(node)
    job.write_text(fill(TEMPLATE.read_text(), {"NODE": node, "PARTITION": part,
                                               "NTASKS": ntasks, "CPT": cpt,
                                               "MODULE": module}))
    (OUT / "RUN_INFO.json").write_text(json.dumps({
        "commit": commit, "created": datetime.datetime.now().isoformat(timespec="seconds"),
        "machine": machine, "cp2k_module": module, "doc": "docs/mlip-validation.md",
        "source_runs": str(SRC_RUNS), "label_input": str(LABEL_INPUT.relative_to(ROOT)),
        "label_input_sha256": sha256(LABEL_INPUT), "step_A": STEP, "half_points": HALF,
        "scans": scans, "chunk": chunk,
        "job": {"file": job.name, "node": node, "partition": part,
                "layout": "{} MPI x {} threads".format(ntasks, cpt),
                "cpus": ntasks * cpt, "sha256": sha256(job)}}, indent=1) + "\n")
    print("{}: {} single points; {}".format(OUT, len(chunk), job.name))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--check", action="store_true", help="frames and points; write nothing")
    g.add_argument("--layout", metavar="NODE:PARTITION:NTASKS:CPT",
                   help="write the run dir for this layout (the owner's)")
    a = ap.parse_args(argv)
    if a.check:
        show(plan())
    else:
        prepare(a.layout)
    return 0


if __name__ == "__main__":
    sys.exit(main())
