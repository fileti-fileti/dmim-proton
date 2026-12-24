#!/usr/bin/env python3
"""Prepare and read the CG relabel of NaFSI frames with no or a wrong SCF state
(docs/phase1-dataset.md, "NaFSI frames: CG relabel").

First CG retest (src/prep_label_retry.py, job 4842): CG converged na-1-4/s019410 (DIIS: 196
outer iterations) 7.55 eV below its DIIS label, within its neighbours' range, while the
DIIS label lies ~10 MAD above the source median: slow DIIS reached a higher SCF state.
Rule (owner's ok 2026-12-24, before any run of this script):
1. Method check: the CG input (inputs/labels/label_na_cg.inp) on two normal NaFSI frames
   (CHECK_SOURCES: the pool frame with <= NORMAL_OUTER outer iterations, not flagged, whose
   energy is closest to its source median) must reproduce their DIIS labels: force RMSE
   <= TOL_F and |dE| per atom <= TOL_E (the tolerances of the first retest).
2. Relabel: the seven frames that aborted at the outer SCF cap and every frame whose DIIS
   energy lies more than MAD_MAX robust deviations (1.4826 x median absolute deviation)
   from the median of its source (energy screen of data/phase1-labels/; six on
   2026-12-24, all NaFSI). A CG label is accepted if it converged and either lies within
   MAD_MAX of the source median (median and MAD without the relabel frames) or reproduces
   its DIIS label (rule 1 tolerances); otherwise the frame is dropped and counted.
3. If the method check fails, no CG label is used, and the relabel frames are dropped.
Frames the first retest already ran with the same CG input are reused (checksums checked).

--check computes the screen and the frames and writes nothing. --layout
NODE:PARTITION:NTASKS:CPT writes runs/phase1-labels-na-cg/ (refuses a dirty tree, an
existing dir, a screen that differs from FLAGGED, a non-NaFSI flagged frame, and a reused
frame still running). --compare reads the outputs and applies the rule. Nothing is
submitted. Standard library only; Python >= 3.6.
"""
import argparse
import datetime
import json
import re
import shutil
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
import prep_label_retry as r1  # noqa: E402
from extract_labels import read_label  # noqa: E402
from label_test_report import git, sha256  # noqa: E402
from prep_400k_runs import fill  # noqa: E402
from prep_labels import parse_layout  # noqa: E402

SRC_RUNS = ROOT / "runs" / "phase1-labels"
RETRY1 = ROOT / "runs" / "phase1-labels-na-retry"
OUT = ROOT / "runs" / "phase1-labels-na-cg"
DATA = ROOT / "data" / "phase1-labels"
CG_INPUT = r1.CG_INPUT
TEMPLATE = r1.TEMPLATE

MAD_MAX = 4.0                 # robust deviations from the source median
MAD_K = 1.4826                # MAD -> sigma of a normal distribution
NORMAL_OUTER = 7              # outer SCF iterations of a normal frame
CHECK_SOURCES = ("na-1-1", "na-1-8")
TOL_F, TOL_E = r1.TOL_F, r1.TOL_E
STALLED = list(r1.STALLED)
FLAGGED = ["na-1-1/s010256", "na-1-4/s005010", "na-1-4/s019410", "na-1-4/s064834",
           "na-1-8/s005604", "na-1-8/s063081"]   # the screen on 2026-12-24
HEAD = re.compile(r'REF_energy=(\S+).*?set=(\S+).*?frame="([^"]+)"')


def dataset_energies(data=None):
    """{source: [(frame, set, energy eV, outer iterations)]} of data/phase1-labels/."""
    data = Path(data or DATA)
    man = json.loads((data / "MANIFEST.json").read_text())
    outer = {f["frame"]: f["outer_scf_iter"] for f in man["frames"]}
    out = {}
    for name in sorted(man["files"]):
        for line in (data / name).read_text().split("\n"):
            m = HEAD.search(line)
            if m:
                e, st, fr = float(m.group(1)), m.group(2), m.group(3)
                out.setdefault(fr.split("/")[0], []).append((fr, st, e, outer[fr]))
    return out, man


def robust(values):
    med = statistics.median(values)
    mad = MAD_K * statistics.median([abs(v - med) for v in values])
    return med, mad


def screen(energies):
    """Frames more than MAD_MAX robust deviations from their source median."""
    flagged = []
    for src, rows in sorted(energies.items()):
        med, mad = robust([e for _, _, e, _ in rows])
        flagged += [fr for fr, _, e, _ in rows if abs(e - med) > MAD_MAX * mad]
    return sorted(flagged)


def references(energies, relabel):
    """Per source: median and MAD without the relabel frames."""
    out = {}
    for src, rows in energies.items():
        med, mad = robust([e for fr, _, e, _ in rows if fr not in relabel])
        out[src] = {"median_eV": med, "mad_eV": mad}
    return out


