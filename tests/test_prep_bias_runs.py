"""Tests for src/prep_bias_runs.py and inputs/phase1-bias/."""
import math
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import prep_bias_runs as b  # noqa: E402

HOT = ROOT / "inputs" / "phase1-400k"
BIAS = ROOT / "inputs" / "phase1-bias"
DOC = ROOT / "docs" / "phase1-dataset.md"
CELL = 30.0

RESTART = """ &MOTION
   &MD
     STEP_START_VAL 5000
     &THERMOSTAT
       &NOSE
         &COORD
             1.0E+000  2.0E+000 \\
         &END COORD
       &END NOSE
     &END THERMOSTAT
   &END MD
 &END MOTION
 &FORCE_EVAL
   &SUBSYS
     &CELL
       A  1.0E+001 0.0 0.0
     &END CELL
     &COORD
       N  1.0E+000  2.0E+000  3.0E+000
       H  1.5E+000  2.0E+000  3.0E+000
     &END COORD
     &VELOCITY
       1.0E-004 0.0 0.0
     &END VELOCITY
   &END SUBSYS
 &END FORCE_EVAL
"""


def block(text, start, end):
    return re.search(re.escape(start) + r".*?" + re.escape(end), text, re.S).group(0)


class ReadTest(unittest.TestCase):
    def test_restart_coords_come_from_subsys(self):
        step, atoms = b.read_restart(RESTART)
        self.assertEqual(step, 5000)
        self.assertEqual(atoms, [("N", [1.0, 2.0, 3.0]), ("H", [1.5, 2.0, 3.0])])

    def test_frame_at(self):
        text = "".join(" 1\n i = {:8d}, time = {:.3f}, E = -1.0\nH {} 0 0\n".format(s, s / 2, s)
                       for s in (0, 10, 20))
        self.assertEqual(b.frame_at(text.split("\n"), 10), [[10.0, 0.0, 0.0]])
        with self.assertRaises(ValueError):
            b.frame_at(text.split("\n"), 15)


def box():
    """Points only: four donor N3 (0, 3, 6, 9) with H+ (1, 4, 7, 10) and neutral N3."""
    pos = [[5.0, 5.0, 5.0], [6.0, 5.0, 5.0], [7.7, 5.0, 5.0],      # pair 0-2 aligned, 2.7
           [5.0, 15.0, 5.0], [5.0, 16.0, 5.0], [8.4, 15.0, 5.0],   # 3-5: 3.4, H at 90 deg
           [5.0, 5.0, 15.0], [6.0, 5.0, 15.0], [9.0, 5.0, 15.0],   # 6-8: 4.0 aligned
           [20.0, 20.0, 20.0], [21.0, 20.0, 20.0], [23.6, 20.0, 20.0]]  # 9-11: 3.6 aligned
    return pos, [1, 4, 7, 10], [0, 2, 3, 5, 6, 8, 9, 11]


class PairsTest(unittest.TestCase):
    def test_donors_acceptors_and_angles(self):
        pos, acidic, n3 = box()
        pairs = b.candidate_pairs(pos, acidic, n3, CELL)
        self.assertEqual(sorted({p["d"] for p in pairs}), [0, 3, 6, 9])
        self.assertEqual(sorted({p["a"] for p in pairs}), [2, 5, 8, 11])
        p = [q for q in pairs if (q["d"], q["a"]) == (3, 5)][0]
        self.assertAlmostEqual(p["r"], 3.4)
        self.assertAlmostEqual(p["angle"], 90.0)
        self.assertFalse(p["aligned"])

    def test_h_beyond_1_2_A_makes_no_donor(self):
        pos, acidic, n3 = box()
        pos[1] = [6.3, 5.0, 5.0]  # 1.3 A from N 0: no donor, and N 0 is still not neutral
        pairs = b.candidate_pairs(pos, acidic, n3, CELL)
        self.assertNotIn(0, {p["d"] for p in pairs})
        self.assertNotIn(0, {p["a"] for p in pairs})

    def test_choose_shortest_first_aligned_first_and_separated(self):
        pos, acidic, n3 = box()
        pairs = b.candidate_pairs(pos, acidic, n3, CELL)
        chosen, left = b.choose(pairs, (4.0, 3.4, 2.7, 3.6), pos, CELL)
        got = [(w, p["d"], p["a"]) for w, p in chosen]
        # 3.4: the 3-5 pair is at 3.4 but not aligned; aligned 9-11 (3.6) wins
        self.assertEqual(got, [(2.7, 0, 2), (3.4, 9, 11), (3.6, 6, 8), (4.0, 3, 5)])
        self.assertEqual(left, [])
        atoms = [x for _, p in chosen for x in (p["d"], p["h"], p["a"])]
        self.assertEqual(len(atoms), len(set(atoms)))

    def test_separation_leaves_windows_over(self):
        pos, acidic, n3 = box()
        pos[9:12] = [[5.0, 9.0, 5.0], [6.0, 9.0, 5.0], [8.6, 9.0, 5.0]]  # 4 A from pair 0-2
        pairs = b.candidate_pairs(pos, [1, 10], [0, 2, 9, 11], CELL)
        chosen, left = b.choose(pairs, (2.7, 3.6), pos, CELL)
        self.assertEqual([(w, p["d"]) for w, p in chosen], [(2.7, 0)])
        self.assertEqual(left, [3.6])


    def test_exclude_atoms(self):
        pos, acidic, n3 = box()
        pairs = b.candidate_pairs(pos, acidic, n3, CELL)
        kept = b.exclude_atoms(pairs, {0, 11})
        self.assertTrue(kept)
        self.assertFalse(any({p["d"], p["a"]} & {0, 11} for p in kept))
        self.assertEqual(b.RUNS["1-4-B"]["exclude"], "1-4-A")


