#!/usr/bin/env python3
"""Report of the Phase 0a (i) label-settings test: forces, energies, stress, cost, verdict.

docs/phase0a-label-settings.md (approved 2026-12-16; rule fixed before any run). Reads the
run directories written by src/prep_label_test.py (runs/phase0a-labels/F1-F8, one CP2K
single point per setting) and reports, per frame and setting against the reference R:
- forces: RMSE of the component differences over all atoms and over the transferable H +
  N3 atoms (in the rule); over Na on F8 and max |dF| (reported, not in the rule);
- energy: ddE per atom on the pairs F1-F2, F3-F4, F3-F7, F4-F7, F5-F6 (in the rule);
- stress: dP and every off-diagonal dsigma_ij (in the rule); diagonal dsigma_ii (reported);
- cost: core-h per frame = CP2K wall time (TOTAL TIME, MAXIMUM, of the CP2K row of the
  timing table) x CPUs of the layout, mean over F1-F7;
- reported, not in the rule: Hirshfeld charges (RMS dq) and the Berry-phase dipole (|dmu|,
  differences taken modulo the cell quantum printed by CP2K).
Then the rule's verdict (cheapest passing setting; within 10 % of the cheapest, the
DZVP-MOLOPT-SR one), the reference check (S3 vs S4 under the same rule), the stress check
(F3 at S0, numerical vs analytical diagonal, 0.01 GPa) and the D3 artifact on Na (F8).

Reading of the doc (owner's ok 2026-12-17, before the report was run): dsigma_ij in the
rule = the off-diagonal elements; P = +tr(sigma)/3 of the tensor CP2K prints (CP2K's sign,
the one of its `MD| Pressure`; the rule uses |dP|, so the sign does not change the verdict);
on F8 (no transferable H) the subset is the N3 atoms, and the Na RMSE is reported, not in
the rule; cost from the CP2K timer x 224 CPUs, mean F1-F7; the reference check applies the
whole rule to S3 vs S4 on all frames; a cost tie (within 10 % of the cheapest passing
setting) goes to the cheapest DZVP-MOLOPT-SR setting.

--out DIR writes phase0a-report.txt and phase0a-report.json there (refuses a dirty tree).
Refuses a run that has not ended, an SCF that did not converge, an input whose checksum
differs from RUN_INFO.json, a layout that differs from the job log, and atoms that differ
between settings or frames of a pair. Standard library only; Python >= 3.6.
"""
import argparse
import hashlib
import json
import math
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUNS_DIR = ROOT / "runs" / "phase0a-labels"

HA_EV = 27.211386245988          # eV per hartree (CODATA 2018)
BOHR_A = 0.529177210903          # angstrom per bohr (CODATA 2018)
F_AU = HA_EV * 1000.0 / BOHR_A   # meV/A per hartree/bohr
E_AU = HA_EV * 1000.0            # meV per hartree

# docs/phase0a-label-settings.md: Settings, Frames, Quantities, Rule, Stress check
FRAMES = ["F{}".format(i) for i in range(1, 9)]
CANDIDATES = ["S0", "S1", "S2", "S3", "S4"]
REF = "R"
SETTINGS = CANDIDATES + [REF]
PAIRS = [("F1", "F2"), ("F3", "F4"), ("F3", "F7"), ("F4", "F7"), ("F5", "F6")]
COST_FRAMES = FRAMES[:7]
TOL_F = 15.0       # meV/A, force RMSE (all atoms; transferable H + N3)
TOL_E = 1.0        # meV/atom, |ddE|
TOL_S = 0.05       # GPa, |dP| and every off-diagonal |dsigma_ij|
TOL_NUM = 0.01     # GPa, stress check: |dsigma_ii| numerical vs analytical
TIE = 0.10         # cost tie: within 10 % of the cheapest passing setting
TIE_BASIS = "DZVP-MOLOPT-SR-GTH"
REF_CHECK = ("S3", "S4")
NUMSTRESS = ("F3", "S0-numstress", "S0")
D3NA = ("F8", "S0-d3na", "S0")

AXES = "xyz"
OFF = [(i, j) for i in range(3) for j in range(3) if i != j]
BAD_SCF = re.compile(r"NOT converged|FAILED to converge")
NUM = r"[-+]?\d+\.\d*(?:[EeDd][-+]?\d+)?"
STRESS_HEAD = re.compile(r"^ STRESS\| (Analytical|Numerical) stress tensor \[GPa\]\s*$")
QUANTUM = re.compile(r"\[([XYZ])\]\s*=?\s*\[\s*({0})\s+({0})\s+({0})\s*\]".format(NUM))
TIMER = re.compile(r"^ CP2K\s+1\s+\S+\s+\S+\s+\S+\s+\S+\s+({})\s*$".format(NUM))
LAYOUT = re.compile(r"(\d+) MPI x (\d+) threads")


