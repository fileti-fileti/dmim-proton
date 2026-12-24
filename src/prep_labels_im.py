#!/usr/bin/env python3
"""Select, filter and lay out the HFSI:Im 1:4 label frames (docs/phase1-dataset.md, Im).

The Phase 1 protocol of src/prep_labels.py applied to the Im 1:4 seed PROD (job 4685,
runs/phase0b-seeds/hfsi-im-1-4/PROD-pos-1.xyz): the 50 fs grid over the pool (steps
100-7,000) and the test block (8,100-10,000), the same physical filter and thresholds, the
label input inputs/labels/label_hplus.inp unchanged, chunks of <= 20 frames. Two points
differ, because the base is Im (C3H4N2) and its proton moves by relay:
- topology: the bonds of FSI and Im (4 C-N, 1 C-C, 3 C-H per Im; N-H bonds are not in the
  topology, as the acidic H of DMIm), checked against the formula;
- transfer subset: the excess proton changes identity at each relay step, so the census
  takes every H bonded to an N in the first frame (one N1-H per Im plus the excess H of
  seed.json) and every Im N as a site: host = nearest heavy atom (a site), partner = the
  nearest site that hosts no H; candidate when R_NN <= DELTA_RNN_MAX and |delta| <
  TRANSFER_DELTA, on the 10 fs grid of the pool, at most TRANSFER_MAX frames evenly spaced
  (src/dimer_census.census_frame with these lists).
Writes runs/phase1-labels-im/ in the layout of runs/phase1-labels/ (one source, im-1-4),
which src/extract_labels.py --runs reads. --check selects and filters, prints the counts
and writes nothing. Refuses a dirty tree, an existing run dir, a label input that differs
from src/write_label_input.py, and bonds or N-H counts that differ from the formula.
Nothing is submitted. Standard library only; Python >= 3.6.
"""
import argparse
import datetime
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
import machine_config  # noqa: E402
import prep_labels as p  # noqa: E402
import write_label_input  # noqa: E402
from dimer_census import DELTA_RNN_MAX, HEAVY, N3_BOND, census_frame  # noqa: E402
from prep_400k_runs import fill  # noqa: E402
from swap_na_h import find_n3, mic, norm  # noqa: E402

RUNS_DIR = ROOT / "runs" / "phase1-labels-im"
SOURCE = ("im-1-4", "run", "runs/phase0b-seeds/hfsi-im-1-4", "PROD-pos-1.xyz", "prod", True)
LABEL = "label_hplus.inp"
PER_IM = {("C", "N"): 4, ("C", "C"): 1, ("C", "H"): 3}         # Im, C3H4N2
H_ON_N = 1.3                    # A, an H bonded to N (the seed's nh_cutoff)


def git(*args):
    return p.git(*args)


def expected_bonds_im(els):
    """Bond counts from the formula: FSI from F, Im from C; refuses other N counts."""
    n_fsi, rem_f = divmod(els.count("F"), 2)
    n_im, rem_c = divmod(els.count("C"), 3)
    if rem_f or rem_c or els.count("N") != n_fsi + 2 * n_im:
        raise ValueError("{} F, {} C and {} N do not make whole FSI and Im".format(
            els.count("F"), els.count("C"), els.count("N")))
    out = {k: v * n_fsi for k, v in p.PER_FSI.items()}
    out.update({k: v * n_im for k, v in PER_IM.items()})
    return out, n_im


def sites_and_nh(els, pos, cell, acidic):
    """Im N sites (N with exactly two C and no other heavy neighbour) and the H bonded to
    them (within H_ON_N) in one frame."""
    sites = find_n3(list(zip(els, pos)), cell, N3_BOND)
    nh = sorted(h for h, e in enumerate(els) if e == "H" and
                min(norm(mic(pos[h], pos[n], cell)) for n in sites) < H_ON_N)
    if not set(acidic) <= set(nh):
        raise ValueError("an excess H of seed.json is not bonded to an Im N")
    return sites, nh


