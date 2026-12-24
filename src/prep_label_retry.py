#!/usr/bin/env python3
"""Prepare and read the CG retest of the stalled NaFSI label frames (docs/phase1-dataset.md).

Seven NaFSI frames of runs/phase1-labels/ aborted at the outer SCF cap (200): their inner
loops fell from OT DIIS to steepest descent and never reached EPS_SCF. Option A (owner's ok
2026-12-24): the Na label input with OT MINIMIZER CG and LINESEARCH 2PNT instead of DIIS,
the outer SCF capped at 60 for the retest; everything else unchanged, so a converged label
is the same state as the other labels. Rule (fixed before any run):
- test chunk: the consistency frame (converged with DIIS after 196 outer iterations) must
  converge and reproduce its label (force RMSE <= TOL_F, |dE| per atom <= TOL_E), and the
  stalled test frame must converge within the cap;
- both pass: the six other stalled frames run with CG (rest chunk; owner's ok); one fails:
  option B (CG with PRECONDITIONER FULL_ALL) on the same two frames under the same rule.

--write-input writes inputs/labels/label_na_cg.inp (refuses one that differs).
--layout NODE:PARTITION:NTASKS:CPT writes runs/phase1-labels-na-retry/ (refuses a dirty tree,
an existing dir, a CG input that differs from the generated text, and failed frames in
data/phase1-labels/MANIFEST.json other than the seven):
  <source>/sNNNNNN/  label.inp (the CG input), coords.inc and cell.inc copied from
                     runs/phase1-labels/ (checksums recorded)
  chunks/test.txt    the consistency frame, then the stalled test frame
  chunks/rest.txt    the other six stalled frames
  job-<node>.sh      inputs/phase1-labels/job.sh for that layout
  RUN_INFO.json
--compare reads the outputs that exist and applies the rule. Nothing is submitted.
Standard library only; Python >= 3.6.
"""
import argparse
import datetime
import json
import math
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
import machine_config  # noqa: E402
import write_label_input  # noqa: E402
from extract_labels import read_label  # noqa: E402
from label_test_report import git, sha256  # noqa: E402
from prep_400k_runs import fill  # noqa: E402
from prep_labels import parse_layout  # noqa: E402

SRC_RUNS = ROOT / "runs" / "phase1-labels"
RETRY = ROOT / "runs" / "phase1-labels-na-retry"
MANIFEST = ROOT / "data" / "phase1-labels" / "MANIFEST.json"
BASE_INPUT = ROOT / "inputs" / "labels" / "label_na.inp"
CG_INPUT = ROOT / "inputs" / "labels" / "label_na_cg.inp"
TEMPLATE = ROOT / "inputs" / "phase1-labels" / "job.sh"

CONSISTENCY = "na-1-4/s019410"        # converged with DIIS after 196 outer iterations
TEST_STALLED = "na-1-1/s019013"
STALLED = ["na-1-1/s014343", "na-1-1/s019013", "na-1-1/s028355", "na-1-1/s035945",
           "na-1-1/s065202", "na-1-1/s065702", "na-1-8/s023590"]
TOL_F = 1.0                            # meV/A, force RMSE vs the DIIS label
TOL_E = 0.01                           # meV/atom, |dE| vs the DIIS label

HEADER_OLD = ("# Phase 1 label input, NaFSI boxes, Na kind with D3 off for its pairs "
              "(ADR-0106) (docs/phase1-dataset.md).\n")
HEADER_NEW = ("# Phase 1 label input, NaFSI boxes, Na kind with D3 off for its pairs "
              "(ADR-0106), CG retest of the stalled frames (docs/phase1-dataset.md):\n"
              "# label_na.inp with OT MINIMIZER CG, LINESEARCH 2PNT and OUTER_SCF MAX_SCF 60; "
              "written by src/prep_label_retry.py.\n")
CHANGES = [(HEADER_OLD, HEADER_NEW),
           ("        MINIMIZER DIIS\n", "        MINIMIZER CG\n        LINESEARCH 2PNT\n"),
           ("      &OUTER_SCF\n        MAX_SCF 200\n", "      &OUTER_SCF\n        MAX_SCF 60\n")]


def cg_text(base):
    """The CG input: the Na label input with the CHANGES, each applied exactly once."""
    for old, new in CHANGES:
        if base.count(old) != 1:
            raise SystemExit("refusing: {!r} is not in the Na label input exactly once".format(
                old.strip()))
        base = base.replace(old, new)
    return base


def base_text():
    text = BASE_INPUT.read_text()
    if text != write_label_input.text(True):
        raise SystemExit("refusing: {} differs from src/write_label_input.py".format(BASE_INPUT))
    return text


