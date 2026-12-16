"""Tests for src/prep_label_test.py and inputs/phase0a-labels/."""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import prep_label_test as p  # noqa: E402
from prep_400k_runs import fill  # noqa: E402

DOC = ROOT / "docs" / "phase0a-label-settings.md"
FE = (ROOT / "inputs" / "phase0b-seeds" / "force_eval.inc").read_text()
JOB = (ROOT / "inputs" / "phase0a-labels" / "job.sh").read_text()
SP = (ROOT / "inputs" / "phase0a-labels" / "SP.inp").read_text()


class DocTest(unittest.TestCase):
    def test_settings_match_doc(self):
        rows = re.findall(r"^\| (S\d|R) \| (\S+) \| (\d+) / (\d+) \|", DOC.read_text(), re.M)
        self.assertEqual({r[0]: (r[1], int(r[2]), int(r[3])) for r in rows}, p.SETTINGS)

    def test_seed_frames_match_doc(self):
        text = DOC.read_text()
        for pair, box in (("F1, F2", "1:1"), ("F3, F4", "1:4"), ("F5, F6", "1:8")):
            self.assertRegex(text, r"\| {} \| HFSI:DMIm {}, 300 K \| .*steps 3,500 and 7,000"
                             .format(pair, box))
        seeds = {n: v for n, v in p.FRAMES.items() if v[0] == "seed"}
        self.assertEqual(sorted((v[1], v[2]) for v in seeds.values()),
                         [(b, s) for b in ("1-1", "1-4", "1-8") for s in (3500, 7000)])
        self.assertEqual(p.FRAMES["F7"][:2], ("shared", "1-4"))
        self.assertEqual(p.FRAMES["F8"][:2], ("legacy", "1-4"))


def kinds_basis(text):
    return dict(re.findall(r"&KIND (\w+)\s+BASIS_SET (\S+)", text))


class ForceEvalTest(unittest.TestCase):
    def test_reference_setting(self):
        t = p.force_eval_text(FE, "TZV2P-MOLOPT-GTH", 600, 60)
        self.assertIn("      CUTOFF 600\n", t)
        self.assertIn("      REL_CUTOFF 60\n", t)
        self.assertEqual(set(kinds_basis(t).values()), {"TZV2P-MOLOPT-GTH"})
        self.assertEqual(set(kinds_basis(t)), p.KINDS)
        self.assertIn("SCF_GUESS ATOMIC", t)
        self.assertEqual(t.count("EPS_SCF 1.0E-7"), 2)
        self.assertNotIn("1.0E-6", t)
        self.assertIn("  STRESS_TENSOR ANALYTICAL\n", t)
        self.assertIn("&RESTART OFF", t)
        for key in ("&MOMENTS ON", "PERIODIC .TRUE.", "&HIRSHFELD ON", "&MULLIKEN ON",
                    "&FORCES ON", "&STRESS_TENSOR ON"):
            self.assertIn(key, t)
        self.assertNotIn("D3_EXCLUDE_KIND", t)
        self.assertNotIn("&KIND Na", t)
        self.assertFalse(any(l.startswith("#") for l in t.split("\n")))

    def test_print_sections_in_place(self):
        t = p.force_eval_text(FE, "DZVP-MOLOPT-SR-GTH", 350, 40)
        dft = t[t.index("&DFT"):t.index("&END DFT")]
        self.assertIn("&MOMENTS ON", dft)
        tail = t[t.index("&END SUBSYS"):]
        self.assertIn("&FORCES ON", tail)
        self.assertTrue(t.rstrip().endswith("&END FORCE_EVAL"))

    def test_na_excluded_from_d3(self):
        t = p.force_eval_text(FE, "TZVP-MOLOPT-GTH", 450, 60, with_na=True)
        kinds = p.kind_order(t)
        k = int(re.search(r"D3_EXCLUDE_KIND (\d+)", t).group(1))
        self.assertEqual(kinds[k - 1], "Na")
        self.assertEqual(kinds_basis(t)["Na"], "DZVP-MOLOPT-SR-GTH")
        self.assertIn("POTENTIAL GTH-BLYP-q9", t)
        self.assertEqual(kinds_basis(t)["C"], "TZVP-MOLOPT-GTH")
        vdw = t[t.index("&PAIR_POTENTIAL"):t.index("&END PAIR_POTENTIAL")]
        self.assertIn("D3_EXCLUDE_KIND", vdw)

    def test_d3_on_na_run(self):
        t = p.force_eval_text(FE, "DZVP-MOLOPT-SR-GTH", 350, 40, with_na=True, d3_on_na=True)
        self.assertIn("&KIND Na", t)
        self.assertNotIn("D3_EXCLUDE_KIND", t)

    def test_numerical_stress(self):
        t = p.force_eval_text(FE, "DZVP-MOLOPT-SR-GTH", 350, 40, stress="DIAGONAL_NUMERICAL")
        self.assertIn("  STRESS_TENSOR DIAGONAL_NUMERICAL\n", t)

    def test_template_drift_is_refused(self):
        with self.assertRaises(ValueError):
            p.force_eval_text(FE.replace("CUTOFF 350", "CUTOFF 400"), "TZVP-MOLOPT-GTH", 450, 60)