def select_im(src):
    """Selected frames of the Im source: as prep_labels.select, Im topology and census."""
    xyz, cell, offsets = src["xyz"], src["cell"], src["offsets"]
    first = min(offsets)
    els, pos0 = p.read_frame(xyz, offsets[first])
    if any(els[h] != "H" for h in src["acidic"]):
        raise SystemExit("refusing: an acidic index of seed.json is not an H")
    topo = p.topology(els, pos0, cell, src["acidic"])
    try:
        want, n_im = expected_bonds_im(els)
        sites, nh = sites_and_nh(els, pos0, cell, src["acidic"])
    except ValueError as e:
        raise SystemExit("refusing: {}: {}".format(src["name"], e))
    got = p.bond_counts(topo)
    if got != want:
        raise SystemExit("refusing: {} step {} bonds {} differ from the formula {}".format(
            src["name"], first, p.fmt_bonds(got), p.fmt_bonds(want)))
    if len(sites) != 2 * n_im or len(nh) != n_im + len(src["acidic"]):
        raise SystemExit("refusing: {} Im N sites and {} N-H for {} Im and {} excess H".format(
            len(sites), len(nh), n_im, len(src["acidic"])))
    try:
        chosen = p.plan_steps(src["plan"], set(offsets))
    except ValueError as e:
        raise SystemExit("refusing: {}: {}".format(src["name"], e))
    heavy = [i for i, e in enumerate(els) if e in HEAVY]
    cands = []
    for s in p.transfer_grid(src["plan"]):
        if s not in offsets:
            raise SystemExit("refusing: {}: no step {}".format(src["name"], s))
        _, pos = p.read_frame(xyz, offsets[s])
        rec = p.transfer_record(census_frame(pos, nh, sites, heavy, cell))
        if rec:
            cands.append((s, rec))
    extra = {}
    for s, (h, rnn, dl) in p.evenly(cands, p.TRANSFER_MAX):
        chosen[s] = "transfer"
        extra[s] = {"H": h + 1, "R_NN_A": round(rnn, 4), "abs_delta_A": round(dl, 4)}
    frames = []
    for s in sorted(chosen):
        e, pos = p.read_frame(xyz, offsets[s])
        if e != els:
            raise SystemExit("refusing: {} step {}: element order changed".format(xyz, s))
        fr = {"step": s, "set": chosen[s], "filter": p.check_frame(els, pos, cell, topo)}
        if s in extra:
            fr["transfer"] = extra[s]
        fr["_pos"] = pos
        frames.append(fr)
    return {"els": els, "topo_step": first, "bonds": p.fmt_bonds(got),
            "n_im": n_im, "sites": len(sites), "nh_1based": [h + 1 for h in nh],
            "transfer_candidates": len(cands), "frames": frames}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true",
                    help="select and filter, print the counts, write nothing")
    ap.add_argument("--layout", action="append", default=[],
                    metavar="NODE:PARTITION:NTASKS:CPT", help="one job script per node")
    ap.add_argument("--chunk", type=int, default=p.CHUNK, help="frames per job")
    a = ap.parse_args(argv)
    machine = machine_config.detect(ROOT)
    cfg = machine_config.load(machine, ROOT)
    if not a.check:
        if not a.layout:
            raise SystemExit("--layout is required (the owner's node layouts)")
        if git("status", "--porcelain"):
            raise SystemExit("refusing: uncommitted changes (runs record a clean commit)")
        if RUNS_DIR.exists():
            raise SystemExit("refusing: {} exists".format(RUNS_DIR))
        module = cfg["modules"]["cp2k"]
        if module == "unknown":
            raise SystemExit("refusing: CP2K module unknown for {}".format(machine))
        layouts = [p.parse_layout(t, cfg["partitions"]) for t in a.layout]
    if a.chunk < 1:
        raise SystemExit("--chunk must be >= 1")
    label_text = (p.LABEL_INPUTS / LABEL).read_text()
    if label_text != write_label_input.text(False):
        raise SystemExit("refusing: {} differs from src/write_label_input.py".format(LABEL))
    src = p.load_source(SOURCE, {})
    src["sha256"] = p.sha256(src["xyz"])
    sel = select_im(src)
    print(p.counts_line(src["name"], sel), flush=True)
    print("  {} Im, {} N sites, {} N-H (bonds {})".format(sel["n_im"], sel["sites"],
                                                         len(sel["nh_1based"]), sel["bonds"]))
    for fr in sel["frames"]:
        if fr["filter"]:
            print("  step {} dropped: {}".format(fr["step"], "; ".join(fr["filter"][:3])))
    if a.check:
        return 0
    commit = git("rev-parse", "HEAD")
    sdir = RUNS_DIR / src["name"]
    (RUNS_DIR / "chunks").mkdir(parents=True)
    sdir.mkdir()
    cell = p.cell_text(src["cell"])
    to_run, frames_info, counts = [], [], {}
    for fr in sel["frames"]:
        rec = {k: v for k, v in fr.items() if k != "_pos"}
        key = fr["set"] + (" dropped" if fr["filter"] else "")
        counts[key] = counts.get(key, 0) + 1
        if not fr["filter"]:
            fdir = sdir / "s{:06d}".format(fr["step"])
            fdir.mkdir()
            (fdir / "label.inp").write_text(label_text)
            (fdir / "coords.inc").write_text(p.coords_text(sel["els"], fr["_pos"]))
            (fdir / "cell.inc").write_text(cell)
            rec["dir"] = str(fdir.relative_to(RUNS_DIR))
            to_run.append(rec["dir"])
        frames_info.append(rec)
    pieces = p.chunks(to_run, a.chunk)
    chunk_info = {}
    for k, piece in enumerate(pieces, 1):
        cname = "{}-{:02d}".format(src["name"], k)
        (RUNS_DIR / "chunks" / (cname + ".txt")).write_text("\n".join(piece) + "\n")
        chunk_info[cname] = len(piece)
    label_sha = hashlib.sha256(label_text.encode()).hexdigest()
    info = {"commit": commit, "source": src["name"], "composition": src["composition"],
            "file": src["shown"], "file_sha256": src["sha256"],
            "frames_in_file": len(src["offsets"]), "first_step": min(src["offsets"]),
            "last_step": max(src["offsets"]), "duplicate_steps": src["dups"],
            "cell_A": src["cell"], "seed_run": src["seed_run"],
            "acidic_H_1based": [h + 1 for h in src["acidic"]],
            "census_H_1based": sel["nh_1based"], "census_sites": sel["sites"],
            "label_input": "inputs/labels/" + LABEL, "label_input_sha256": label_sha,
            "topology_step": sel["topo_step"], "bonds": sel["bonds"],
            "transfer_candidates": sel["transfer_candidates"], "chunks": sorted(chunk_info),
            "frames": frames_info}
    (sdir / "RUN_INFO.json").write_text(json.dumps(info, indent=1) + "\n")
    template = p.TEMPLATE.read_text()
    jobs = {}
    for node, part, ntasks, cpt in layouts:
        path = RUNS_DIR / "job-{}.sh".format(node)
        path.write_text(fill(template, {"NODE": node, "PARTITION": part, "NTASKS": ntasks,
                                        "CPT": cpt, "MODULE": module}))
        jobs[path.name] = {"node": node, "partition": part,
                           "layout": "{} MPI x {} threads".format(ntasks, cpt),
                           "sha256": p.sha256(path)}
    top = {"commit": commit, "created": datetime.datetime.now().isoformat(timespec="seconds"),
           "machine": machine, "cp2k_module": module, "doc": "docs/phase1-dataset.md",
           "script": "src/prep_labels_im.py", "label_inputs_sha256": {LABEL: label_sha},
           "selection": {"stride_steps": p.STRIDE, "prod_pool": p.PROD_POOL,
                         "prod_test": p.PROD_TEST, "transfer_stride": p.TRANSFER_STRIDE,
                         "transfer_max": p.TRANSFER_MAX, "transfer_rnn_max_A": DELTA_RNN_MAX,
                         "transfer_abs_delta_lt_A": p.TRANSFER_DELTA, "h_on_n_A": H_ON_N},
           "filter": {"bond_max_A": p.fmt_bonds(p.BOND_MAX), "h_heavy_max_A": p.H_HEAVY_MAX,
                      "min_dist_A": p.MIN_DIST},
           "counts": counts, "reused": 0, "to_run": len(to_run), "chunk_size": a.chunk,
           "chunks": chunk_info, "jobs": jobs}
    (RUNS_DIR / "RUN_INFO.json").write_text(json.dumps(top, indent=1) + "\n")
    print("{}: {} frames to run in {} chunks; job scripts {}".format(
        RUNS_DIR, len(to_run), len(chunk_info), " ".join(sorted(jobs))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