def write_input():
    new = cg_text(base_text())
    if CG_INPUT.exists():
        if CG_INPUT.read_text() != new:
            raise SystemExit("refusing: {} differs from the generated text".format(CG_INPUT))
        print("{}: up to date".format(CG_INPUT))
    else:
        CG_INPUT.write_text(new)
        print("{}: written".format(CG_INPUT))


def machine_info():
    machine = machine_config.detect(ROOT)
    cfg = machine_config.load(machine, ROOT)
    return machine, cfg["modules"]["cp2k"], cfg["partitions"]


def check_manifest():
    man = json.loads(MANIFEST.read_text())
    failed = sorted(f["frame"] for f in man["failed"])
    if failed != sorted(STALLED):
        raise SystemExit("refusing: failed frames in {} are {}, expected the seven".format(
            MANIFEST, failed))
    ok = {f["frame"]: f for f in man["frames"]}
    if CONSISTENCY not in ok:
        raise SystemExit("refusing: {} is not an ok frame of {}".format(CONSISTENCY, MANIFEST))
    return man


def prepare(layout_text):
    if git("status", "--porcelain"):
        raise SystemExit("refusing: uncommitted changes (runs record a clean commit)")
    if RETRY.exists():
        raise SystemExit("refusing: {} exists".format(RETRY))
    machine, module, partitions = machine_info()
    if module == "unknown":
        raise SystemExit("refusing: CP2K module unknown for {}".format(machine))
    node, part, ntasks, cpt = parse_layout(layout_text, partitions)
    cg = cg_text(base_text())
    if not CG_INPUT.exists() or CG_INPUT.read_text() != cg:
        raise SystemExit("refusing: {} missing or differs (run --write-input, commit)".format(
            CG_INPUT))
    man = check_manifest()
    frames = {}
    for d in [CONSISTENCY] + STALLED:
        src = SRC_RUNS / d
        info = json.loads((src.parent / "RUN_INFO.json").read_text())
        if info["label_input"] != "inputs/labels/label_na.inp":
            raise SystemExit("refusing: {} was not labelled with label_na.inp".format(d))
        if sha256(src / "label.inp") != info["label_input_sha256"]:
            raise SystemExit("refusing: {}/label.inp differs from its RUN_INFO.json".format(d))
        lab, reasons = read_label(src)
        if (d == CONSISTENCY) != (lab is not None):
            raise SystemExit("refusing: {} is {}".format(d, "ok" if lab else "failed: " +
                                                         "; ".join(reasons)))
        frames[d] = {"role": "consistency" if d == CONSISTENCY else "stalled",
                     "chunk": "test" if d in (CONSISTENCY, TEST_STALLED) else "rest",
                     "original": d,
                     "original_label_sha256": sha256(src / "label.out"),
                     "coords_sha256": sha256(src / "coords.inc"),
                     "cell_sha256": sha256(src / "cell.inc")}
    commit = git("rev-parse", "HEAD")
    (RETRY / "chunks").mkdir(parents=True)
    for d in frames:
        fdir = RETRY / d
        fdir.mkdir(parents=True)
        for name in ("coords.inc", "cell.inc"):
            shutil.copyfile(str(SRC_RUNS / d / name), str(fdir / name))
        (fdir / "label.inp").write_text(cg)
    chunks = {"test": [CONSISTENCY, TEST_STALLED],
              "rest": [d for d in STALLED if d != TEST_STALLED]}
    for name, items in chunks.items():
        (RETRY / "chunks" / (name + ".txt")).write_text("\n".join(items) + "\n")
    job = RETRY / "job-{}.sh".format(node)
    job.write_text(fill(TEMPLATE.read_text(), {"NODE": node, "PARTITION": part,
                                               "NTASKS": ntasks, "CPT": cpt,
                                               "MODULE": module}))
    info = {"commit": commit, "created": datetime.datetime.now().isoformat(timespec="seconds"),
            "machine": machine, "cp2k_module": module, "doc": "docs/phase1-dataset.md",
            "source_runs": str(SRC_RUNS),
            "label_input": str(CG_INPUT.relative_to(ROOT)), "label_input_sha256": sha256(CG_INPUT),
            "base_input": str(BASE_INPUT.relative_to(ROOT)),
            "base_input_sha256": sha256(BASE_INPUT),
            "changes": [[o.strip(), n.strip()] for o, n in CHANGES[1:]],
            "manifest_sha256": sha256(MANIFEST), "manifest_commit": man["commit"],
            "rule": {"consistency_frame": CONSISTENCY, "test_stalled_frame": TEST_STALLED,
                     "force_rmse_meV_A": TOL_F, "dE_meV_atom": TOL_E},
            "frames": frames, "chunks": chunks,
            "job": {"file": job.name, "node": node, "partition": part,
                    "layout": "{} MPI x {} threads".format(ntasks, cpt), "cpus": ntasks * cpt,
                    "sha256": sha256(job)}}
    (RETRY / "RUN_INFO.json").write_text(json.dumps(info, indent=1) + "\n")
    print("{}: {} frames (test {}, rest {}); {}; input {}".format(
        RETRY, len(frames), len(chunks["test"]), len(chunks["rest"]), job.name,
        info["label_input_sha256"][:12]))


