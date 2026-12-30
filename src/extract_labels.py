#!/usr/bin/env python3
"""Extract the Phase 1 labels into extended XYZ (docs/phase1-dataset.md).

Reads runs/phase1-labels/ (written by src/prep_labels.py): for every frame of every source
RUN_INFO.json that passed the physical filter, its label.out (CP2K single point, label input
R). A frame is ok when its output ended, the outer SCF loop converged, no SCF failed, and it
holds exactly one block of each label (energy, forces, analytical stress, Mulliken and
Hirshfeld net charges, Berry-phase dipole) over the atoms of its coords.inc. Any other frame
is listed as failed, with its reasons, and stays out of the dataset.

Output units and conventions (ASE / MACE extended XYZ):
- REF_energy: eV (CP2K total FORCE_EVAL energy); REF_forces: eV/A;
- REF_stress: eV/A^3, Voigt order xx yy zz yz xz xy, symmetric part, ASE sign: minus the
  tensor CP2K prints (CP2K prints P = +tr/3, docs/phase0a-label-settings.md; the ASE CP2K
  calculator negates CP2K's stress, ase/calculators/cp2k.py);
- REF_dipole: e*A, the Berry-phase dipole as printed, defined modulo the cell quantum
  (dipole_quantum, e*A, diagonal); hirshfeld_charges, mulliken_charges: e, per atom;
- positions (A) and cell: coords.inc and cell.inc, the geometry CP2K read (tokens copied).
Conversions: CODATA 2018 hartree and bohr (as src/label_test_report.py), exact SI e and c.

--check parses and checks every frame, prints the counts and the failed frames, writes
nothing. --out DIR writes <source>.<set>.extxyz (set: pool, transfer, test) and MANIFEST.json
(commit, units, files with sha256, every frame with its label.out sha256, failed frames); it
refuses a dirty tree and an existing DIR. Both refuse a label.inp whose checksum differs from
its RUN_INFO.json, a reused label.out whose checksum differs from its record, and frame
counts that differ from runs/phase1-labels/RUN_INFO.json.

--relabel DIR (runs/phase1-labels-na-cg/) applies the CG relabel rule as
src/prep_label_cg.py --compare does: an accepted frame takes its label from DIR, a dropped
one is listed as failed (its first label is not used either); the manifest lists both. It
refuses a relabel that has not finished, one made from another --runs, and a frame whose
geometry differs. Standard library only; Python >= 3.6.
"""
import argparse
import datetime
import json
import re
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from label_test_report import (BAD_SCF, BOHR_A, HA_EV, ReportError, git, num,  # noqa: E402
                               parse_output, sha256)

RUNS_DIR = ROOT / "runs" / "phase1-labels"
SETS = ("pool", "transfer", "test")

E_SI = 1.602176634e-19                  # C (exact, SI 2019)
C_SI = 299792458.0                      # m/s (exact)
F_EV_A = HA_EV / BOHR_A                 # eV/A per hartree/bohr
GPA_EV_A3 = 1e-21 / E_SI                # eV/A^3 per GPa (1 GPa = 1e-21 J/A^3)
DEBYE_EA = (1e-21 / C_SI) / (E_SI * 1e-10)   # e*A per Debye (1 D = 1e-21/c C m)
VOIGT = [(0, 0), (1, 1), (2, 2), (1, 2), (0, 2), (0, 1)]
PROPERTIES = "species:S:1:pos:R:3:REF_forces:R:3:hirshfeld_charges:R:1:mulliken_charges:R:1"

OUTER_OK = re.compile(r"outer SCF loop converged in\s+(\d+) iterations")
MULLIKEN_HEAD = "Mulliken Population Analysis"


def mulliken(text):
    """(element, net charge) of every Mulliken block (restricted run: 5 columns a row)."""
    lines = text.split("\n")
    out, i = [], 0
    while i < len(lines):
        if lines[i].strip() == MULLIKEN_HEAD:
            rows, j = [], i + 1
            while j < len(lines) and not lines[j].strip().startswith("# Total charge"):
                f = lines[j].split()
                if f and f[0].isdigit():
                    if len(f) != 5:
                        raise ReportError("unexpected Mulliken row: {!r}".format(lines[j]))
                    rows.append((f[1], num(f[4])))
                j += 1
            if j == len(lines):
                raise ReportError("Mulliken block without its total")
            out.append(rows)
            i = j
        i += 1
    return out


