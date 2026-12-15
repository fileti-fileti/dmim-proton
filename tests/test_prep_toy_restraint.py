"""Tests for src/prep_toy_restraint.py, src/rnn_series.py and inputs/phase1-toy/."""
import math
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import prep_toy_restraint as p  # noqa: E402
import rnn_series  # noqa: E402

SEED = ROOT / "inputs" / "phase0b-seeds"
HOT = ROOT / "inputs" / "phase1-400k"
TOY = ROOT / "inputs" / "phase1-toy"
RING = 1.36 / (2 * math.sin(math.pi / 5))  # circumradius of a pentagon of side 1.36 A


def dmim(center, protonated=False, rot=0.0):
    """Planar DMIm (N1 C2 N3 C4 C5, methyls on N1 and C2) in the xy plane; H+ on N3."""
    cx, cy, cz = center
    v = [(math.cos(rot + math.pi / 2 + 2 * math.pi * k / 5),
          math.sin(rot + math.pi / 2 + 2 * math.pi * k / 5)) for k in range(5)]

    def out(k, d, dz=0.0, tang=0.0):
        u, w = v[k]
        return [cx + (RING + d) * u - tang * w, cy + (RING + d) * w + tang * u, cz + dz]

    atoms = [(el, out(k, 0.0)) for k, el in enumerate("NCNCC")]
    atoms += [("C", out(0, 1.47)), ("C", out(1, 1.47)), ("H", out(3, 1.08)), ("H", out(4, 1.08))]
    for k in (0, 1):
        for dz, tang in ((1.03, 0.0), (-0.52, 0.89), (-0.52, -0.89)):
            atoms.append(("H", out(k, 1.83, dz, tang)))
    if protonated:
        atoms.append(("H", out(2, 1.03)))
    return atoms


def fsi(center):
    cx, cy, cz = center
    atoms = [("N", [cx, cy, cz])]
    for sx in (-1, 1):
        s = [cx + sx * 1.40, cy + 0.73, cz]
        atoms += [("S", s), ("O", [s[0], s[1] + 0.40, s[2] + 1.39]),
                  ("O", [s[0], s[1] + 0.40, s[2] - 1.39]),
                  ("F", [s[0] + sx * 1.50, s[1] + 0.55, s[2]])]
    return atoms


CELL = 20.0
DONOR = (6.0, 6.0, 6.0)
H_DIR = (math.cos(math.radians(234)), math.sin(math.radians(234)))  # N3 direction, rot 0
H_POS = (DONOR[0] + (RING + 1.03) * H_DIR[0], DONOR[1] + (RING + 1.03) * H_DIR[1], 6.0)


def box():
    """Donor DMImH+ with an FSI above its N-H; acceptor stacked 5 A below (R_NN = 5);
    a farther DMIm (R_NN 8), a second DMImH+ and a second FSI far away. 80 atoms."""
    return (dmim(DONOR, protonated=True)
            + fsi((H_POS[0], H_POS[1], H_POS[2] + 3.8))
            + dmim((6.0, 6.0, 1.0))
            + dmim((14.0, 6.0, 6.0))
            + dmim((6.0, 14.0, 6.0), protonated=True, rot=math.pi)
            + fsi((14.0, 14.0, 14.0)))


def wrapped(atoms, shift):
    return [(el, [(x + shift) % CELL for x in r]) for el, r in atoms]


class SyntheticBoxTest(unittest.TestCase):
    def test_box_has_no_clash(self):
        atoms = box()
        mols, _ = p.molecules(atoms, CELL)
        self.assertEqual(sorted(p.formula(atoms, m) for m in mols),
                         sorted(["C5H9N2", "C5H9N2", "C5H8N2", "C5H8N2", "F2N1O4S2",
                                 "F2N1O4S2"]))

    def test_selection(self):
        atoms = box()
        sel = p.select(atoms, CELL)
        self.assertEqual(sel["donor"], list(range(0, 16)))
        self.assertEqual(sel["fsi"], list(range(16, 25)))
        self.assertEqual(sel["acceptor"], list(range(25, 40)))
        self.assertEqual((sel["n_donor"], sel["h"], sel["n_acceptor"]), (2, 15, 27))
        self.assertAlmostEqual(sel["r_nn"], 5.0, places=6)

    def test_cluster_is_whole_across_the_boundary(self):
        for atoms in (box(), wrapped(box(), 13.0)):
            sel = p.select(atoms, CELL)
            cluster, gap, index = p.cut_cluster(atoms, CELL, sel, 15.0)
            self.assertEqual(len(cluster), 40)
            self.assertEqual([el for el, _ in cluster], [el for el, _ in box()[:40]])
            i, j = index[sel["n_donor"]], index[sel["n_acceptor"]]
            self.assertEqual((i + 1, j + 1), (3, 28))
            r = [a - b for a, b in zip(cluster[i][1], cluster[j][1])]
            self.assertAlmostEqual(math.sqrt(sum(x * x for x in r)), 5.0, places=6)
            for el, r in cluster:
                self.assertTrue(all(0.0 < x < 15.0 for x in r), (el, r))
            self.assertGreater(gap, 3.0)

    def test_unknown_molecule_is_refused(self):
        atoms = box()
        del atoms[-1]  # an F of the second FSI
        with self.assertRaises(ValueError):
            p.select(atoms, CELL)


