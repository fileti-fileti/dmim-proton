#!/usr/bin/env python3
"""Na -> H swap on a NaFSI:base box, base DMIm or Im (Phase 0b seeds, docs/phase0b-seeds.md).

Each Na is paired with a distinct base N3 (greedy, shortest Na-N3 distance first, minimum
image in a cubic cell). An H is put on that N3 along the external bisector of its two
C-N3 bonds, at --dnh from N3, and the Na is removed. The new H atoms are appended after
the other atoms, in Na order. GEO_OPT relaxes the geometry afterwards.

N3 is recognised by bonding, not by atom order: an N with exactly two C neighbours and no
other heavy neighbour within --bond (DMIm N1 has three C; FSI N has two S). For Im, whose
N1 has two C and an H, N atoms with an H within the base's N-H cutoff are excluded too, and
every Im must carry exactly one such N-H. Element symbols are read case-insensitively (the
legacy NaFSI:Im trajectory writes NA).

Writes <prefix>.inc (CP2K &COORD block, as the paper-1 confout files), <prefix>.xyz and
<prefix>.json (pairs, distances, checks). Standard library only; Python >= 3.6.
"""
import argparse
import hashlib
import json
import math
import sys

HEAVY = {"C", "N", "O", "S", "F"}
# base -> (C atoms per molecule, N-H cutoff in A that excludes N1-H nitrogens, or None)
BASES = {"DMIm": (5, None), "Im": (3, 1.3)}


def symbol(el):
    return el[:1].upper() + el[1:].lower()


def read_xyz(path):
    """One-frame xyz -> (comment, [(element, [x, y, z])])."""
    with open(path) as f:
        lines = f.read().splitlines()
    nat = int(lines[0].split()[0])
    atoms = []
    for line in lines[2:2 + nat]:
        p = line.split()
        atoms.append((symbol(p[0]), [float(p[1]), float(p[2]), float(p[3])]))
    if len(atoms) != nat:
        raise ValueError("{}: header says {} atoms, read {}".format(path, nat, len(atoms)))
    return lines[1].strip(), atoms


def mic(a, b, cell):
    """Minimum-image vector b - a in a cubic cell."""
    return [(bi - ai) - cell * round((bi - ai) / cell) for ai, bi in zip(a, b)]


def norm(v):
    return math.sqrt(sum(x * x for x in v))


def neighbours(atoms, i, cell, cutoff, kinds):
    out = []
    for j, (el, r) in enumerate(atoms):
        if j != i and el in kinds and norm(mic(atoms[i][1], r, cell)) < cutoff:
            out.append(j)
    return out


def nh_nitrogens(atoms, cell, nh):
    """Indices of N atoms with an H within nh."""
    return [i for i, (el, _) in enumerate(atoms)
            if el == "N" and neighbours(atoms, i, cell, nh, {"H"})]


def find_n3(atoms, cell, bond, nh=None):
    """Indices of N atoms with exactly two C and no other heavy neighbours; with nh, N atoms
    with an H within nh are excluded (Im N1). The default keeps protonated N3 (HFSI boxes)."""
    skip = set(nh_nitrogens(atoms, cell, nh)) if nh else set()
    n3 = []
    for i, (el, _) in enumerate(atoms):
        if el != "N" or i in skip:
            continue
        heavy = neighbours(atoms, i, cell, bond, HEAVY)
        carbons = [j for j in heavy if atoms[j][0] == "C"]
        if len(carbons) == 2 and len(heavy) == 2:
            n3.append(i)
    return n3


def pair_na_n3(atoms, na, n3, cell):
    """Greedy one-to-one pairing, shortest Na-N3 distance first."""
    dists = sorted((norm(mic(atoms[i][1], atoms[j][1], cell)), i, j) for i in na for j in n3)
    used_na, used_n, pairs = set(), set(), {}
    for d, i, j in dists:
        if i not in used_na and j not in used_n:
            pairs[i] = (j, d)
            used_na.add(i)
            used_n.add(j)
    return pairs


def place_h(atoms, n, cell, bond, dnh):
    """H position on N along the external bisector of its two C-N bonds."""
    rn = atoms[n][1]
    carbons = [j for j in neighbours(atoms, n, cell, bond, {"C"})]
    u = [0.0, 0.0, 0.0]
    for j in carbons:
        v = mic(atoms[j][1], rn, cell)  # C -> N
        lv = norm(v)
        u = [a + b / lv for a, b in zip(u, v)]
    lu = norm(u)
    return [a + dnh * b / lu for a, b in zip(rn, u)]