def check_frames(energies, flagged):
    """The method-check frame of each CHECK_SOURCES source."""
    out = []
    for src in CHECK_SOURCES:
        med, _ = robust([e for _, _, e, _ in energies[src]])
        rows = [(abs(e - med), fr) for fr, st, e, n in energies[src]
                if st == "pool" and n <= NORMAL_OUTER and fr not in flagged]
        out.append(min(rows)[1])
    return out


def plan(data=None):
    energies, man = dataset_energies(data)
    flagged = screen(energies)
    if flagged != sorted(FLAGGED):
        raise SystemExit("refusing: the energy screen gives {}, FLAGGED is {}".format(
            flagged, sorted(FLAGGED)))
    if any(not fr.startswith("na-") for fr in flagged):
        raise SystemExit("refusing: a flagged frame is not NaFSI (a new decision)")
    failed = sorted(f["frame"] for f in man["failed"])
    if failed != sorted(STALLED):
        raise SystemExit("refusing: failed frames {} differ from the seven".format(failed))
    relabel = STALLED + FLAGGED
    refs = references(energies, set(relabel))
    diis = {fr: e for rows in energies.values() for fr, _, e, _ in rows}
    return {"check": check_frames(energies, set(flagged)), "relabel": relabel,
            "refs": refs, "diis_eV": {fr: diis.get(fr) for fr in relabel},
            "manifest_commit": man["commit"]}


def reusable(d):
    """The first retest's output of d if it has finished (converged or aborted), else None;
    refuses one that is still running."""
    fdir = RETRY1 / d
    if not (fdir / "label.out").exists():
        return None
    lab, reasons = read_label(fdir)
    if lab is None and r1.pending({"converged": False, "reasons": reasons}):
        raise SystemExit("refusing: {} is still running in the first retest".format(fdir))
    if sha256(fdir / "label.inp") != sha256(CG_INPUT):
        raise SystemExit("refusing: {} ran another input".format(fdir))
    if sha256(fdir / "coords.inc") != sha256(SRC_RUNS / d / "coords.inc"):
        raise SystemExit("refusing: {} has other coordinates".format(fdir))
    return fdir


def prepare(layout_text):
    if git("status", "--porcelain"):
        raise SystemExit("refusing: uncommitted changes (runs record a clean commit)")
    if OUT.exists():
        raise SystemExit("refusing: {} exists".format(OUT))
    machine, module, partitions = r1.machine_info()
    if module == "unknown":
        raise SystemExit("refusing: CP2K module unknown for {}".format(machine))
    node, part, ntasks, cpt = parse_layout(layout_text, partitions)
    cg = r1.cg_text(r1.base_text())
    if CG_INPUT.read_text() != cg:
        raise SystemExit("refusing: {} differs from the generated text".format(CG_INPUT))
    p = plan()
    frames, to_run = {}, []
    for d in p["check"] + p["relabel"]:
        src = SRC_RUNS / d
        info = json.loads((src.parent / "RUN_INFO.json").read_text())
        if sha256(src / "label.inp") != info["label_input_sha256"]:
            raise SystemExit("refusing: {}/label.inp differs from its RUN_INFO.json".format(d))
        old = reusable(d)
        fr = {"role": "check" if d in p["check"] else "relabel",
              "reason": ("normal" if d in p["check"] else
                         "stalled" if d in STALLED else "energy outlier"),
              "coords_sha256": sha256(src / "coords.inc"),
              "original_label_sha256": (sha256(src / "label.out")
                                        if (src / "label.out").exists() else None)}
        if old is not None:
            fr["reused_from"] = {"file": str(old / "label.out"),
                                 "sha256": sha256(old / "label.out")}
        else:
            to_run.append(d)
        frames[d] = fr
    commit = git("rev-parse", "HEAD")
    (OUT / "chunks").mkdir(parents=True)
    for d, fr in frames.items():
        fdir = OUT / d
        fdir.mkdir(parents=True)
        for name in ("coords.inc", "cell.inc"):
            shutil.copyfile(str(SRC_RUNS / d / name), str(fdir / name))
        (fdir / "label.inp").write_text(cg)
        if "reused_from" in fr:
            shutil.copyfile(fr["reused_from"]["file"], str(fdir / "label.out"))
    (OUT / "chunks" / "cg.txt").write_text("\n".join(to_run) + "\n")
    job = OUT / "job-{}.sh".format(node)
    job.write_text(fill(TEMPLATE.read_text(), {"NODE": node, "PARTITION": part,
                                               "NTASKS": ntasks, "CPT": cpt,
                                               "MODULE": module}))
    info = {"commit": commit, "created": datetime.datetime.now().isoformat(timespec="seconds"),
            "machine": machine, "cp2k_module": module, "doc": "docs/phase1-dataset.md",
            "source_runs": str(SRC_RUNS), "label_input": str(CG_INPUT.relative_to(ROOT)),
            "label_input_sha256": sha256(CG_INPUT), "manifest_commit": p["manifest_commit"],
            "rule": {"force_rmse_meV_A": TOL_F, "dE_meV_atom": TOL_E, "mad_max": MAD_MAX,
                     "mad_k": MAD_K, "normal_outer": NORMAL_OUTER},
            "references": p["refs"], "diis_energy_eV": p["diis_eV"], "frames": frames,
            "chunk": to_run,
            "job": {"file": job.name, "node": node, "partition": part,
                    "layout": "{} MPI x {} threads".format(ntasks, cpt), "cpus": ntasks * cpt,
                    "sha256": sha256(job)}}
    (OUT / "RUN_INFO.json").write_text(json.dumps(info, indent=1) + "\n")
    print("{}: {} frames ({} check, {} relabel), {} to run, {} reused; {}".format(
        OUT, len(frames), len(p["check"]), len(p["relabel"]), len(to_run),
        len(frames) - len(to_run), job.name))


