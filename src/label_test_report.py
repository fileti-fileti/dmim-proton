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

Rule since ADR-0107 (owner, 2026-12-17, after the first report was seen): forces and ddE
decide; dP and dsigma_ij are reported, outside the verdict. The first report, with stress in
the rule, is the one of 43156fb (results/phase0a-label-settings/).

R' round (doc, Reference check; ADR-0107): --ref Rp takes R' (TZV2P 800/60 Ry; Rp.inp,
RUN_INFO-Rp.json and Rp-slurm logs written by src/prep_ref_prime.py) as the reference, and R
joins the candidates. The label input is the cheapest passing candidate (tie rule above),
or the reference itself if none passes. Cost per setting uses that setting's own layout;
R' ran on another node and layout, so its cost is not comparable with the others'.

--out DIR writes phase0a-report[-Rp].txt and .json there (refuses a dirty tree).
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
REF_PRIME = "Rp"         # src/prep_ref_prime.py: the reference after the failed check
SETTINGS = CANDIDATES + [REF]
STRESS_IN_RULE = False   # ADR-0107: dP and dsigma_ij reported, outside the verdict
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


def check_inputs(run_dir, info, info_name, log_glob):
    """Input checksums and the layout of every job log; (CPUs, layout)."""
    for name, h in sorted(info["inputs_sha256"].items()):
        if sha256(run_dir / name) != h:
            raise ReportError("{}: checksum differs from {}".format(run_dir / name, info_name))
    cpus, layout = layout_cpus(info["layout"])
    for log in sorted(run_dir.glob(log_glob)):
        _, used = layout_cpus(log.read_text(errors="replace"))
        if used != layout:
            raise ReportError("{}: ran at {}, {} says {}".format(log, used, info_name, layout))
    return cpus, layout


