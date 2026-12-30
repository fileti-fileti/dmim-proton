#!/usr/bin/env python3
"""Read the G3 delta-scan single points and apply the G3 rule (docs/mlip-validation.md, ID-2).

Reads runs/g3-delta-scan/ (src/prep_g3_scan.py); inputs and coordinates must match its
RUN_INFO.json. Per window: the R energy profile (kcal/mol, relative to its lowest point) and
the G3 quantity, once its points have all ended:
- barrier: highest energy between the two end minima (the lowest points with delta < 0 and
  with delta > 0) minus the lower minimum;
- end difference E(+max) - E(-max), if no point of the R profile between the two end minima
  lies above both. R decides which one is used, for R and for the model.
With --model, the same quantity from the model energies: |model - R| <= 0.6 kcal/mol in both
windows is G3 yes; above in either, no.

SCF check, a warning outside the rule: E(k+1) - E(k) against the trapezoid of the force on
the H along the N...N line. A point on a wrong SCF state (NaFSI frames: 7-8 eV) breaks it; the
trapezoid's own error is far below WARN_KCAL [Inf].

--extxyz FILE writes the points, once all have ended, with the R labels (REF_*) for
mace_eval_configs. --model FILE is its output on that file: MACE_energy, with frame and
REF_energy kept. Standard library only; Python >= 3.6.
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
from extract_labels import extxyz_frame, read_label  # noqa: E402
from label_test_report import sha256  # noqa: E402
from swap_na_h import mic, norm  # noqa: E402

RUN = ROOT / "runs" / "g3-delta-scan"
KCAL = 23.060547830619       # kcal/mol per eV (CODATA 2018)
LIMIT = 0.6                  # kcal/mol (M7)
WARN_KCAL = 2.0              # kcal/mol per step, SCF check
REF_TOL = 1e-6               # eV, REF_energy of the model file vs the label
INFO = re.compile(r'(?:^|\s)(frame|REF_energy|MACE_energy)=(?:"([^"]*)"|(\S+))')


# ---------------------------------------------------------------- the rule (pure)
def end_minima(deltas, e):
    """Indices of the lowest points with delta < 0 and with delta > 0."""
    return (min((i for i, d in enumerate(deltas) if d < 0), key=lambda i: e[i]),
            min((i for i, d in enumerate(deltas) if d > 0), key=lambda i: e[i]))


def has_barrier(deltas, e):
    i, j = end_minima(deltas, e)
    return max(e[i + 1:j]) > max(e[i], e[j])


def quantity(deltas, e, barrier):
    """Barrier height, or the end-to-end difference; in the unit of e."""
    if not barrier:
        return e[-1] - e[0]
    i, j = end_minima(deltas, e)
    return max(e[i:j + 1]) - min(e[i], e[j])


def force_mismatch(deltas, e, slope):
    """[E(k+1) - E(k)] minus the trapezoid of slope = dE/d(delta), per step."""
    return [e[k + 1] - e[k] - 0.5 * (slope[k] + slope[k + 1]) * (deltas[k + 1] - deltas[k])
            for k in range(len(e) - 1)]


# ---------------------------------------------------------------- files
def slope_of(lab, scan):
    """dE/d(delta) (eV/A): the H moves by d(delta)/2 along N_d -> N_a."""
    pos = [[float(x) for x in p] for p in lab["pos"]]
    v = mic(pos[scan["donor_N"] - 1], pos[scan["acceptor_N"] - 1], float(lab["cell"][0]))
    f = lab["forces"][scan["H"] - 1]
    return -0.5 * sum(a * b for a, b in zip(f, v)) / norm(v)


def load(run):
    """(RUN_INFO, scans): per scan its points with the label, or None and the reasons."""
    run = Path(run)
    info = json.loads((run / "RUN_INFO.json").read_text())
    scans = []
    for s in info["scans"]:
        pts = []
        for p in sorted(s["points"], key=lambda p: p["delta_A"]):
            d = run / p["dir"]
            if sha256(d / "label.inp") != info["label_input_sha256"] or \
                    sha256(d / "coords.inc") != p["coords_sha256"]:
                raise SystemExit("refusing: {}: input or coordinates differ from "
                                 "RUN_INFO.json".format(d))
            lab, reasons = read_label(d)
            pts.append({"dir": p["dir"], "delta": p["delta_A"], "lab": lab, "why": reasons})
        scans.append(dict(s, pts=pts))
    return info, scans


def read_model(path, scans):
    """{point dir: MACE_energy (eV)}; every point once, with this run's REF_energy."""
    out = {}
    with open(str(path)) as f:
        for line in f:
            if "MACE_energy=" not in line:
                continue
            m = {k: a or b for k, a, b in INFO.findall(line)}
            if set(m) != {"frame", "REF_energy", "MACE_energy"} or m["frame"] in out:
                raise SystemExit("refusing: {}: frame, REF_energy or MACE_energy missing, or "
                                 "frame repeated: {}".format(path, m))
            out[m["frame"]] = (float(m["REF_energy"]), float(m["MACE_energy"]))
    ref = {p["dir"]: p["lab"]["energy"] for s in scans for p in s["pts"]}
    if set(out) != set(ref):
        raise SystemExit("refusing: {}: its frames are not the scan points".format(path))
    bad = [d for d in sorted(ref) if abs(out[d][0] - ref[d]) > REF_TOL]
    if bad:
        raise SystemExit("refusing: {}: REF_energy differs from the label in {}".format(
            path, ", ".join(bad)))
    return {d: e for d, (_, e) in out.items()}