class TailFrameTest(unittest.TestCase):
    def write(self, text):
        f = tempfile.NamedTemporaryFile("w", suffix=".xyz", delete=False)
        f.write(text)
        f.close()
        self.addCleanup(Path(f.name).unlink)
        return f.name

    def test_last_frame(self):
        text = "".join("2\n i = {}, time = {}.0\nN {} 0 0\nH 0 0 0\n".format(k, k, k)
                       for k in range(3))
        comment, lines = p.tail_frame(self.write(text))
        self.assertEqual(comment, " i = 2, time = 2.0")
        self.assertEqual(lines, ["N 2 0 0", "H 0 0 0"])

    def test_truncated_file_is_refused(self):
        with self.assertRaises(ValueError):
            p.tail_frame(self.write("2\n i = 0\nN 0 0 0\nH 0 0 0\n2\n i = 1\nN 0 0 0\n"))


class InputsTest(unittest.TestCase):
    def test_force_eval_adds_one_line(self):
        seed = (SEED / "force_eval.inc").read_text()
        new = p.force_eval_with_colvar(seed).split("\n")
        old = seed.split("\n")
        k = new.index("    @INCLUDE colvar.inc")
        self.assertEqual(new[k + 1], "  &END SUBSYS")
        self.assertEqual(new[:k] + new[k + 1:], old)
        with self.assertRaises(ValueError):
            p.force_eval_with_colvar("&FORCE_EVAL\n&END FORCE_EVAL\n")

    def test_toy_input_values(self):
        t = p.toy_input((TOY / "TOY.inp").read_text(), "TOY-short", 4.9021, -1)
        self.assertIn("  PROJECT TOY-short\n", t)
        self.assertIn("TARGET [angstrom] 4.9021\n", t)
        self.assertIn("TARGET_GROWTH [angstrom*fs^-1] -0.0050\n", t)
        self.assertIn("TARGET_LIMIT [angstrom] 4.6021\n", t)
        t = p.toy_input((TOY / "TOY.inp").read_text(), "TOY-long", 4.9021, +1)
        self.assertIn("TARGET_GROWTH [angstrom*fs^-1] 0.0050\n", t)
        self.assertIn("TARGET_LIMIT [angstrom] 5.2021\n", t)

    def test_md_and_global_blocks_match_the_400k_prod(self):
        def block(text, start, end):
            return re.search(re.escape(start) + r".*?" + re.escape(end), text, re.S).group(0)
        toy = (TOY / "TOY.inp").read_text()
        prod = (HOT / "PROD.inp").read_text()
        self.assertEqual(block(toy, "  &MD\n", "  &END MD\n"),
                         block(prod, "  &MD\n", "  &END MD\n").replace("STEPS 10000",
                                                                       "STEPS 200"))
        self.assertEqual(block(toy, "&GLOBAL\n", "&END GLOBAL\n"),
                         block(prod, "&GLOBAL\n", "&END GLOBAL\n").replace("PROJECT PROD",
                                                                           "PROJECT @PROJECT@"))
        self.assertIn("@INCLUDE force_eval.inc\n", toy)
        self.assertNotIn("EXT_RESTART", toy)

    def test_limit_is_reached_at_step_120(self):
        self.assertEqual(round(p.SHIFT / p.RATE / p.TIMESTEP), 120)
        self.assertIn("    TIMESTEP {}\n".format(p.TIMESTEP), (TOY / "TOY.inp").read_text())

    def test_job_template_fills_completely(self):
        job = p.fill((TOY / "job.sh").read_text(),
                     {"JOBNAME": "toy-rnn", "PARTITION": "EPYC_9734", "NODE": "n12",
                      "NTASKS": 8, "CPT": 2, "MODULE": "m"})
        for project, _ in p.RUNS:
            self.assertIn(project, job)


class RnnSeriesTest(unittest.TestCase):
    def test_minimum_image(self):
        text = (" 2\n i =        0, time =        0.000, E = -1.0\nN 0.5 0 0\nN 9.5 0 0\n"
                " 2\n i =        1, time =        0.500, E = -1.0\nN 0 0 0\nN 0 0 3\n")
        rows = rnn_series.series(text.split("\n"), [(1, 2)], 10.0)
        self.assertEqual([(s, t) for s, t, _ in rows], [(0, 0.0), (1, 0.5)])
        self.assertAlmostEqual(rows[0][2][0], 1.0)
        self.assertAlmostEqual(rows[1][2][0], 3.0)


if __name__ == "__main__":
    unittest.main()