def load_frame(run_dir, with_ref_prime=False):
    """RUN_INFO, parsed runs (each with its CPUs and layout) and 0-based atom subsets of one
    frame; with_ref_prime adds R' from RUN_INFO-Rp.json."""
    info = json.loads((run_dir / "RUN_INFO.json").read_text())
    cpus, layout = check_inputs(run_dir, info, "RUN_INFO.json", "slurm-*.out")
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
    for r in runs:
        runs[r].update(cpus=cpus, layout=layout)
    info = dict(info, runs=dict(info["runs"]))
    if with_ref_prime:
        rp_path = run_dir / "RUN_INFO-Rp.json"
        if not rp_path.exists():
            raise ReportError("{}: missing".format(rp_path))
        rp = json.loads(rp_path.read_text())
        if rp["frame_run_info_sha256"] != sha256(run_dir / "RUN_INFO.json"):
            raise ReportError("{}: RUN_INFO.json changed since R' was prepared".format(run_dir))
        rp_cpus, rp_layout = check_inputs(run_dir, rp, "RUN_INFO-Rp.json", "Rp-slurm-*.out")
        runs[REF_PRIME] = standard_run(run_dir / "{}.out".format(REF_PRIME))
        runs[REF_PRIME].update(cpus=rp_cpus, layout=rp_layout)
        info["runs"][REF_PRIME] = rp["runs"][REF_PRIME]
    for r, x in runs.items():
        if "els" in x and (x["els"] != els or len(x["hirshfeld"]) != len(els)):
            raise ReportError("{}: atoms differ from coords.inc".format(
                run_dir / "{}.out".format(r)))
    missing = [s for s in SETTINGS if s not in runs]
    if missing:
        raise ReportError("{}: runs missing: {}".format(run_dir, " ".join(missing)))
    sub = info["atoms_1based"]
    return {"info": info, "runs": runs, "els": els,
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
    if STRESS_IN_RULE and abs(c["dP"]) > TOL_S:
        f.append(("|dP|", abs(c["dP"]), TOL_S))
    if STRESS_IN_RULE and c["doff_max"] > TOL_S:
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
    """Mean core-h per frame of setting s, at the layout it ran with."""
    return sum(frames[n]["runs"][s]["wall_s"] * frames[n]["runs"][s]["cpus"] / 3600.0
               for n in names) / len(names)


def choose(passing, cost, basis):
    """Cheapest passing candidate; within TIE of it, the TIE_BASIS one (cheapest of them).
    None if no candidate passes: the reference, which passes by definition, is then the
    label input."""
    if not passing:
        return None
    cmin = min(cost[s] for s in passing)
    tied = [s for s in passing if cost[s] <= (1.0 + TIE) * cmin]
    pref = [s for s in tied if basis[s] == TIE_BASIS]
    return min(pref or tied, key=lambda s: (cost[s], passing.index(s)))


def analyse(frames, ref=REF):
    cands = CANDIDATES + ([REF] if ref == REF_PRIME else [])
    names = cands + [ref]
    spec = frames["F1"]["info"]["runs"]
    basis = {s: spec[s]["basis"] for s in names}
    grid = {s: "{} {}/{}".format(basis[s], spec[s]["cutoff_Ry"], spec[s]["rel_cutoff_Ry"])
            for s in names}
    rule = {s: evaluate(frames, s, ref) for s in cands}
    refcheck = evaluate(frames, REF_CHECK[0], REF_CHECK[1])
    cost = {s: mean_cost(frames, s) for s in names}
    cost_f8 = {s: mean_cost(frames, s, ["F8"]) for s in names}
    layouts = {s: sorted({frames[n]["runs"][s]["layout"] for n in FRAMES}) for s in names}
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
    passing = [s for s in cands if rule[s]["pass"]]
    if ref == REF_PRIME or refcheck["pass"]:
        label = choose(passing, cost, basis) or ref
        verdict = ("label input: {} ({}){}; passing: {}; {} is the reference".format(
            label, grid[label], " (no candidate passes)" if label == ref else "",
            " ".join(passing) or "none", ref))
    else:
        label = None
        verdict = ("no label input: the reference check fails (S3 vs S4), so 600 Ry is not "
                   "taken as converged; per the doc, R' = TZV2P 800/60 Ry runs on every "
                   "frame and becomes the reference, and R joins the candidates")
    warnings = sorted({w for fr in frames.values() for run in fr["runs"].values()
                       for w in run["warnings"]})
    return {"ref": ref, "candidates": cands, "stress_in_rule": STRESS_IN_RULE,
            "layouts": layouts,
            "grid": grid, "basis": basis, "rule": rule, "refcheck": refcheck, "cost": cost,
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
    ref, cands = res["ref"], res["candidates"]
    s_note = "rule" if res["stress_in_rule"] else "reported, outside the verdict (ADR-0107)"
    L = ["Phase 0a (i) label-settings report (docs/phase0a-label-settings.md)",
         "commit {} ({}); reference {}; units meV/A, meV/atom, GPa, core-h; '*' = over the "
         "tolerance".format(commit, "clean" if clean else "DIRTY", ref),
         "Rule: forces and ddE{} (tolerances fixed 2026-12-16; ADR-0107 2026-12-17).".format(
             ", dP and off-diagonal dsigma_ij" if res["stress_in_rule"] else
             "; dP and dsigma_ij reported, outside the verdict"),
         "P = +tr(sigma)/3 of the CP2K tensor (CP2K's sign).",
         ""]
    L.append("Settings (layout)")
    for s in cands + [ref]:
        L.append("  {:3s} {}  ({})".format(s, res["grid"][s], ", ".join(res["layouts"][s])))
    L.append("")
    L.append("Atoms per frame (all / transferable H / N3 / Na); layout")
    for n in FRAMES:
        a = res["atoms"][n]
        L.append("  {} {:4d} {:3d} {:3d} {:3d}   {}".format(n, a["all"], a["acidic_H"],
                                                          a["N3"], a["Na"], res["layout"][n]))
    L.append("")
    rule = res["rule"]
    cols = cands + ["S3vsS4"]

    def frame_get(key):
        def get(n, c):
            ev = res["refcheck"] if c == "S3vsS4" else rule[c]
            return ev["frames"][n].get(key)
        return get

    over_f = lambda v: v > TOL_F
    over_s = lambda v: abs(v) > TOL_S
    L += table("Force RMSE vs {}, all atoms (meV/A) [rule <= {}]".format(ref, TOL_F), FRAMES,
               cols, frame_get("rmse_all"), "{:9.2f}", over_f) + [""]
    L += table("Force RMSE vs {}, transferable H + N3 (meV/A) [rule <= {}]".format(ref, TOL_F),
               FRAMES, cols, frame_get("rmse_sub"), "{:9.2f}", over_f) + [""]
    L += table("Force RMSE vs {}, Na (meV/A) [reported, not in the rule]".format(ref), ["F8"],
               cols, frame_get("rmse_na"), "{:9.2f}") + [""]
    L += table("Max |dF| vs {} (meV/A) [reported]".format(ref), FRAMES, cols,
               frame_get("max_df"), "{:9.1f}") + [""]

    def pair_get(p, c):
        ev = res["refcheck"] if c == "S3vsS4" else rule[c]
        return ev["pairs"][p]
    L += table("ddE vs {} (meV/atom) [rule |ddE| <= {}]".format(ref, TOL_E),
               ["{}-{}".format(a, b) for a, b in PAIRS], cols, pair_get, "{:9.3f}",
               lambda v: abs(v) > TOL_E) + [""]
    L += table("dP vs {} (GPa) [{} {}]".format(ref, TOL_S, s_note), FRAMES, cols,
               frame_get("dP"), "{:9.3f}", over_s) + [""]
    L += table("Max off-diagonal |dsigma_ij| vs {} (GPa) [{} {}]".format(ref, TOL_S, s_note),
               FRAMES, cols, frame_get("doff_max"), "{:9.3f}", over_s) + [""]
    L += table("Max diagonal |dsigma_ii| vs {} (GPa) [reported]".format(ref), FRAMES, cols,
               frame_get("ddiag_max"), "{:9.3f}") + [""]
    L += table("Hirshfeld RMS dq vs {}, all atoms (e) [reported]".format(ref), FRAMES, cols,
               frame_get("dq_rms"), "{:9.4f}") + [""]
    L += table("Dipole |dmu| vs {}, modulo the cell quantum (Debye) [reported]".format(ref),
               FRAMES, cols, frame_get("dmu"), "{:9.3f}") + [""]
    L.append("Cost (core-h per frame; CP2K wall time x CPUs of the setting's own layout)")
    L.append("  {:3s} {:>12s} {:>10s}  {}".format("", "mean F1-F7", "F8", "layout"))
    for s in cands + [ref]:
        L.append("  {:3s} {:12.2f} {:10.2f}  {}".format(s, res["cost"][s], res["cost_F8"][s],
                                                       ", ".join(res["layouts"][s])))
    L.append("")
    L.append("Rule: every frame and pair, against {}".format(ref))
    for s in cands:
        ev = rule[s]
        L.append("  {:3s} {}".format(s, "PASS" if ev["pass"] else "FAIL ({} items)".format(
            len(ev["failures"]))))
        for f in ev["failures"]:
            L.append("        {} {}: {:.3f} > {}".format(*f))
    rc = res["refcheck"]
    L.append("Reference check (S3 vs S4, same rule): {}{}".format(
        "PASS" if rc["pass"] else "FAIL ({} items)".format(len(rc["failures"])),
        "" if ref == REF else " [reported; the R' round has no further points]"))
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
    ap.add_argument("--out", help="write phase0a-report[-Rp].txt and .json here")
    ap.add_argument("--ref", choices=[REF, REF_PRIME], default=REF,
                    help="reference: R, or R' (Rp) after the failed reference check")
    a = ap.parse_args(argv)
    commit = git("rev-parse", "HEAD")
    clean = not git("status", "--porcelain")
    if a.out and not clean:
        raise SystemExit("refusing: uncommitted changes (a registered report records a "
                         "clean commit)")
    try:
        frames = {n: load_frame(Path(a.runs) / n, a.ref == REF_PRIME) for n in FRAMES}
        res = analyse(frames, a.ref)
    except ReportError as e:
        raise SystemExit("refusing: {}".format(e))
    text = render(res, commit, clean)
    sys.stdout.write(text)
    if a.out:
        out = Path(a.out)
        out.mkdir(parents=True, exist_ok=True)
        stem = "phase0a-report" + ("-Rp" if a.ref == REF_PRIME else "")
        (out / (stem + ".txt")).write_text(text)
        res = dict(res, commit=commit, runs=str(Path(a.runs).resolve()),
                   tolerances={"force_meV_A": TOL_F, "ddE_meV_atom": TOL_E,
                               "stress_GPa": TOL_S, "stress_check_GPa": TOL_NUM,
                               "cost_tie": TIE, "stress_in_rule": STRESS_IN_RULE},
                   units={"hartree_eV": HA_EV, "bohr_A": BOHR_A})
        (out / (stem + ".json")).write_text(json.dumps(res, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