class PullTest(unittest.TestCase):
    def test_growth_reaches_the_window_at_step_1000(self):
        t0, g, lim = b.pull(2.70321, 4.4)
        self.assertEqual((t0, lim), (2.7032, 4.4))
        self.assertAlmostEqual(t0 + g * b.PULL_STEPS * b.TIMESTEP, 4.4, places=6)
        t0, g, _ = b.pull(5.1167, 4.0)
        self.assertLess(g, 0)

    def test_rate_above_the_toy_check_is_refused(self):
        with self.assertRaises(ValueError):
            b.pull(2.0, 4.6)  # 0.0052 A/fs

    def test_texts(self):
        pos, acidic, n3 = box()
        chosen, _ = b.choose(b.candidate_pairs(pos, acidic, n3, CELL), (2.7, 4.0), pos, CELL)
        self.assertEqual(b.colvar_text(chosen).count("ATOMS"), 2)
        self.assertIn("ATOMS 1 3\n", b.colvar_text(chosen))
        c = b.collective_text(chosen)
        self.assertIn("      COLVAR 2\n", c)
        self.assertIn("TARGET [angstrom] 2.7000\n", c)
        self.assertIn("TARGET_LIMIT [angstrom] 4.0000\n", c)
        self.assertIn("K [kcalmol*angstrom^-2] 40.0\n", c)


class InputsTest(unittest.TestCase):
    def test_blocks_match_the_400k_prod(self):
        t = (BIAS / "BIAS.inp").read_text()
        prod = (HOT / "PROD.inp").read_text()
        self.assertEqual(block(t, "  &MD\n", "  &END MD\n"),
                         block(prod, "  &MD\n", "  &END MD\n").replace("STEPS 10000",
                                                                       "STEPS 5000"))
        self.assertEqual(block(t, "&GLOBAL\n", "&END GLOBAL\n"),
                         block(prod, "&GLOBAL\n", "&END GLOBAL\n").replace("PROJECT PROD",
                                                                           "PROJECT BIAS"))
        self.assertEqual(block(t, "  &PRINT\n", "  &END PRINT\n"),
                         block(prod, "  &PRINT\n", "  &END PRINT\n"))
        self.assertIn("    @INCLUDE collective.inc\n", t)
        self.assertEqual(b.PULL_STEPS + 4000, 5000)

    def test_start_and_continuation(self):
        t = (BIAS / "BIAS.inp").read_text()
        start = b.bias_input(t, b.START_RESTART)
        cont = b.bias_input(t, b.START_CONT)
        self.assertIn("EXTERNAL_FILE start.restart", start)
        self.assertIn("RESTART_CONSTRAINT .FALSE.", start)
        self.assertIn("EXTERNAL_FILE BIAS-1.restart", cont)
        self.assertNotIn("RESTART_", b.START_CONT)  # every restartable section restarts
        self.assertNotIn("EXT_RESTART", b.bias_input(t, b.START_FRAME))
        self.assertEqual(start.split(b.START_RESTART)[0], cont.split(b.START_CONT)[0])

    def test_job_template_fills_completely(self):
        job = b.fill((BIAS / "job.sh").read_text(),
                     {"JOBNAME": "bias-1-4-A", "PARTITION": "EPYC_9734", "NODE": "n12",
                      "NTASKS": 224, "CPT": 2, "MODULE": "m"})
        self.assertIn("run BIAS-cont.inp", job)

    def test_windows_match_the_doc_table(self):
        rows = re.findall(r"^\s*\| (1-[48]-[ABT]) \| 1:[48] \| [^|]+\| ([0-9., ]+) \|",
                          DOC.read_text(), re.M)
        self.assertEqual({r: tuple(float(x) for x in w.split(",")) for r, w in rows},
                         {r: spec["windows"] for r, spec in b.RUNS.items()})


if __name__ == "__main__":
    unittest.main()