def read_coords(path):
    """Elements and coordinate tokens (A) of a coords.inc."""
    els, pos = [], []
    for line in path.read_text().split("\n"):
        f = line.split()
        if not f:
            continue
        if len(f) != 4:
            raise SystemExit("refusing: {}: unexpected line {!r}".format(path, line))
        els.append(f[0])
        pos.append(f[1:])
    return els, pos


def read_cell(path):
    """Cell lengths (tokens, A) of a cell.inc holding one ABC line (orthorhombic)."""
    f = path.read_text().split()
    if len(f) != 4 or f[0] != "ABC":
        raise SystemExit("refusing: {}: expected one 'ABC a b c' line".format(path))
    return f[1:]


def read_label(fdir):
    """(label, []) for an ok frame; (None, reasons) otherwise. Units of the output."""
    path = fdir / "label.out"
    if not path.exists():
        return None, ["no label.out"]
    text = path.read_text(errors="replace")
    reasons = []
    if "PROGRAM ENDED AT" not in text:
        reasons.append("not ended")
    if BAD_SCF.search(text):
        reasons.append("SCF not converged")
    outer = OUTER_OK.findall(text)
    if len(outer) != 1:
        reasons.append("{} 'outer SCF loop converged' lines".format(len(outer)))
    if reasons:
        return None, reasons
    try:
        p = parse_output(text)
        mull = mulliken(text)
    except (ReportError, KeyError, IndexError, ValueError) as e:
        return None, ["unreadable: {!r}".format(e)]
    blocks = {"energy": p["energy"], "force": p["forces"],
              "analytical stress": p["stress"].get("Analytical", []),
              "Hirshfeld": p["hirshfeld"], "Mulliken": mull, "dipole": p["dipole"]}
    reasons = ["{} {} blocks".format(len(v), k) for k, v in blocks.items() if len(v) != 1]
    if reasons:
        return None, reasons
    els, pos = read_coords(fdir / "coords.inc")
    f_els, frc = p["forces"][0]
    if f_els != els:
        reasons.append("force atoms differ from coords.inc")
    if [e for e, _ in mull[0]] != els:
        reasons.append("Mulliken atoms differ from coords.inc")
    if len(p["hirshfeld"][0]) != len(els):
        reasons.append("{} Hirshfeld charges for {} atoms".format(len(p["hirshfeld"][0]),
                                                                 len(els)))
    dip = p["dipole"][0]
    if None in dip["quantum"]:
        reasons.append("no Berry-phase cell quantum")
    if reasons:
        return None, reasons
    s = p["stress"]["Analytical"][0]
    return {"els": els, "pos": pos, "cell": read_cell(fdir / "cell.inc"),
            "energy": p["energy"][0] * HA_EV,
            "forces": [[x * F_EV_A for x in row] for row in frc],
            "stress": [-0.5 * (s[i][j] + s[j][i]) * GPA_EV_A3 for i, j in VOIGT],
            "stress_asym_GPa": max(abs(s[i][j] - s[j][i]) for i in range(3) for j in range(3)),
            "dipole": [x * DEBYE_EA for x in dip["mu"]],
            "dipole_quantum": [x * DEBYE_EA for x in dip["quantum"]],
            "hirshfeld": p["hirshfeld"][0], "mulliken": [q for _, q in mull[0]],
            "outer_scf_iter": int(outer[0]), "wall_s": p["wall_s"],
            "label_sha256": sha256(path)}, []


def read_relabel(rdir, runs):
    """The CG relabel rule (src/prep_label_cg.py) applied to rdir: accepted and dropped
    frames, with the record for the manifest."""
    import prep_label_cg as cg   # here, not at the top: it imports this module
    info = json.loads((rdir / "RUN_INFO.json").read_text())
    if Path(info["source_runs"]).resolve() != runs.resolve():
        raise SystemExit("refusing: {} relabels {}, not {}".format(
            rdir, info["source_runs"], runs))
    res, verdict = cg.compare(rdir)
    if verdict == "not finished":
        raise SystemExit("refusing: the relabel in {} has not finished".format(rdir))
    passed = verdict.startswith("method check passes")
    frames = {d: {"accepted": passed and bool(r.get("accepted")), "reason": r["reason"],
                  "first_label_sha256": info["frames"][d]["original_label_sha256"]}
              for d, r in res.items() if r["role"] == "relabel"}
    return {"dir": str(rdir.resolve()), "run_info_sha256": sha256(rdir / "RUN_INFO.json"),
            "label_input": info["label_input"],
            "label_input_sha256": info["label_input_sha256"], "verdict": verdict,
            "frames": frames}


