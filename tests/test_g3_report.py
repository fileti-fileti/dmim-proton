"""Tests for src/g3_report.py (synthetic CP2K outputs of known profiles)."""
import contextlib
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))
import g3_report as x  # noqa: E402
from extract_labels import F_EV_A, HA_EV  # noqa: E402
from prep_labels import coords_text  # noqa: E402
from test_extract_labels import fake_out  # noqa: E402

DELTAS = [round(-0.75 + 0.15 * k, 2) for k in range(11)]
ELS, R_NN, CELL = ["N", "N", "H", "C"], 2.8, 18.2


def double_well(d):
    """eV: minima near +-0.6 A, ~3.0 kcal/mol high, slightly tilted."""
    return 0.13 * ((d / 0.6) ** 2 - 1) ** 2 + 0.01 * d


def single_well(d):
    return 0.2 * (d + 0.6) ** 2


def slope(f, d, h=1e-5):
    return (f(d + h) - f(d - h)) / (2 * h)


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


class Rule(unittest.TestCase):
    def test_barrier_from_the_lower_minimum(self):
        e = [2.0, 1.0, 3.0, 5.0, 2.5, 4.0]
        d = [-0.5, -0.3, -0.1, 0.1, 0.3, 0.5]
        self.assertEqual(x.end_minima(d, e), (1, 4))
        self.assertTrue(x.has_barrier(d, e))
        self.assertEqual(x.quantity(d, e, True), 4.0)

    def test_no_barrier_uses_the_ends(self):
        for f in (single_well, lambda d: d, lambda d: -d):
            e = [f(d) for d in DELTAS]
            self.assertFalse(x.has_barrier(DELTAS, e))
            self.assertAlmostEqual(x.quantity(DELTAS, e, False), e[-1] - e[0])

    def test_force_mismatch_small_for_a_smooth_profile(self):
        for f in (double_well, single_well):
            m = x.force_mismatch(DELTAS, [f(d) for d in DELTAS], [slope(f, d) for d in DELTAS])
            self.assertLess(max(abs(v) for v in m) * x.KCAL, 0.5)


class Report(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.b = Path(tmp.name)
        self.run_dir = self.b / "g3"
        src = self.b / "labels" / "bias-1-4-T"
        src.mkdir(parents=True)
        (src / "RUN_INFO.json").write_text(json.dumps({"composition": "HFSI:DMIm 1:4"}))
        scans = [self.scan(2.65, single_well), self.scan(2.85, double_well)]
        (self.run_dir / "RUN_INFO.json").write_text(json.dumps(
            {"label_input_sha256": sha("inp\n"), "source_runs": str(self.b / "labels"),
             "scans": scans}))

    def point(self, d, f, shift=0.0):
        """label.out of one point: energy f(d) + shift (eV), force on the H from f."""
        frc = [[0.0, 0.0, 0.0] for _ in ELS]
        frc[2] = [-2 * slope(f, d) / F_EV_A, 0.0, 0.0]          # N...N along x
        return fake_out(ELS, energy=-2839.0 + (f(d) + shift) / HA_EV, forces=frc)

    def scan(self, w, f):
        pts = []
        for d in DELTAS:
            name = "w{:.2f}/{:+.2f}".format(w, d)
            p = self.run_dir / name
            p.mkdir(parents=True)
            coords = coords_text(ELS, [[17.0, 1, 1], [17.0 + R_NN - CELL, 1, 1],
                                       [17.0 + (R_NN + d) / 2, 1, 1], [9, 9, 9]])
            (p / "label.inp").write_text("inp\n")
            (p / "coords.inc").write_text(coords)
            (p / "cell.inc").write_text("ABC 18.2000 18.2000 18.2000\n")
            (p / "label.out").write_text(self.point(d, f))
            pts.append({"dir": name, "delta_A": d, "coords_sha256": sha(coords)})
        return {"window_A": w, "frame": "bias-1-4-T/s000500", "donor_N": 1, "acceptor_N": 2,
                "H": 3, "frame_geometry_A": {"R_NN": R_NN}, "points": pts}

    def go(self, *argv):
        with contextlib.redirect_stdout(io.StringIO()) as s:
            x.main(["--run", str(self.run_dir)] + list(argv))
        return s.getvalue()

    def model_file(self, shift):
        """The scan extxyz with MACE_energy = REF_energy + shift(window, delta) (eV)."""
        scan, ev = self.b / "scan.extxyz", self.b / "eval.xyz"
        if not scan.exists():
            self.go("--extxyz", str(scan))
        L = []
        for line in scan.read_text().split("\n"):
            m = {k: a or b for k, a, b in x.INFO.findall(line)}
            if "REF_energy" in m:
                w, d = m["frame"][1:].split("/")
                line += " MACE_energy={:.8f}".format(
                    float(m["REF_energy"]) + 100.0 + shift(float(w), float(d)))
            L.append(line)
        ev.write_text("\n".join(L))
        return str(ev)

    def test_profiles_and_quantities(self):
        out = self.go()
        self.assertNotIn("WARNING", out)
        self.assertIn("no barrier; E(+0.75) - E(-0.75) = {:.3f}".format(
            (single_well(0.75) - single_well(-0.75)) * x.KCAL), out)
        self.assertIn("R: barrier = {:.3f}".format(
            (double_well(0.0) - double_well(-0.6)) * x.KCAL), out)
        self.assertNotIn("G3:", out)

    def test_wrong_scf_state_is_flagged(self):
        (self.run_dir / "w2.85/+0.15/label.out").write_text(self.point(0.15, double_well, 7.5))
        self.assertEqual(self.go().count("WARNING"), 2)

    def test_model_verdict(self):
        self.assertIn("G3: yes", self.go("--model", self.model_file(lambda w, d: 0.0)))
        lim = x.LIMIT / x.KCAL
        near = lambda w, d: 0.95 * lim if w > 2.8 and d == 0 else 0.0   # noqa: E731
        far = lambda w, d: 1.05 * lim if w > 2.8 and d == 0 else 0.0    # noqa: E731
        self.assertIn("G3: yes", self.go("--model", self.model_file(near)))
        out = self.go("--model", self.model_file(far))
        self.assertIn("G3: no", out)
        self.assertEqual(out.count(": pass"), 1)

    def test_model_file_of_other_labels_is_refused(self):
        ev = self.model_file(lambda w, d: 0.0)
        (self.run_dir / "w2.85/+0.15/label.out").write_text(self.point(0.15, double_well, 0.01))
        with self.assertRaises(SystemExit):
            self.go("--model", ev)

    def test_unfinished_window(self):
        (self.run_dir / "w2.65/+0.15/label.out").unlink()
        out = self.go()
        self.assertIn("10 of 11 points ended", out)
        self.assertIn("R: barrier", out)
        self.assertNotIn("no barrier", out)
        with self.assertRaises(SystemExit):
            self.go("--extxyz", str(self.b / "scan.extxyz"))
        self.assertFalse((self.b / "scan.extxyz").exists())

    def test_changed_coordinates_are_refused(self):
        (self.run_dir / "w2.65/+0.15/coords.inc").write_text("  N 0 0 0\n")
        with self.assertRaises(SystemExit):
            self.go()


if __name__ == "__main__":
    unittest.main()