def reproduces(new, old):
    rmse = r1.force_rmse_meV(new["forces"], old["forces"])
    de = (new["energy"] - old["energy"]) / len(new["els"]) * 1000.0
    return rmse, de, rmse <= TOL_F and abs(de) <= TOL_E


def compare(out=None):
    out = Path(out or OUT)
    info = json.loads((out / "RUN_INFO.json").read_text())
    src_runs = Path(info["source_runs"])
    res, rows = {}, []
    for d, fr in info["frames"].items():
        fdir = out / d
        if sha256(fdir / "label.inp") != info["label_input_sha256"] or \
                sha256(fdir / "coords.inc") != fr["coords_sha256"]:
            raise SystemExit("refusing: {}: input or coords differ from RUN_INFO.json".format(d))
        if "reused_from" in fr and sha256(fdir / "label.out") != fr["reused_from"]["sha256"]:
            raise SystemExit("refusing: {}: reused label.out changed".format(d))
        lab, reasons = read_label(fdir)
        r = {"role": fr["role"], "reason": fr["reason"], "converged": lab is not None,
             "pending": lab is None and r1.pending({"converged": False, "reasons": reasons})}
        old = None
        if fr["original_label_sha256"]:
            orig = src_runs / d
            if sha256(orig / "label.out") != fr["original_label_sha256"]:
                raise SystemExit("refusing: {}/label.out changed since the prep".format(orig))
            old, _ = read_label(orig)
        if lab:
            ref = info["references"][d.split("/")[0]]
            r["dev_mad"] = (lab["energy"] - ref["median_eV"]) / ref["mad_eV"]
            r["outer"] = lab["outer_scf_iter"]
            if old:
                r["rmse_meV_A"], r["dE_meV_atom"], r["reproduces"] = reproduces(lab, old)
                r["dE_eV"] = lab["energy"] - old["energy"]
            r["accepted"] = (fr["role"] == "relabel" and
                             (abs(r["dev_mad"]) <= MAD_MAX or r.get("reproduces", False)))
        res[d] = r
        state = ("pending" if r["pending"] else
                 "not converged: " + "; ".join(reasons) if not lab else
                 "converged ({} outer), {:+.1f} MAD".format(r["outer"], r["dev_mad"]))
        if "rmse_meV_A" in r:
            state += "; vs DIIS: force RMSE {:.3f} meV/A, dE {:+.4f} meV/atom ({:+.3f} eV)".format(
                r["rmse_meV_A"], r["dE_meV_atom"], r["dE_eV"])
        rows.append("  {} ({}, {}): {}".format(d, fr["role"], fr["reason"], state))
    checks = [r for r in res.values() if r["role"] == "check"]
    if any(r["pending"] for r in res.values()):
        verdict = "not finished"
    elif all(r["converged"] and r["reproduces"] for r in checks):
        acc = sorted(d for d, r in res.items() if r.get("accepted"))
        verdict = "method check passes: {} of {} relabel frames accepted ({} dropped)".format(
            len(acc), sum(1 for r in res.values() if r["role"] == "relabel"),
            sum(1 for r in res.values() if r["role"] == "relabel" and not r.get("accepted")))
    else:
        verdict = "method check fails: no CG label used; the relabel frames are dropped"
    print("\n".join(["CG relabel ({})".format(out)] + rows + ["verdict: " + verdict]))
    return res, verdict


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--check", action="store_true", help="screen and frames; write nothing")
    g.add_argument("--layout", metavar="NODE:PARTITION:NTASKS:CPT",
                   help="write the run dir for this layout (the owner's)")
    g.add_argument("--compare", action="store_true", help="read the outputs, apply the rule")
    a = ap.parse_args(argv)
    if a.check:
        p = plan()
        print("check frames: " + ", ".join(p["check"]))
        print("relabel ({}): {}".format(len(p["relabel"]), ", ".join(p["relabel"])))
        for src, ref in sorted(p["refs"].items()):
            if src.startswith("na-"):
                print("  {}: median {:.3f} eV, MAD {:.3f} eV (without the relabel frames)".format(
                    src, ref["median_eV"], ref["mad_eV"]))
    elif a.layout:
        prepare(a.layout)
    else:
        compare()
    return 0


if __name__ == "__main__":
    sys.exit(main())