def collect(runs, relabel=None):
    """Every selected frame of every source: ok labels and failed frames. relabel: the CG
    relabel run dir, or None."""
    rel = read_relabel(relabel, runs) if relabel else None
    todo = dict(rel["frames"]) if rel else {}
    top = json.loads((runs / "RUN_INFO.json").read_text())
    sources = sorted(d for d in runs.iterdir() if (d / "RUN_INFO.json").is_file())
    ok, failed, n_dirs, n_reused, dropped = [], [], 0, 0, 0
    for sdir in sources:
        info = json.loads((sdir / "RUN_INFO.json").read_text())
        for fr in info["frames"]:
            if fr["filter"]:
                dropped += 1
                continue
            if fr["set"] not in SETS:
                raise SystemExit("refusing: {}: unknown set {}".format(fr["dir"], fr["set"]))
            n_dirs += 1
            fdir = runs / fr["dir"]
            if sha256(fdir / "label.inp") != info["label_input_sha256"]:
                raise SystemExit("refusing: {}: label.inp differs from {}".format(
                    fr["dir"], sdir / "RUN_INFO.json"))
            if "reused_from" in fr:
                n_reused += 1
                if sha256(fdir / "label.out") != fr["reused_from"]["sha256"]:
                    raise SystemExit("refusing: {}: reused label.out differs from its "
                                     "record".format(fr["dir"]))
            meta = {"frame": fr["dir"], "source": info["source"], "set": fr["set"],
                    "step": fr["step"], "composition": info["composition"],
                    "reused": "reused_from" in fr}
            new = todo.pop(fr["dir"], None)
            if new is None:
                lab, reasons = read_label(fdir)
            elif new["accepted"]:
                for name in ("coords.inc", "cell.inc"):
                    if sha256(relabel / fr["dir"] / name) != sha256(fdir / name):
                        raise SystemExit("refusing: {}: {} of the relabel differs".format(
                            fr["dir"], name))
                lab, reasons = read_label(relabel / fr["dir"])
            else:
                lab, reasons = None, ["dropped by the CG relabel rule"]
            if lab is None:
                failed.append(dict(meta, reasons=reasons))
            else:
                ok.append(dict(meta, **lab))
    if (n_dirs, n_reused) != (top["to_run"] + top["reused"], top["reused"]):
        raise SystemExit("refusing: {} frame dirs ({} reused); {} says {} to run + {} "
                         "reused".format(n_dirs, n_reused, runs / "RUN_INFO.json",
                                         top["to_run"], top["reused"]))
    if todo:
        raise SystemExit("refusing: relabelled frames not in {}: {}".format(
            runs, ", ".join(sorted(todo))))
    return {"ok": ok, "failed": failed, "dropped": dropped, "relabel": rel,
            "sources": [s.name for s in sources]}


def fmt(x, spec="{:.8f}"):
    return " ".join(spec.format(v) for v in x)


def extxyz_frame(f):
    a, b, c = f["cell"]
    head = ['Lattice="{} 0.0 0.0 0.0 {} 0.0 0.0 0.0 {}"'.format(a, b, c),
            "Properties=" + PROPERTIES,
            "REF_energy={:.8f}".format(f["energy"]),
            'REF_stress="{}"'.format(fmt(f["stress"], "{:.10e}")),
            'REF_dipole="{}"'.format(fmt(f["dipole"])),
            'dipole_quantum="{}"'.format(fmt(f["dipole_quantum"])),
            "config_type={}".format(f["source"]), "set={}".format(f["set"]),
            "step={}".format(f["step"]), 'composition="{}"'.format(f["composition"]),
            'frame="{}"'.format(f["frame"]), 'pbc="T T T"']
    L = [str(len(f["els"])), " ".join(head)]
    for e, p, frc, qh, qm in zip(f["els"], f["pos"], f["forces"], f["hirshfeld"],
                                 f["mulliken"]):
        L.append("{:<2s} {} {} {:.6f} {:.6f}".format(e, " ".join(p), fmt(frc), qh, qm))
    return "\n".join(L) + "\n"


