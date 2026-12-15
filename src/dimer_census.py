#!/usr/bin/env python3
"""Dimer census of a 400 K PROD before the biased runs (docs/phase1-dataset.md).

For each acidic H (h_index_out of the seed run's seed.json) and each frame of the
training pool (PROD steps 10, 20, ..., 7,000; reading stops there, so the test block is
never read): host = nearest N3; partner = the N3 nearest to the H among the N3 that host
no acidic H; R_NN = d(host, partner); |delta| = d(H, partner) - d(H, host). An H whose
nearest heavy atom is not an N3 is counted apart and left out. Applies the window and
delta rules fixed in docs/phase1-dataset.md and prints the decision; --json writes the
counts. Standard library only; Python >= 3.6.
"""
import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from rnn_series import frames  # noqa: E402
from swap_na_h import find_n3, mic, norm  # noqa: E402

RUNS = ROOT / "runs"
STRIDE = 10          # steps (5 fs), as the frames of the biased runs
LAST_STEP = 7000     # end of the training pool of the 400 K split
# Windows of the design the census tested (2026-12-11); the windows chosen after it
# (2026-12-15) live in src/prep_bias_runs.py.
WINDOWS = {"1-4": {"1-4-A": (2.6, 2.8, 3.1, 3.8), "1-4-B": (2.7, 2.9, 3.4, 4.4)},
           "1-8": {"1-8-A": (2.6, 2.8, 3.1, 3.8)}}
HALF_WIDTH = 0.2     # A, window bin = target +- HALF_WIDTH
WINDOW_FRAMES = 400  # frames one window gives (4,000 hold steps at 5 fs)
MIN_H = 2            # H+ needed in a covered window ...
MIN_H_FRAMES = 100   # ... each with at least this many frames
DELTA_RNN_MAX = 2.8  # A, frames used for the delta rule
DELTA_BIN = 0.1      # A
DELTA_NBINS = 5      # |delta| bins over [0, 0.5)
DELTA_MIN = 20       # frames per |delta| bin (10 per signed bin of the delta test, folded)
SCAN = [round(2.9 + 0.1 * k, 1) for k in range(18)]  # A, --scan grid 2.9-4.6
HEAVY = {"C", "N", "O", "S", "F"}
N3_BOND = 1.9        # A, bond cutoff for recognising N3 (as src/prep_toy_restraint.py)


def pool(lines, stride=STRIDE, last_step=LAST_STEP):
    """(step, positions) of the training-pool frames; stops after last_step."""
    for step, _, pos in frames(lines):
        if step > last_step:
            return
        if step >= 1 and step % stride == 0:
            yield step, pos


def census_frame(pos, acidic, n3, heavy, cell):
    """[(h, R_NN, |delta|) or (h, None, None) for an H off N3] for one frame."""
    def d(i, j):
        return norm(mic(pos[i], pos[j], cell))
    n3set = set(n3)
    host = {}
    for h in acidic:
        near = min(heavy, key=lambda k: d(h, k))
        host[h] = near if near in n3set else None
    hosted = {n for n in host.values() if n is not None}
    free = [n for n in n3 if n not in hosted]
    out = []
    for h in acidic:
        if host[h] is None:
            out.append((h, None, None))
            continue
        partner = min(free, key=lambda k: d(h, k))
        out.append((h, d(host[h], partner), d(h, partner) - d(h, host[h])))
    return out


def window_rule(records, targets):
    """{target: (frames in bin, {h: frames}, covered)} and whether every target is covered."""
    res = {}
    for t in targets:
        per_h = Counter(h for h, r, _ in records
                        if r is not None and -HALF_WIDTH <= round(r - t, 9) < HALF_WIDTH)
        total = sum(per_h.values())
        enough_h = sum(1 for c in per_h.values() if c >= MIN_H_FRAMES)
        res[t] = (total, dict(per_h), total >= WINDOW_FRAMES and enough_h >= MIN_H)
    return res, all(c for _, _, c in res.values())


def delta_rule(records):
    """Frames per |delta| bin (R_NN <= DELTA_RNN_MAX) and whether every bin is filled."""
    bins = [0] * DELTA_NBINS
    for _, r, dl in records:
        if r is not None and r <= DELTA_RNN_MAX:
            k = int(round(dl / DELTA_BIN, 9))
            if k < DELTA_NBINS:
                bins[k] += 1
    return bins, all(b >= DELTA_MIN for b in bins)


def first_elements(path):
    with open(str(path)) as f:
        nat = int(f.readline().split()[0])
        f.readline()
        return [f.readline().split()[0] for _ in range(nat)]


