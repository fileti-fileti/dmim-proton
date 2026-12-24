"""Tests for src/prep_labels_im.py (a synthetic HFSI:Im box: 1 FSI, 2 Im, 1 excess H)."""
import contextlib
import io
import math
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import prep_labels_im as x  # noqa: E402

CELL = 20.0
SIDE = 1.37                                   # A, ring bond
RING = SIDE / (2.0 * math.sin(math.radians(36.0)))
R_NN = 2.6
EXCESS = 27                                   # 0-based index of the excess H


def im(center, n3_angle):
    """One Im ring (N3, C4, C5, N1, C2 around the ring) with H on N1, C2, C4, C5."""
    names = ["N", "C", "C", "N", "C"]         # N3, C4, C5, N1, C2
    ring, out = [], []
    for k, el in enumerate(names):
        a = math.radians(n3_angle + 72.0 * k)
        ring.append((el, (center[0] + RING * math.cos(a), center[1] + RING * math.sin(a),
                          center[2]), a))
    out += [(el, r) for el, r, _ in ring]
    for (el, r, a), dh in zip(ring[1:], (1.08, 1.08, 1.01, 1.08)):   # C4, C5, N1, C2
        out.append(("H", (r[0] + dh * math.cos(a), r[1] + dh * math.sin(a), r[2])))
    return out


def fsi(c):
    s1, s2 = (c[0] - 1.58, c[1], c[2]), (c[0] + 1.58, c[1], c[2])
    out = [("N", c), ("S", s1), ("S", s2)]
    for s in (s1, s2):
        out += [("O", (s[0], s[1] + 1.43, s[2])), ("O", (s[0], s[1] - 1.43, s[2])),
                ("F", (s[0], s[1], s[2] + 1.58))]
    return out


def box(d_excess):
    """28 atoms: FSI, Im a (N3 to +x), Im b (N3 to -x, R_NN from N3 a), excess H on the
    N3 a - N3 b line at d_excess from N3 a."""
    ca = (4.0, 6.0, 10.0)
    cb = (ca[0] + 2 * RING + R_NN, ca[1], ca[2])
    atoms = fsi((10.0, 14.0, 10.0)) + im(ca, 0.0) + im(cb, 180.0)
    n3a = atoms[9][1]
    atoms.append(("H", (n3a[0] + d_excess, n3a[1], n3a[2])))
    return atoms


def write_xyz(path, mid_steps):
    """Steps 0, 20, ..., 10,000; the excess H at the midpoint on mid_steps, else at 1.02 A."""
    lines = []
    for s in range(0, 10001, 20):
        atoms = box(R_NN / 2 if s in mid_steps else 1.02)
        lines += [str(len(atoms)), " i = {:8d}, time = {:10.3f}, E = -1.0".format(s, s * 0.5)]
        lines += ["{} {:.6f} {:.6f} {:.6f}".format(e, *r) for e, r in atoms]
    path.write_text("\n".join(lines) + "\n")


def source(xyz):
    nat, offsets, dups = x.p.index_xyz(xyz)
    return {"name": "im-test", "xyz": xyz, "cell": CELL, "offsets": offsets,
            "acidic": [EXCESS], "plan": "prod"}


MID = {s for s in range(60, 7001, 60) if s % 100}     # 93 transfer-grid steps


