"""Tests for src/prep_400k_runs.py and the inputs of inputs/phase1-400k/."""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import prep_400k_runs as p  # noqa: E402

SEED = ROOT / "inputs" / "phase0b-seeds"
HOT = ROOT / "inputs" / "phase1-400k"

FORCES = "    &FORCES\n      &EACH\n        MD 10\n      &END EACH\n    &END FORCES\n"


def body(text):
    """Input without comment lines, for comparing settings."""
    return "\n".join(l for l in text.split("\n") if not l.startswith("#"))


def frame(n, tag):
    return ["{} {:.3f} 0.0 0.0".format(el, tag + i) for i, el in enumerate(n)]


class LastFrameTest(unittest.TestCase):
    def test_takes_the_last_frame(self):
        els = ["N", "C", "H"]
        text = ""
        for k in range(3):
            text += "3\n i = {}\n".format(k) + "\n".join(frame(els, 10 * k)) + "\n"
        self.assertEqual(p.last_frame(text), frame(els, 20))

    def test_truncated_file_is_refused(self):
        text = "3\n i = 0\n" + "\n".join(frame(["N", "C", "H"], 0)) + "\n3\n i = 1\nN 0 0 0\n"
        with self.assertRaises(ValueError):
            p.last_frame(text)

    def test_elements(self):
        self.assertEqual(p.elements(["  N  1 2 3", "H 0 0 0", ""]), ["N", "H"])

    def test_geo_ended(self):
        self.assertTrue(p.geo_ended("...\n  **** **** ******  **  PROGRAM ENDED AT  2026\n"))
        self.assertFalse(p.geo_ended("... MAXIMUM NUMBER OF OPTIMIZATION STEPS REACHED\n"))


class FillTest(unittest.TestCase):
    def test_job_template_fills_completely(self):
        job = p.fill((HOT / "job.sh").read_text(),
                     {"JOBNAME": "x", "PARTITION": "batch", "NODE": "n10", "NTASKS": 64,
                      "CPT": 2, "MODULE": "m"})
        self.assertIn("#SBATCH -n 64", job)
        self.assertIn("#SBATCH -p batch", job)
        self.assertIn("cp start.inc coords.inc", job)
        self.assertNotIn("GEO.inp", job)

    def test_missing_value_is_refused(self):
        with self.assertRaises(ValueError):
            p.fill((HOT / "job.sh").read_text(), {"JOBNAME": "x"})


class InputsTest(unittest.TestCase):
    """The 400 K inputs differ from the seed inputs only in temperature and forces print."""

    def test_only_temperature_and_forces_change(self):
        for name in p.STAGE_INPUTS:
            seed = body((SEED / name).read_text())
            hot = body((HOT / name).read_text())
            self.assertEqual(len(re.findall(r"^    TEMPERATURE 400$", hot, re.M)), 1, name)
            hot = hot.replace("    TEMPERATURE 400", "    TEMPERATURE 300")
            if name.startswith("PROD"):
                self.assertEqual(hot.count(FORCES), 1, name)
                hot = hot.replace(FORCES, "")
            else:
                self.assertNotIn("&FORCES", hot, name)
            self.assertEqual(hot, seed, name)

    def test_force_eval_comes_from_the_seed_templates(self):
        self.assertFalse((HOT / "force_eval.inc").exists())


if __name__ == "__main__":
    unittest.main()