class ReportError(Exception):
    pass


def num(s):
    return float(s.replace("D", "E").replace("d", "e"))


def parse_output(text):
    """Every block of a CP2K output, in order: energies (Ha), force blocks (elements,
    Ha/bohr), stress tensors by kind (GPa), Hirshfeld net charges, dipoles (Debye, with the
    diagonal of the Berry-phase quantum), wall time (s), warnings, ended, scf_failed."""
    lines = text.split("\n")
    out = {"ended": "PROGRAM ENDED AT" in text, "scf_failed": bool(BAD_SCF.search(text)),
           "energy": [], "forces": [], "stress": {}, "hirshfeld": [], "dipole": [],
           "wall_s": None,
           "warnings": sorted({l.strip() for l in lines if "*** WARNING" in l})}
    i = 0
    while i < len(lines):
        l = lines[i]
        if l.startswith(" ENERGY| Total FORCE_EVAL"):
            out["energy"].append(num(l.split()[-1]))
        elif l.strip() == "ATOMIC FORCES in [a.u.]":
            els, frc, j = [], [], i + 1
            while j < len(lines) and not lines[j].startswith(" SUM OF ATOMIC FORCES"):
                f = lines[j].split()
                if len(f) == 6 and f[0].isdigit():
                    els.append(f[2])
                    frc.append(tuple(num(x) for x in f[3:]))
                j += 1
            if j == len(lines):
                raise ReportError("force block without its SUM line")
            out["forces"].append((els, frc))
            i = j
        elif STRESS_HEAD.match(l):
            rows = []
            for k in range(3):
                f = lines[i + 2 + k].split()
                if f[:2] != ["STRESS|", AXES[k]]:
                    raise ReportError("unexpected stress row: {!r}".format(lines[i + 2 + k]))
                rows.append([num(x) for x in f[2:5]])
            out["stress"].setdefault(STRESS_HEAD.match(l).group(1), []).append(rows)
            i += 4
        elif l.strip() == "Hirshfeld Charges":
            q, j = [], i + 1
            while j < len(lines) and not lines[j].strip().startswith("Total Charge"):
                f = lines[j].split()
                if len(f) >= 6 and f[0].isdigit():
                    q.append(num(f[-1]))
                j += 1
            out["hirshfeld"].append(q)
            i = j
        elif l.strip() == "Dipole moment [Debye]":
            m = dict(re.findall(r"([XYZ])=\s*({})".format(NUM), lines[i + 1]))
            quantum = {}
            for k in range(max(0, i - 3), i):
                mq = QUANTUM.search(lines[k])
                if mq:
                    a = "XYZ".index(mq.group(1))
                    quantum[mq.group(1)] = num(mq.group(2 + a))
            out["dipole"].append({"mu": [num(m[a]) for a in "XYZ"],
                                  "quantum": [quantum.get(a) for a in "XYZ"]})
        else:
            mt = TIMER.match(l)
            if mt:
                out["wall_s"] = num(mt.group(1))
        i += 1
    return out


def read_out(path):
    if not path.exists():
        raise ReportError("{}: missing".format(path))
    p = parse_output(path.read_text(errors="replace"))
    if not p["ended"]:
        raise ReportError("{}: has not ended".format(path))
    if p["scf_failed"]:
        raise ReportError("{}: SCF did not converge".format(path))
    if p["wall_s"] is None:
        raise ReportError("{}: no CP2K timing line".format(path))
    return p


def one(blocks, what, path):
    if len(blocks) != 1:
        raise ReportError("{}: {} {} blocks, expected 1".format(path, len(blocks), what))
    return blocks[0]


def standard_run(path):
    """A single point with the analytical stress: one block of each kind."""
    p = read_out(path)
    els, frc = one(p["forces"], "force", path)
    return {"energy": one(p["energy"], "energy", path), "els": els, "forces": frc,
            "stress": one(p["stress"].get("Analytical", []), "analytical stress", path),
            "hirshfeld": one(p["hirshfeld"], "Hirshfeld", path),
            "dipole": one(p["dipole"], "dipole", path), "wall_s": p["wall_s"],
            "warnings": p["warnings"]}