def summary(res):
    L = []
    for src in res["sources"]:
        parts = []
        for st in SETS:
            n_ok = sum(1 for f in res["ok"] if f["source"] == src and f["set"] == st)
            n_bad = sum(1 for f in res["failed"] if f["source"] == src and f["set"] == st)
            if n_ok or n_bad:
                parts.append("{} {}/{}".format(st, n_ok, n_ok + n_bad))
        it = [f["outer_scf_iter"] for f in res["ok"] if f["source"] == src]
        L.append("{}: {} ok; outer SCF iterations median {} max {}".format(
            src, ", ".join(parts), "{:g}".format(statistics.median(it)) if it else "-",
            max(it) if it else "-"))
    tot = {st: (sum(1 for f in res["ok"] if f["set"] == st),
                sum(1 for f in res["failed"] if f["set"] == st)) for st in SETS}
    L.append("total: ok {}, failed {}, dropped by the filter {} ({})".format(
        len(res["ok"]), len(res["failed"]), res["dropped"],
        ", ".join("{} {}+{}".format(st, *tot[st]) for st in SETS)))
    if res["ok"]:
        L.append("max |sigma_ij - sigma_ji| {:.3e} GPa".format(
            max(f["stress_asym_GPa"] for f in res["ok"])))
    if res["relabel"]:
        acc = [f["accepted"] for f in res["relabel"]["frames"].values()]
        L.append("relabelled frames: {} accepted, {} dropped".format(
            sum(acc), len(acc) - sum(acc)))
    L.append("failed frames: {}".format(len(res["failed"])))
    L += ["  {} ({}): {}".format(f["frame"], f["set"], "; ".join(f["reasons"]))
          for f in res["failed"]]
    return "\n".join(L) + "\n"


def write(res, out, commit, runs):
    out.mkdir(parents=True)
    files = {}
    for src in res["sources"]:
        for st in SETS:
            frames = sorted((f for f in res["ok"] if f["source"] == src and f["set"] == st),
                            key=lambda f: f["step"])
            if not frames:
                continue
            name = "{}.{}.extxyz".format(src, st)
            (out / name).write_text("".join(extxyz_frame(f) for f in frames))
            files[name] = {"frames": len(frames), "sha256": sha256(out / name)}
            for f in frames:
                f["file"] = name
    keep = ("frame", "source", "set", "step", "reused", "file", "label_sha256",
            "outer_scf_iter", "wall_s", "stress_asym_GPa")
    manifest = {
        "commit": commit, "created": datetime.datetime.now().isoformat(timespec="seconds"),
        "runs": str(runs.resolve()), "doc": "docs/phase1-dataset.md",
        "script": "src/extract_labels.py",
        "units": {"REF_energy": "eV", "REF_forces": "eV/A", "REF_stress": "eV/A^3",
                  "REF_dipole": "e*A", "dipole_quantum": "e*A", "pos": "A", "Lattice": "A",
                  "hirshfeld_charges": "e", "mulliken_charges": "e"},
        "constants": {"hartree_eV": HA_EV, "bohr_A": BOHR_A, "e_C": E_SI, "c_m_s": C_SI,
                      "force_eV_A_per_au": F_EV_A, "stress_eV_A3_per_GPa": GPA_EV_A3,
                      "dipole_eA_per_Debye": DEBYE_EA},
        "conventions": {"REF_stress": "Voigt xx yy zz yz xz xy, symmetric part, ASE sign "
                                      "(minus the tensor CP2K prints)",
                        "REF_dipole": "Berry phase, modulo dipole_quantum per axis"},
        "files": files, "dropped_by_filter": res["dropped"],
        "failed": res["failed"], "relabel": res["relabel"],
        "frames": [{k: f[k] for k in keep} for f in sorted(res["ok"],
                                                           key=lambda f: f["frame"])]}
    (out / "MANIFEST.json").write_text(json.dumps(manifest, indent=1) + "\n")
    return files


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--check", action="store_true", help="parse and check, write nothing")
    g.add_argument("--out", help="write the extxyz files and MANIFEST.json to this new dir")
    ap.add_argument("--runs", default=str(RUNS_DIR), help="the Phase 1 label run dir")
    ap.add_argument("--relabel", help="the CG relabel run dir; its accepted labels replace "
                                      "the first ones")
    a = ap.parse_args(argv)
    if a.out:
        if git("status", "--porcelain"):
            raise SystemExit("refusing: uncommitted changes (the manifest records a clean "
                             "commit)")
        if Path(a.out).exists():
            raise SystemExit("refusing: {} exists".format(a.out))
    runs = Path(a.runs)
    res = collect(runs, Path(a.relabel) if a.relabel else None)
    sys.stdout.write(summary(res))
    if a.out:
        files = write(res, Path(a.out), git("rev-parse", "HEAD"), runs)
        print("{}: {} files, {} frames; MANIFEST.json".format(
            a.out, len(files), sum(v["frames"] for v in files.values())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