def run_census(comp):
    run = RUNS / "phase1-400k" / "hfsi-dmim-{}".format(comp)
    info = json.loads((run / "RUN_INFO.json").read_text())
    seed = ROOT / info["source"]["seed_run"]
    acidic = [p["h_index_out"] for p in json.loads((seed / "seed.json").read_text())["pairs"]]
    cell = info["cell_A"]
    xyz = run / "PROD-pos-1.xyz"
    elems = first_elements(xyz)
    if any(elems[h] != "H" for h in acidic):
        raise SystemExit("an acidic index of seed.json is not an H")
    heavy = [i for i, e in enumerate(elems) if e in HEAVY]
    n_c = sum(1 for e in elems if e == "C")
    records, steps, n3 = [], [], None
    with open(str(xyz)) as f:
        for step, pos in pool(f):
            if n3 is None:
                n3 = find_n3(list(zip(elems, pos)), cell, N3_BOND)
                if len(n3) * 5 != n_c:
                    raise SystemExit("found {} N3 for {} C".format(len(n3), n_c))
            steps.append(step)
            records.extend(census_frame(pos, acidic, n3, heavy, cell))
    return {"run": str(run.relative_to(ROOT)), "acidic_H_1based": [h + 1 for h in acidic],
            "n_frames": len(steps), "first_step": steps[0] if steps else None,
            "last_step": steps[-1] if steps else None, "records": records}


def scan(records, targets=SCAN):
    """Window rule on a grid of targets; first uncovered target (None if all covered)."""
    res, _ = window_rule(records, targets)
    return res, next((t for t in targets if not res[t][2]), None)


def report(comp, c, with_scan=False):
    recs = c["records"]
    off = sum(1 for _, r, _ in recs if r is None)
    out = {"composition": comp, "run": c["run"], "acidic_H_1based": c["acidic_H_1based"],
           "frames": c["n_frames"], "steps": [c["first_step"], c["last_step"]],
           "stride": STRIDE, "h_frames": len(recs), "h_frames_off_n3": off, "runs": {}}
    lines = ["{}: {} frames (steps {}-{}, every {}), {} H+-frames, {} off N3".format(
        c["run"], c["n_frames"], c["first_step"], c["last_step"], STRIDE, len(recs), off)]
    for name, targets in WINDOWS[comp].items():
        res, all_cov = window_rule(recs, targets)
        out["runs"][name] = {"windows": {str(t): {"frames": n, "per_H_1based":
                                                  {str(h + 1): v for h, v in sorted(ph.items())},
                                                  "covered": cov}
                                         for t, (n, ph, cov) in res.items()},
                             "dropped": all_cov}
        for t, (n, ph, cov) in res.items():
            lines.append("  {} window {:.2f} +- {}: {} frames, {} H+ with >= {} -> {}".format(
                name, t, HALF_WIDTH, n, sum(1 for v in ph.values() if v >= MIN_H_FRAMES),
                MIN_H_FRAMES, "covered" if cov else "not covered"))
        lines.append("  {}: {}".format(name, "DROPPED (all windows covered)" if all_cov
                                       else "runs as designed"))
    if with_scan:
        res, first = scan(recs)
        out["scan"] = {"targets": {"{:.1f}".format(t): {"frames": n, "n_H": len(ph),
                                                        "top_H_frames": max(ph.values()) if ph else 0,
                                                        "covered": cov}
                                 for t, (n, ph, cov) in res.items()},
                     "first_uncovered": first}
        for t, (n, ph, cov) in res.items():
            lines.append("  scan {:.1f} +- {}: {} frames, {} H+, top H+ {} -> {}".format(
                t, HALF_WIDTH, n, len(ph), max(ph.values()) if ph else 0,
                "covered" if cov else "not covered"))
        lines.append("  scan: first uncovered target {}".format(first))
    bins, dcov = delta_rule(recs)
    out["delta"] = {"rnn_max": DELTA_RNN_MAX, "bins_frames": bins, "covered": dcov}
    lines.append("  |delta| bins (R_NN <= {}): {} (need >= {} each) -> {}".format(
        DELTA_RNN_MAX, bins, DELTA_MIN, "covered" if dcov else "not covered"))
    hist = defaultdict(int)
    for _, r, _ in recs:
        if r is not None:
            hist[round(int(r / 0.1) * 0.1, 1)] += 1
    out["rnn_hist_0.1A"] = {"{:.1f}".format(k): v for k, v in sorted(hist.items())}
    return out, "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("comp", choices=sorted(WINDOWS))
    ap.add_argument("--json", help="write the counts here")
    ap.add_argument("--scan", action="store_true",
                    help="also apply the window rule on a 0.1 A grid (2.9-4.6 A)")
    a = ap.parse_args(argv)
    out, text = report(a.comp, run_census(a.comp), a.scan)
    print(text)
    if a.json:
        with open(a.json, "w") as f:
            json.dump(out, f, indent=1)
            f.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