class TestPieces(unittest.TestCase):
    def test_expected_bonds(self):
        els = [e for e, _ in box(1.02)]
        want, n_im = x.expected_bonds_im(els)
        self.assertEqual(n_im, 2)
        self.assertEqual(want, {("F", "S"): 2, ("O", "S"): 4, ("N", "S"): 2,
                                ("C", "N"): 8, ("C", "C"): 2, ("C", "H"): 6})
        with self.assertRaises(ValueError):
            x.expected_bonds_im(els + ["N"])

    def test_sites_and_nh(self):
        atoms = box(1.02)
        els, pos = [e for e, _ in atoms], [r for _, r in atoms]
        sites, nh = x.sites_and_nh(els, pos, CELL, [EXCESS])
        self.assertEqual(sorted(els[i] for i in sites), ["N"] * 4)
        self.assertNotIn(0, sites)                       # the FSI N has two S
        self.assertEqual(len(nh), 3)
        self.assertIn(EXCESS, nh)
        with self.assertRaises(ValueError):
            x.sites_and_nh(els, pos, CELL, [17])             # an H on C

    def test_census_rule(self):
        for d, want in ((1.02, None), (R_NN / 2, (EXCESS, R_NN, 0.0))):
            atoms = box(d)
            els, pos = [e for e, _ in atoms], [r for _, r in atoms]
            sites, nh = x.sites_and_nh(els, [r for _, r in box(1.02)], CELL, [EXCESS])
            heavy = [i for i, e in enumerate(els) if e in x.HEAVY]
            rec = x.p.transfer_record(x.census_frame(pos, nh, sites, heavy, CELL))
            if want is None:
                self.assertIsNone(rec)
            else:
                self.assertEqual(rec[0], want[0])
                self.assertAlmostEqual(rec[1], want[1], places=5)
                self.assertAlmostEqual(rec[2], want[2], places=5)


class TestSelect(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.xyz = Path(self.tmp.name) / "PROD-pos-1.xyz"

    def test_counts(self):
        write_xyz(self.xyz, MID)
        sel = x.select_im(source(self.xyz))
        sets = {}
        for fr in sel["frames"]:
            sets[fr["set"]] = sets.get(fr["set"], 0) + 1
            self.assertEqual(fr["filter"], [])
        self.assertEqual(sets, {"pool": 70, "test": 20, "transfer": 50})
        self.assertEqual(sel["transfer_candidates"], 93)
        self.assertEqual((sel["n_im"], sel["sites"], len(sel["nh_1based"])), (2, 4, 3))
        t = [fr for fr in sel["frames"] if fr["set"] == "transfer"]
        self.assertTrue(all(fr["step"] in MID and fr["transfer"]["H"] == EXCESS + 1
                            and fr["transfer"]["R_NN_A"] == R_NN for fr in t))
        self.assertEqual([fr["step"] for fr in t][0], min(MID))
        self.assertEqual([fr["step"] for fr in t][-1], max(MID))

    def test_no_candidate(self):
        write_xyz(self.xyz, set())
        sel = x.select_im(source(self.xyz))
        self.assertEqual(sel["transfer_candidates"], 0)
        self.assertFalse(any(fr["set"] == "transfer" for fr in sel["frames"]))

    def test_refuses_a_broken_topology(self):
        write_xyz(self.xyz, set())
        text = self.xyz.read_text().split("\n")
        text[2 + 4] = "O 99.000000 99.000000 99.000000"   # an O of the first frame far away
        self.xyz.write_text("\n".join(text))
        with self.assertRaises(SystemExit):
            x.select_im(source(self.xyz))


class TestMain(unittest.TestCase):
    def setUp(self):
        saved = (x.git, x.RUNS_DIR)
        self.addCleanup(lambda: setattr(x, "git", saved[0]) or setattr(x, "RUNS_DIR",
                                                                       saved[1]))
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)

    def test_refusals(self):
        with self.assertRaises(SystemExit):
            x.main([])                                               # no --layout
        x.git = lambda *a: "M src/x.py" if a[0] == "status" else "abc"
        with self.assertRaises(SystemExit) as cm:
            x.main(["--layout", "n10:batch:64:2"])
        self.assertIn("uncommitted", str(cm.exception))
        x.git = lambda *a: "" if a[0] == "status" else "abc"
        x.RUNS_DIR = self.tmp
        with self.assertRaises(SystemExit) as cm:
            x.main(["--layout", "n10:batch:64:2"])
        self.assertIn("exists", str(cm.exception))


if __name__ == "__main__":
    unittest.main()