def numstress_run(path):
    p = read_out(path)
    return {"stress": one(p["stress"].get("Numerical", []), "numerical stress", path),
            "wall_s": p["wall_s"], "warnings": p["warnings"]}


def sha256(path):
    h = hashlib.sha256()
    with open(str(path), "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def coords_elements(path):
    return [l.split()[0] for l in path.read_text().split("\n") if l.strip()]


def layout_cpus(text):
    m = LAYOUT.search(text)
    if not m:
        raise ReportError("no layout in {!r}".format(text))
    return int(m.group(1)) * int(m.group(2)), m.group(0)


def load_frame(run_dir):
    """RUN_INFO, parsed runs, CPUs of the layout and 0-based atom subsets of one frame."""
    info = json.loads((run_dir / "RUN_INFO.json").read_text())
    for name, h in sorted(info["inputs_sha256"].items()):
        if sha256(run_dir / name) != h:
            raise ReportError("{}: checksum differs from RUN_INFO.json".format(run_dir / name))
    cpus, layout = layout_cpus(info["layout"])
    for log in sorted(run_dir.glob("slurm-*.out")):
        _, used = layout_cpus(log.read_text(errors="replace"))
        if used != layout:
            raise ReportError("{}: ran at {}, RUN_INFO says {}".format(log, used, layout))
    els = coords_elements(run_dir / "coords.inc")
    if len(els) != info["n_atoms"]:
        raise ReportError("{}: {} atoms in coords.inc".format(run_dir, len(els)))
    runs = {}
    for r in info["run_order"]:
        path = run_dir / "{}.out".format(r)
        if info["runs"][r]["stress"] == "DIAGONAL_NUMERICAL":
            runs[r] = numstress_run(path)
            continue
        runs[r] = standard_run(path)
        if runs[r]["els"] != els or len(runs[r]["hirshfeld"]) != len(els):
            raise ReportError("{}: atoms differ from coords.inc".format(path))
    missing = [s for s in SETTINGS if s not in runs]
    if missing:
        raise ReportError("{}: runs missing: {}".format(run_dir, " ".join(missing)))
    sub = info["atoms_1based"]
    return {"info": info, "runs": runs, "cpus": cpus, "els": els,
            "sub": sorted(i - 1 for i in sub["acidic_H"] + sub["N3"]),
            "n_acidic": len(sub["acidic_H"]), "n_n3": len(sub["N3"]),
            "na": [i - 1 for i in sub.get("Na", [])],
            "shell": [i - 1 for i in sub.get("Na_first_shell_O_N", [])]}


def rmse(fa, fb, idx=None):
    """RMSE of the force-component differences (meV/A); idx: 0-based atoms (None = all)."""
    sel = range(len(fa)) if idx is None else idx
    if not len(sel):
        raise ReportError("empty atom subset")
    s = sum((a - b) ** 2 for i in sel for a, b in zip(fa[i], fb[i]))
    return math.sqrt(s / (3.0 * len(sel))) * F_AU


def max_abs_df(fa, fb):
    return max(abs(a - b) for x, y in zip(fa, fb) for a, b in zip(x, y)) * F_AU


def pressure(s):
    return (s[0][0] + s[1][1] + s[2][2]) / 3.0


def rms(xs):
    return math.sqrt(sum(x * x for x in xs) / len(xs))


def dipole_delta(da, db):
    """|mu_a - mu_b| (Debye), each component reduced modulo its Berry-phase quantum."""
    d = []
    for a, b, q in zip(da["mu"], db["mu"], da["quantum"]):
        x = a - b
        if q:
            x -= q * round(x / q)
        d.append(x)
    return math.sqrt(sum(x * x for x in d))


def compare(fr, s, r):
    """Quantities of setting s against r on one frame (doc, Quantities)."""
    a, b = fr["runs"][s], fr["runs"][r]
    sa, sb = a["stress"], b["stress"]
    c = {"rmse_all": rmse(a["forces"], b["forces"]),
         "rmse_sub": rmse(a["forces"], b["forces"], fr["sub"]),
         "max_df": max_abs_df(a["forces"], b["forces"]),
         "dP": pressure(sa) - pressure(sb),
         "doff_max": max(abs(sa[i][j] - sb[i][j]) for i, j in OFF),
         "ddiag_max": max(abs(sa[i][i] - sb[i][i]) for i in range(3)),
         "dq_rms": rms([x - y for x, y in zip(a["hirshfeld"], b["hirshfeld"])]),
         "dq_rms_sub": rms([a["hirshfeld"][i] - b["hirshfeld"][i] for i in fr["sub"]]),
         "dmu": dipole_delta(a["dipole"], b["dipole"])}
    if fr["na"]:
        c["rmse_na"] = rmse(a["forces"], b["forces"], fr["na"])
    return c


def ddE(fa, fb, s, r):
    """[E_s(a) - E_s(b)] - [E_r(a) - E_r(b)] per atom (meV/atom)."""
    if fa["els"] != fb["els"]:
        raise ReportError("pair frames hold different atoms")
    e = lambda fr, x: fr["runs"][x]["energy"]
    return ((e(fa, s) - e(fb, s)) - (e(fa, r) - e(fb, r))) / len(fa["els"]) * E_AU


def frame_failures(c):
    f = []
    if c["rmse_all"] > TOL_F:
        f.append(("force RMSE all", c["rmse_all"], TOL_F))
    if c["rmse_sub"] > TOL_F:
        f.append(("force RMSE H+N3", c["rmse_sub"], TOL_F))
    if abs(c["dP"]) > TOL_S:
        f.append(("|dP|", abs(c["dP"]), TOL_S))
    if c["doff_max"] > TOL_S:
        f.append(("max |dsigma_ij|", c["doff_max"], TOL_S))
    return f


def evaluate(frames, s, r):
    """The rule for setting s against r on every frame and pair."""
    per = {n: compare(frames[n], s, r) for n in FRAMES}
    pairs = {"{}-{}".format(a, b): ddE(frames[a], frames[b], s, r) for a, b in PAIRS}
    fails = [(n,) + f for n in FRAMES for f in frame_failures(per[n])]
    fails += [(p, "|ddE|", abs(v), TOL_E) for p, v in pairs.items() if abs(v) > TOL_E]
    return {"frames": per, "pairs": pairs, "failures": fails, "pass": not fails}


def mean_cost(frames, s, names=COST_FRAMES):
    """Mean core-h per frame of setting s."""
    return sum(frames[n]["runs"][s]["wall_s"] * frames[n]["cpus"] / 3600.0
               for n in names) / len(names)


def choose(passing, cost, basis):
    """Cheapest passing setting; within TIE of it, the TIE_BASIS one (cheapest of them).
    R passes by definition."""
    ok = [s for s in passing if s in SETTINGS]
    if REF not in ok:
        ok.append(REF)
    cmin = min(cost[s] for s in ok)
    tied = [s for s in ok if cost[s] <= (1.0 + TIE) * cmin]
    pref = [s for s in tied if basis[s] == TIE_BASIS]
    return min(pref or tied, key=lambda s: (cost[s], SETTINGS.index(s)))


def analyse(frames):
    basis = {s: frames["F1"]["info"]["runs"][s]["basis"] for s in SETTINGS}
    grid = {s: "{} {}/{}".format(basis[s], frames["F1"]["info"]["runs"][s]["cutoff_Ry"],
                                 frames["F1"]["info"]["runs"][s]["rel_cutoff_Ry"])
            for s in SETTINGS}
    rule = {s: evaluate(frames, s, REF) for s in CANDIDATES}
    refcheck = evaluate(frames, REF_CHECK[0], REF_CHECK[1])
    cost = {s: mean_cost(frames, s) for s in SETTINGS}
    cost_f8 = {s: mean_cost(frames, s, ["F8"]) for s in SETTINGS}
    fn, num_run, an_run = NUMSTRESS
    sn, sa = frames[fn]["runs"][num_run]["stress"], frames[fn]["runs"][an_run]["stress"]
    dii = [sn[i][i] - sa[i][i] for i in range(3)]
    stress_check = {"frame": fn, "dsigma_ii": dii,
                    "pass": all(abs(x) <= TOL_NUM for x in dii)}
    fd, on, off = D3NA
    f8 = frames[fd]
    a, b = f8["runs"][on], f8["runs"][off]
    d3 = {"rmse_na": rmse(a["forces"], b["forces"], f8["na"]),
          "rmse_shell": rmse(a["forces"], b["forces"], f8["shell"]),
          "rmse_all": rmse(a["forces"], b["forces"]),
          "dP": pressure(a["stress"]) - pressure(b["stress"]),
          "n_na": len(f8["na"]), "n_shell": len(f8["shell"])}
    passing = [s for s in CANDIDATES if rule[s]["pass"]]
    if refcheck["pass"]:
        label = choose(passing, cost, basis)
        verdict = ("label input: {} ({}); passing: {}; R passes by definition".format(
            label, grid[label], " ".join(passing) or "none"))
    else:
        label = None
        verdict = ("no label input: the reference check fails (S3 vs S4), so 600 Ry is not "
                   "taken as converged; per the doc, R' = TZV2P 800/60 Ry runs on every "
                   "frame and becomes the reference, and R joins the candidates")
    warnings = sorted({w for fr in frames.values() for run in fr["runs"].values()
                       for w in run["warnings"]})
    return {"grid": grid, "basis": basis, "rule": rule, "refcheck": refcheck, "cost": cost,
            "cost_F8": cost_f8, "stress_check": stress_check, "d3_on_na": d3,
            "passing": passing, "label": label, "verdict": verdict, "warnings": warnings,
            "atoms": {n: {"all": len(frames[n]["els"]), "acidic_H": frames[n]["n_acidic"],
                          "N3": frames[n]["n_n3"], "Na": len(frames[n]["na"])}
                      for n in FRAMES},
            "layout": {n: frames[n]["info"]["layout"] for n in FRAMES}}


def table(title, rows, cols, get, fmt="{:9.3f}", mark=None):
    """Rows x columns; get(row, col) -> value or None; mark(value) -> True puts a '*'."""
    out = [title, "{:8s}".format("") + "".join("{:>10s}".format(c) for c in cols)]
    for r in rows:
        cells = []
        for c in cols:
            v = get(r, c)
            if v is None:
                cells.append("{:>10s}".format("-"))
            else:
                cells.append(fmt.format(v) + ("*" if mark and mark(v) else " "))
        out.append("{:8s}".format(r) + "".join(cells))
    return out


def render(res, commit, clean):
    L = ["Phase 0a (i) label-settings report (docs/phase0a-label-settings.md)",
         "commit {} ({}); reference R; units meV/A, meV/atom, GPa, core-h; '*' = over the "
         "rule's tolerance".format(commit, "clean" if clean else "DIRTY"),
         "P = +tr(sigma)/3 of the CP2K tensor (CP2K's sign); the rule uses |dP|, |dsigma_ij|.",
         ""]
    L.append("Settings")
    for s in SETTINGS:
        L.append("  {:3s} {}".format(s, res["grid"][s]))
    L.append("")
    L.append("Atoms per frame (all / transferable H / N3 / Na); layout")
    for n in FRAMES:
        a = res["atoms"][n]
        L.append("  {} {:4d} {:3d} {:3d} {:3d}   {}".format(n, a["all"], a["acidic_H"],
                                                          a["N3"], a["Na"], res["layout"][n]))
    L.append("")
    rule = res["rule"]
    cols = CANDIDATES + ["S3vsS4"]

    def frame_get(key):
        def get(n, c):
            ev = res["refcheck"] if c == "S3vsS4" else rule[c]
            return ev["frames"][n].get(key)
        return get

    over_f = lambda v: v > TOL_F
    over_s = lambda v: abs(v) > TOL_S
    L += table("Force RMSE vs R, all atoms (meV/A) [rule <= {}]".format(TOL_F), FRAMES, cols,
               frame_get("rmse_all"), "{:9.2f}", over_f) + [""]
    L += table("Force RMSE vs R, transferable H + N3 (meV/A) [rule <= {}]".format(TOL_F),
               FRAMES, cols, frame_get("rmse_sub"), "{:9.2f}", over_f) + [""]
    L += table("Force RMSE vs R, Na (meV/A) [reported, not in the rule]", ["F8"], cols,
               frame_get("rmse_na"), "{:9.2f}") + [""]
    L += table("Max |dF| vs R (meV/A) [reported]", FRAMES, cols, frame_get("max_df"),
               "{:9.1f}") + [""]

    def pair_get(p, c):
        ev = res["refcheck"] if c == "S3vsS4" else rule[c]
        return ev["pairs"][p]
    L += table("ddE vs R (meV/atom) [rule |ddE| <= {}]".format(TOL_E),
               ["{}-{}".format(a, b) for a, b in PAIRS], cols, pair_get, "{:9.3f}",
               lambda v: abs(v) > TOL_E) + [""]
    L += table("dP vs R (GPa) [rule |dP| <= {}]".format(TOL_S), FRAMES, cols,
               frame_get("dP"), "{:9.3f}", over_s) + [""]
    L += table("Max off-diagonal |dsigma_ij| vs R (GPa) [rule <= {}]".format(TOL_S), FRAMES,
               cols, frame_get("doff_max"), "{:9.3f}", over_s) + [""]
    L += table("Max diagonal |dsigma_ii| vs R (GPa) [reported]", FRAMES, cols,
               frame_get("ddiag_max"), "{:9.3f}") + [""]
    L += table("Hirshfeld RMS dq vs R, all atoms (e) [reported]", FRAMES, cols,
               frame_get("dq_rms"), "{:9.4f}") + [""]
    L += table("Dipole |dmu| vs R, modulo the cell quantum (Debye) [reported]", FRAMES, cols,
               frame_get("dmu"), "{:9.3f}") + [""]
    L.append("Cost (core-h per frame; CP2K wall time x CPUs of the layout)")
    L.append("  {:3s} {:>12s} {:>10s}".format("", "mean F1-F7", "F8"))
    for s in SETTINGS:
        L.append("  {:3s} {:12.2f} {:10.2f}".format(s, res["cost"][s], res["cost_F8"][s]))
    L.append("")
    L.append("Rule (doc, fixed 2026-12-16): every frame and pair, against R")
    for s in CANDIDATES:
        ev = rule[s]
        L.append("  {:3s} {}".format(s, "PASS" if ev["pass"] else "FAIL ({} items)".format(
            len(ev["failures"]))))
        for f in ev["failures"]:
            L.append("        {} {}: {:.3f} > {}".format(*f))
    rc = res["refcheck"]
    L.append("Reference check (S3 vs S4, same rule): {}".format(
        "PASS" if rc["pass"] else "FAIL ({} items)".format(len(rc["failures"]))))
    for f in rc["failures"]:
        L.append("        {} {}: {:.3f} > {}".format(*f))
    sc = res["stress_check"]
    L.append("Stress check ({} at S0, numerical - analytical diagonal, GPa): {} {} [<= {}]"
             .format(sc["frame"], " ".join("{:+.4f}".format(x) for x in sc["dsigma_ii"]),
                     "PASS" if sc["pass"] else "FAIL", TOL_NUM))
    d3 = res["d3_on_na"]
    L.append("D3 on Na (F8, S0 with D3 on Na - S0 without; reported): force RMSE Na {:.2f} "
             "({} atoms), O/N within 3.0 A of Na {:.2f} ({} atoms), all {:.2f} meV/A; "
             "dP {:+.4f} GPa".format(d3["rmse_na"], d3["n_na"], d3["rmse_shell"],
                                     d3["n_shell"], d3["rmse_all"], d3["dP"]))
    L.append("")
    L.append("Verdict: " + res["verdict"])
    if not sc["pass"]:
        L.append("Stress check failed: stress labels are not trusted with this XC grid; the "
                 "owner decides before any label (doc, Stress check).")
    L.append("")
    L.append("CP2K warnings (unique, all runs):")
    L += ["  " + w for w in res["warnings"]] or ["  none"]
    return "\n".join(L) + "\n"


def git(*args):
    return subprocess.run(["git"] + list(args), cwd=str(ROOT), stdout=subprocess.PIPE,
                          universal_newlines=True, check=True).stdout.strip()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--runs", default=str(RUNS_DIR), help="dir holding F1-F8")
    ap.add_argument("--out", help="write phase0a-report.txt and .json here")
    a = ap.parse_args(argv)
    commit = git("rev-parse", "HEAD")
    clean = not git("status", "--porcelain")
    if a.out and not clean:
        raise SystemExit("refusing: uncommitted changes (a registered report records a "
                         "clean commit)")
    try:
        frames = {n: load_frame(Path(a.runs) / n) for n in FRAMES}
        res = analyse(frames)
    except ReportError as e:
        raise SystemExit("refusing: {}".format(e))
    text = render(res, commit, clean)
    sys.stdout.write(text)
    if a.out:
        out = Path(a.out)
        out.mkdir(parents=True, exist_ok=True)
        (out / "phase0a-report.txt").write_text(text)
        res = dict(res, commit=commit, runs=str(Path(a.runs).resolve()),
                   tolerances={"force_meV_A": TOL_F, "ddE_meV_atom": TOL_E,
                               "stress_GPa": TOL_S, "stress_check_GPa": TOL_NUM,
                               "cost_tie": TIE},
                   units={"hartree_eV": HA_EV, "bohr_A": BOHR_A})
        (out / "phase0a-report.json").write_text(json.dumps(res, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