def write_extxyz(path, info, scans):
    path = Path(path)
    if path.exists():
        raise SystemExit("refusing: {} exists".format(path))
    comp = {}
    for s in scans:
        src = s["frame"].split("/")[0]
        comp[src] = json.loads((Path(info["source_runs"]) / src / "RUN_INFO.json")
                               .read_text())["composition"]
    text = "".join(extxyz_frame(dict(
        p["lab"], source="g3-w{:.2f}".format(s["window_A"]), set="test",
        step=int(s["frame"].split("/s")[1]), composition=comp[s["frame"].split("/")[0]],
        frame=p["dir"])) for s in scans for p in s["pts"])
    path.write_text(text)
    print("{}: {} points, sha256 {}".format(path, sum(len(s["pts"]) for s in scans),
                                            sha256(path)))


# ---------------------------------------------------------------- report
def relative(e):
    return [(x - min(e)) * KCAL for x in e]


def report(scans, model=None):
    """Prints the profiles; returns {window: result} of the finished windows."""
    res = {}
    for s in scans:
        pts, w = s["pts"], s["window_A"]
        done = [p for p in pts if p["lab"]]
        print("window {:.2f} A: {}, R_NN {:.4f} A; {} of {} points ended".format(
            w, s["frame"], s["frame_geometry_A"]["R_NN"], len(done), len(pts)))
        for p in pts:
            if not p["lab"]:
                print("  {} delta {:+.2f}: {}".format(p["dir"], p["delta"], "; ".join(p["why"])))
        if len(done) < len(pts):
            continue
        dl, e = [p["delta"] for p in pts], [p["lab"]["energy"] for p in pts]
        mis = [x * KCAL for x in
               force_mismatch(dl, e, [slope_of(p["lab"], s) for p in pts])]
        em = [model[p["dir"]] for p in pts] if model else None
        print("  delta (A)   E_R (kcal/mol)   outer SCF   E-F mismatch to next" +
              ("   E_model" if em else ""))
        for k, p in enumerate(pts):
            print("  {:+.2f}  {:14.3f}  {:10d}  {:>18s}{}".format(
                dl[k], relative(e)[k], p["lab"]["outer_scf_iter"],
                "{:+.3f}".format(mis[k]) if k < len(mis) else "",
                "  {:14.3f}".format(relative(em)[k]) if em else ""))
        warn = [k for k, x in enumerate(mis) if abs(x) > WARN_KCAL]
        for k in warn:
            print("  WARNING: energy and force disagree between delta {:+.2f} and {:+.2f}: "
                  "check the SCF state".format(dl[k], dl[k + 1]))
        bar = has_barrier(dl, e)
        r = {"barrier": bar, "R": quantity(dl, e, bar) * KCAL, "warnings": len(warn)}
        name = "barrier" if bar else "no barrier; E({:+.2f}) - E({:+.2f})".format(dl[-1], dl[0])
        print("  R: {} = {:.3f} kcal/mol".format(name, r["R"]))
        if em:
            r["model"] = quantity(dl, em, bar) * KCAL
            r["diff"] = r["model"] - r["R"]
            r["pass"] = abs(r["diff"]) <= LIMIT
            print("  model: {:.3f} kcal/mol{}; model - R = {:+.3f}: {}".format(
                r["model"], "" if has_barrier(dl, em) == bar else
                " (its own profile {} a barrier)".format("lacks" if bar else "has"),
                r["diff"], "pass" if r["pass"] else "fail"))
        res[w] = r
    if model:
        print("G3: {} (limit {} kcal/mol in every window)".format(
            "yes" if all(r["pass"] for r in res.values()) else "no", LIMIT))
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--run", default=str(RUN), help="scan run dir")
    ap.add_argument("--extxyz", metavar="FILE", help="write the points for mace_eval_configs")
    ap.add_argument("--model", metavar="FILE", help="mace_eval_configs output on that file")
    a = ap.parse_args(argv)
    info, scans = load(a.run)
    if (a.extxyz or a.model) and any(not p["lab"] for s in scans for p in s["pts"]):
        report(scans)
        raise SystemExit("refusing: --extxyz and --model need every point ended")
    report(scans, read_model(a.model, scans) if a.model else None)
    if a.extxyz:
        write_extxyz(a.extxyz, info, scans)
    return 0


if __name__ == "__main__":
    sys.exit(main())