class RunsTest(unittest.TestCase):
    def test_run_order(self):
        self.assertEqual(p.run_order("F1"), ["S0", "S1", "S2", "S3", "S4", "R"])
        self.assertEqual(p.run_order("F3"), ["S0", "S0-numstress", "S1", "S2", "S3", "S4", "R"])
        self.assertEqual(p.run_order("F8"), ["S0", "S0-d3na", "S1", "S2", "S3", "S4", "R"])

    def test_run_spec(self):
        self.assertEqual(p.run_spec("R"), ("TZV2P-MOLOPT-GTH", 600, 60, "ANALYTICAL", False))
        self.assertEqual(p.run_spec("S0-d3na"),
                         ("DZVP-MOLOPT-SR-GTH", 350, 40, "ANALYTICAL", True))
        self.assertEqual(p.run_spec("S0-numstress")[3], "DIAGONAL_NUMERICAL")

    def test_sp_input(self):
        fe = p.force_eval_text(FE, "TZVP-MOLOPT-GTH", 600, 60)
        t = fill(SP, {"FRAME": "F1", "RUN": "S4", "DESCRIPTION": p.describe("S4"),
                      "FORCEEVAL": fe})
        self.assertIn("  PROJECT S4\n", t)
        self.assertIn("  RUN_TYPE ENERGY_FORCE\n", t)
        self.assertEqual(t.count("@INCLUDE cell.inc"), 1)
        self.assertEqual(t.count("@INCLUDE coords.inc"), 1)

    def test_job_script(self):
        t = fill(JOB, {"JOBNAME": "labels-F3", "PARTITION": "EPYC_9734", "NODE": "n12",
                       "NTASKS": 112, "CPT": 2, "MODULE": "cp2k/x",
                       "SETTINGS": " ".join(p.run_order("F3"))})
        self.assertIn("for s in S0 S0-numstress S1 S2 S3 S4 R; do", t)
        self.assertIn("#SBATCH -n 112\n", t)
        self.assertIn("PROGRAM ENDED AT", t)


class SelectionTest(unittest.TestCase):
    def test_shared_choice(self):
        recs = [(10, 5, 2.70, 0.30), (10, 6, 3.10, 0.01),   # 0.01 has R_NN > 2.8: ignored
                (20, 5, 2.60, 0.05), (30, 7, 2.65, 0.05)]   # tie on |delta|: earlier step
        self.assertEqual(p.shared_choice(recs), (20, 5, 2.60, 0.05))
        self.assertIsNone(p.shared_choice([(10, 5, None, None), (10, 6, 3.0, 0.1)]))

    def test_first_shell_minimum_image(self):
        cell = 10.0
        els = ["Na", "O", "N", "O", "C"]
        pos = [[0.5, 0.5, 0.5], [2.9, 0.5, 0.5], [3.6, 0.5, 0.5], [8.0, 0.5, 0.5],
               [1.5, 0.5, 0.5]]
        # O at 2.4 A in; N at 3.1 A out; O across the boundary at 2.5 A in; C ignored
        self.assertEqual(p.first_shell(els, pos, cell), [1, 3])


if __name__ == "__main__":
    unittest.main()
