"""Tests for src/swap_na_h.py on small synthetic boxes."""
import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import swap_na_h as s  # noqa: E402


def dist(a, b, cell):
    return s.norm(s.mic(a, b, cell))


def dmim_like(x0, y0, z0):
    """N3 with two ring C at 1.35 A (120 deg apart) in the xy plane, plus an N1 with 3 C."""
    c = math.cos(math.radians(60)) * 1.35
    w = math.sin(math.radians(60)) * 1.35
    return [
        ("N", [x0, y0, z0]),              # N3
        ("C", [x0 - c, y0 + w, z0]),      # C2
        ("C", [x0 - c, y0 - w, z0]),      # C4
        ("N", [x0 - 2.0, y0 + 2.0, z0]),  # N1 with three C
        ("C", [x0 - 2.0, y0 + 3.4, z0]),
        ("C", [x0 - 3.4, y0 + 2.0, z0]),
    ]


class SwapTest(unittest.TestCase):
    def test_h_on_bisector_and_na_removed(self):
        cell = 30.0
        atoms = dmim_like(10.0, 10.0, 10.0) + [("Na", [12.4, 10.0, 10.0])]
        # 5 C needed per N3 for the count check: pad with a far-away CH group
        atoms += [("C", [20.0, 20.0, 20.0])]
        out, rep = s.swap(atoms, cell)
        self.assertEqual(len(out), len(atoms))
        self.assertNotIn("Na", [el for el, _ in out])
        h = out[rep[0]["h_index_out"]][1]
        self.assertAlmostEqual(dist(h, [10.0, 10.0, 10.0], cell), 1.01, places=6)
        self.assertAlmostEqual(h[1], 10.0, places=6)   # on the bisector (y unchanged)
        self.assertGreater(h[0], 10.0)                 # pointing away from the ring C
        self.assertEqual(rep[0]["n3_index_in"], 0)

    def test_minimum_image_across_boundary(self):
        cell = 20.0
        atoms = dmim_like(0.5, 10.0, 10.0) + [("Na", [19.0, 10.0, 10.0])]
        atoms += [("C", [10.0, 3.0, 3.0])]
        out, rep = s.swap(atoms, cell)
        self.assertAlmostEqual(rep[0]["d_na_n3"], 1.5, places=6)

    def test_fsi_nitrogen_not_n3(self):
        cell = 30.0
        fsi = [("N", [5.0, 5.0, 5.0]), ("S", [6.6, 5.0, 5.0]), ("S", [3.4, 5.0, 5.0])]
        atoms = dmim_like(15.0, 15.0, 15.0) + fsi + [("C", [25.0, 25.0, 25.0])]
        self.assertEqual(s.find_n3(atoms, cell, 1.8), [0])

    def test_one_to_one_pairing(self):
        cell = 40.0
        atoms = dmim_like(10.0, 10.0, 10.0) + dmim_like(10.0, 25.0, 10.0)
        atoms += [("C", [30.0, 30.0, 30.0]), ("C", [30.0, 5.0, 30.0])]
        atoms += [("Na", [12.0, 10.0, 10.0]), ("Na", [12.5, 10.0, 10.0])]
        out, rep = s.swap(atoms, cell)
        self.assertEqual(sorted(p["n3_index_in"] for p in rep), [0, 6])


if __name__ == "__main__":
    unittest.main()