def swap(atoms, cell, bond=1.8, dnh=1.01, base="DMIm"):
    c_per, nh = BASES[base]
    na = [i for i, (el, _) in enumerate(atoms) if el == "Na"]
    n3 = find_n3(atoms, cell, bond, nh)
    n_c = sum(1 for el, _ in atoms if el == "C")
    if n_c % c_per or len(n3) != n_c // c_per:
        raise ValueError("found {} N3 for {} C (expected one N3 per {}, C{})".format(
            len(n3), n_c, base, c_per))
    if nh and len(nh_nitrogens(atoms, cell, nh)) != n_c // c_per:
        raise ValueError("found {} N-H nitrogens for {} {} (expected one each)".format(
            len(nh_nitrogens(atoms, cell, nh)), n_c // c_per, base))
    if len(na) > len(n3):
        raise ValueError("{} Na but only {} N3".format(len(na), len(n3)))
    pairs = pair_na_n3(atoms, na, n3, cell)
    kept = [(i, a) for i, a in enumerate(atoms) if a[0] != "Na"]
    new_index = {i: k for k, (i, _) in enumerate(kept)}
    out = [(el, list(r)) for _, (el, r) in kept]
    report = []
    for i in na:
        n, d_na_n = pairs[i]
        h = place_h(atoms, n, cell, bond, dnh)
        out.append(("H", h))
        report.append({"na_index": i, "n3_index_in": n, "n3_index_out": new_index[n],
                       "h_index_out": len(out) - 1, "d_na_n3": round(d_na_n, 3)})
    # nearest non-bonded contact of each new H in the output box (own N3 and its C excluded)
    for p in report:
        h = out[p["h_index_out"]][1]
        own = {p["n3_index_out"]} | set(neighbours(out, p["n3_index_out"], cell, bond, {"C"}))
        d = [(norm(mic(h, r, cell)), el) for j, (el, r) in enumerate(out)
             if j != p["h_index_out"] and j not in own]
        dmin, el = min(d)
        p["d_h_nonbonded_min"] = round(dmin, 3)
        p["nonbonded_min_element"] = el
    return out, report


def write_outputs(prefix, atoms, cell, comment, meta):
    with open(prefix + ".inc", "w") as f:
        for el, r in atoms:
            f.write("  {:<2s} {:16.6f} {:16.6f} {:16.6f}\n".format(el, *r))
    with open(prefix + ".xyz", "w") as f:
        f.write("{}\n{}\n".format(len(atoms), comment))
        for el, r in atoms:
            f.write("{:<2s} {:16.6f} {:16.6f} {:16.6f}\n".format(el, *r))
    with open(prefix + ".json", "w") as f:
        json.dump(meta, f, indent=1)
        f.write("\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("xyz", help="one-frame xyz of the NaFSI:base box")
    ap.add_argument("--cell", type=float, required=True, help="cubic cell edge (A)")
    ap.add_argument("--out", required=True, help="output prefix")
    ap.add_argument("--bond", type=float, default=1.8, help="heavy-atom bond cutoff (A)")
    ap.add_argument("--dnh", type=float, default=1.01, help="N3-H distance of the new H (A)")
    ap.add_argument("--base", choices=sorted(BASES), default="DMIm")
    a = ap.parse_args(argv)
    comment, atoms = read_xyz(a.xyz)
    out, report = swap(atoms, a.cell, a.bond, a.dnh, a.base)
    with open(a.xyz, "rb") as f:
        sha = hashlib.sha256(f.read()).hexdigest()
    meta = {"source": a.xyz, "source_sha256": sha, "source_comment": comment,
            "base": a.base, "nh_cutoff": BASES[a.base][1],
            "cell": a.cell, "bond_cutoff": a.bond, "dnh": a.dnh,
            "n_atoms_in": len(atoms), "n_atoms_out": len(out), "pairs": report}
    write_outputs(a.out, out, a.cell, "Na->H swap of {} | {}".format(a.xyz, comment), meta)
    d = [p["d_na_n3"] for p in report]
    h = min(report, key=lambda p: p["d_h_nonbonded_min"])
    print("{}: {} Na -> H; Na-N3 {:.2f}-{:.2f} A; closest non-bonded contact of a new H "
          "{:.2f} A ({})".format(a.out, len(report), min(d), max(d), h["d_h_nonbonded_min"],
                                 h["nonbonded_min_element"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
