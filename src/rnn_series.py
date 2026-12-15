#!/usr/bin/env python3
"""Atom-pair distances (e.g. R_NN) per frame of a CP2K xyz trajectory.

Minimum image in a cubic cell; atom indices 1-based, as in CP2K COLVAR ATOMS. Prints one
line per frame: step, time (fs) and one distance (A) per --pair. Standard library only;
Python >= 3.6.
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from swap_na_h import mic, norm  # noqa: E402

HEADER = re.compile(r"\s*i\s*=\s*(\d+),\s*time\s*=\s*([-\d.]+)")


def frames(lines):
    """Yield (step, time_fs, [[x, y, z], ...]) from the lines of a multi-frame xyz."""
    it = iter(lines)
    for first in it:
        if not first.strip():
            continue
        nat = int(first.split()[0])
        m = HEADER.match(next(it))
        if not m:
            raise ValueError("frame header without 'i = ..., time = ...'")
        pos = []
        for _ in range(nat):
            p = next(it).split()
            pos.append([float(p[1]), float(p[2]), float(p[3])])
        yield int(m.group(1)), float(m.group(2)), pos


def series(lines, pairs, cell):
    return [(step, t, [norm(mic(pos[i - 1], pos[j - 1], cell)) for i, j in pairs])
            for step, t, pos in frames(lines)]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("xyz")
    ap.add_argument("--cell", type=float, required=True, help="cubic cell edge (A)")
    ap.add_argument("--pair", type=int, nargs=2, action="append", required=True,
                    metavar=("I", "J"), help="1-based atom indices; repeat for more pairs")
    a = ap.parse_args(argv)
    with open(a.xyz) as f:
        rows = series(f, a.pair, a.cell)
    print("# step time_fs " + " ".join("d_{}_{}".format(i, j) for i, j in a.pair))
    for step, t, d in rows:
        print("{:6d} {:9.2f} ".format(step, t) + " ".join("{:.4f}".format(x) for x in d))
    return 0


if __name__ == "__main__":
    sys.exit(main())