def pending(r):
    """No output yet, or an output that has not ended without an SCF failure (running or
    killed); an outer SCF that hits its cap aborts with 'SCF run NOT converged'."""
    return not r["converged"] and "SCF not converged" not in r["reasons"]


def force_rmse_meV(fa, fb):
    s = sum((a - b) ** 2 for x, y in zip(fa, fb) for a, b in zip(x, y))
    return math.sqrt(s / (3.0 * len(fa))) * 1000.0


def compare(retry=None):
    retry = Path(retry or RETRY)
    info = json.loads((retry / "RUN_INFO.json").read_text())
    cpus, rows, res = info["job"]["cpus"], [], {}
    for d, fr in info["frames"].items():
        fdir = retry / d
        if sha256(fdir / "label.inp") != info["label_input_sha256"] or \
                sha256(fdir / "coords.inc") != fr["coords_sha256"]:
            raise SystemExit("refusing: {}: input or coords differ from RUN_INFO.json".format(d))
        lab, reasons = read_label(fdir)
        r = {"converged": lab is not None, "reasons": reasons}
        if lab:
            r.update(outer=lab["outer_scf_iter"], core_h=(lab["wall_s"] or 0) * cpus / 3600.0)
        if lab and fr["role"] == "consistency":
            orig = Path(info["source_runs"]) / fr["original"]
            if sha256(orig / "label.out") != fr["original_label_sha256"]:
                raise SystemExit("refusing: {}/label.out changed since the prep".format(orig))
            old, why = read_label(orig)
            if old is None or old["els"] != lab["els"]:
                raise SystemExit("refusing: original {} unreadable: {}".format(d, why))
            r["rmse_meV_A"] = force_rmse_meV(lab["forces"], old["forces"])
            r["dE_meV_atom"] = (lab["energy"] - old["energy"]) / len(lab["els"]) * 1000.0
            r["reproduces"] = (r["rmse_meV_A"] <= TOL_F and abs(r["dE_meV_atom"]) <= TOL_E)
        res[d] = r
        state = ("converged in {} outer iterations, {:.1f} core-h".format(r["outer"],
                                                                         r["core_h"])
                 if lab else "not converged: " + "; ".join(reasons))
        if "rmse_meV_A" in r:
            state += "; vs DIIS label: force RMSE {:.3f} meV/A, dE {:+.4f} meV/atom".format(
                r["rmse_meV_A"], r["dE_meV_atom"])
        rows.append("  {} ({}, {}): {}".format(d, fr["role"], fr["chunk"], state))
    c, s = res[info["rule"]["consistency_frame"]], res[info["rule"]["test_stalled_frame"]]
    if pending(c) or pending(s):
        verdict = "test chunk not finished (no output, or running / killed before the end)"
    elif c["converged"] and c["reproduces"] and s["converged"]:
        verdict = ("option A passes: run chunks/rest.txt with the CG input (owner's ok)")
    else:
        verdict = ("option A fails ({}): option B (CG + PRECONDITIONER FULL_ALL) on the same "
                   "two frames, same rule".format("; ".join(
                       ([] if c["converged"] else ["consistency frame not converged"]) +
                       ([] if not c["converged"] or c["reproduces"] else
                        ["consistency frame outside the tolerance"]) +
                       ([] if s["converged"] else ["stalled test frame not converged"]))))
    rest = [d for d, fr in info["frames"].items() if fr["chunk"] == "rest"]
    n_rest = sum(1 for d in rest if res[d]["converged"])
    text = "\n".join(["CG retest ({}; rule: force RMSE <= {} meV/A, |dE| <= {} meV/atom)".format(
        retry, TOL_F, TOL_E)] + rows + [
        "rest chunk: {} of {} converged".format(n_rest, len(rest)), "verdict: " + verdict])
    print(text)
    return res, verdict


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--write-input", action="store_true", help="write the CG input")
    g.add_argument("--layout", metavar="NODE:PARTITION:NTASKS:CPT",
                   help="write the retest run dir for this layout (the owner's)")
    g.add_argument("--compare", action="store_true", help="read the outputs, apply the rule")
    a = ap.parse_args(argv)
    if a.write_input:
        write_input()
    elif a.layout:
        prepare(a.layout)
    else:
        compare()
    return 0


if __name__ == "__main__":
    sys.exit(main())
