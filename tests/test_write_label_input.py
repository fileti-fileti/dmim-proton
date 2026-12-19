"""Tests for src/write_label_input.py (Phase 1 label inputs, setting R of Phase 0a)."""
import contextlib
import io
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import prep_label_test as base  # noqa: E402
import write_label_input as wl  # noqa: E402

LABELS = ROOT / "inputs" / "labels"
PHASE0A = ROOT / "runs" / "phase0a-labels"
DOC = " ".join((ROOT / "docs" / "phase0a-label-settings.md").read_text().split())


def run_main(argv):
    with contextlib.redirect_stdout(io.StringIO()):
        return wl.main(argv)


class LabelInputTest(unittest.TestCase):
    def test_setting_is_the_doc_choice(self):
        self.assertEqual(base.SETTINGS[wl.SETTING], ("TZV2P-MOLOPT-GTH", 600, 60))
        self.assertIn("the label input is R = TZV2P-MOLOPT-GTH 600/60 Ry", DOC)

    def test_committed_files_match_the_generator(self):
        for name, with_na in wl.VARIANTS.items():
            self.assertEqual((LABELS / name).read_text(), wl.text(with_na), name)
        self.assertEqual(run_main(["--check"]), 0)

    def test_settings_and_print_keys(self):
        for name, with_na in wl.VARIANTS.items():
            t = wl.text(with_na)
            self.assertEqual(t.count("RUN_TYPE ENERGY_FORCE"), 1, name)
            self.assertEqual(t.count("CUTOFF 600\n"), 1, name)
            self.assertEqual(t.count("REL_CUTOFF 60\n"), 1, name)
            self.assertEqual(t.count("BASIS_SET TZV2P-MOLOPT-GTH"), 6, name)
            self.assertEqual(t.count("SCF_GUESS ATOMIC"), 1, name)
            self.assertEqual(t.count("EPS_SCF 1.0E-7"), 2, name)
            self.assertIn("STRESS_TENSOR ANALYTICAL", t)
            for key in ("&MOMENTS ON", "PERIODIC .TRUE.", "&HIRSHFELD ON", "&MULLIKEN ON",
                        "&FORCES ON", "&STRESS_TENSOR ON", "@INCLUDE coords.inc",
                        "@INCLUDE cell.inc", "REFERENCE_FUNCTIONAL BLYP"):
                self.assertIn(key, t, (name, key))

    def test_na_variant_excludes_d3_on_na_only(self):
        na, hp = wl.text(True), wl.text(False)
        kinds = base.kind_order(na)
        m = re.findall(r"D3_EXCLUDE_KIND (\d+)", na)
        self.assertEqual(len(m), 1)
        self.assertEqual(kinds[int(m[0]) - 1], "Na")
        self.assertIn("BASIS_SET DZVP-MOLOPT-SR-GTH\n      POTENTIAL GTH-BLYP-q9", na)
        self.assertNotIn("Na", base.kind_order(hp))
        self.assertNotIn("D3_EXCLUDE_KIND", hp)

    def test_check_and_write_refuse_a_changed_file(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(run_main(["--check", "--out", d]), 1)
            self.assertEqual(run_main(["--out", d]), 0)
            self.assertEqual(run_main(["--check", "--out", d]), 0)
            p = Path(d) / "label_na.inp"
            p.write_text(p.read_text() + "# edited\n")
            self.assertEqual(run_main(["--check", "--out", d]), 1)
            self.assertEqual(run_main(["--out", d]), 1)
            self.assertTrue(p.read_text().endswith("# edited\n"))

    @unittest.skipUnless((PHASE0A / "F1" / "R.inp").exists()
                         and (PHASE0A / "F8" / "R.inp").exists(),
                         "Phase 0a run dirs not on this machine")
    def test_force_eval_equals_the_phase0a_R_single_point(self):
        for name, frame in (("label_hplus.inp", "F1"), ("label_na.inp", "F8")):
            r = (PHASE0A / frame / "R.inp").read_text()
            label = (LABELS / name).read_text()
            self.assertEqual(wl.force_eval_block(label), wl.force_eval_block(r), name)
            self.assertIn("RUN_TYPE ENERGY_FORCE", r)


if __name__ == "__main__":
    unittest.main()
