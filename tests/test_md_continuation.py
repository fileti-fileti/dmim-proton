"""MD inputs that restart their counters stop at the stage total.

CP2K 2024.1: STEPS counts from the restarted STEP_START_VAL, and MAX_STEPS N stops at step
N - 1 (manual; toy check 2026-12-17, journal). Job 4661 ran 5,065 PROD steps past its
total for lack of MAX_STEPS. A continuation (EXT_RESTART with the counters restarted) must
carry MAX_STEPS = STEPS + 1, with STEPS equal to its stage's total.
"""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import prep_bias_runs as b  # noqa: E402

INPUTS = ROOT / "inputs"
STAGES = [("phase0b-seeds", "EQUIL"), ("phase0b-seeds", "PROD"),
          ("phase1-400k", "EQUIL"), ("phase1-400k", "PROD")]


def md_int(text, key):
    m = re.findall(r"^\s+{} (\d+)\s*$".format(key), text, re.M)
    return int(m[0]) if len(m) == 1 else None


class ContinuationTest(unittest.TestCase):
    def test_stage_continuations(self):
        for d, stage in STAGES:
            start = (INPUTS / d / "{}.inp".format(stage)).read_text()
            cont = (INPUTS / d / "{}-cont.inp".format(stage)).read_text()
            n = md_int(start, "STEPS")
            self.assertIsNotNone(n, (d, stage))
            self.assertEqual(md_int(cont, "STEPS"), n, (d, stage))
            self.assertEqual(md_int(cont, "MAX_STEPS"), n + 1, (d, stage))
            self.assertIn("EXTERNAL_FILE {}-1.restart".format(stage), cont)
            self.assertNotIn("RESTART_COUNTERS .FALSE.", cont)

    def test_bias_template(self):
        t = (INPUTS / "phase1-bias" / "BIAS.inp").read_text()
        self.assertEqual(md_int(t, "STEPS"), b.PULL_STEPS + 4000)
        self.assertEqual(md_int(t, "MAX_STEPS"), md_int(t, "STEPS") + 1)
        cont = b.bias_input(t, b.START_CONT)
        self.assertEqual(md_int(cont, "MAX_STEPS"), md_int(cont, "STEPS") + 1)
        self.assertNotIn("RESTART_COUNTERS .FALSE.", b.START_CONT)


if __name__ == "__main__":
    unittest.main()
