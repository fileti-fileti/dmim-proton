"""Tests for src/prep_g3_scan.py (synthetic frames, no CP2K)."""
import contextlib
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import prep_g3_scan as x  # noqa: E402
import write_label_input  # noqa: E402

CELL = 18.2
ELS = ["N", "N", "H", "N", "N", "H", "C"]
LAYOUT = "n12:EPYC_9734:112:2"


def frame(r1, r2):
    """Pair 1 crosses the cell boundary along x (H off the line); pair 2 along y."""
    return [[17.5, 1.0, 1.0], [17.5 + r1 - CELL, 1.0, 1.0], [18.5, 1.2, 1.0],
            [5.0, 5.0, 5.0], [5.0, 5.0 + r2, 5.0], [5.0, 6.1, 5.1], [10.0, 10.0, 10.0]]


class Geometry(unittest.TestCase):
    def test_grid_is_the_g3_rule(self):
        self.assertEqual(x.deltas(), [-0.75, -0.6, -0.45, -0.3, -0.15, 0.0,
                                      0.15, 0.3, 0.45, 0.6, 0.75])
        self.assertEqual([x.point_name(d) for d in (-0.6, 0.0, 0.15)],
                         ["dm060", "dp000", "dp015"])

    def test_place_across_the_boundary(self):
        pos, pair = frame(2.7, 2.9), (0, 2, 1)
        for dl in x.deltas():
            new = x.place(pos, pair, CELL, dl)
            g = x.pair_geometry(new, pair, CELL)
            self.assertAlmostEqual(g["delta"], dl)
            self.assertAlmostEqual(g["d_DH"] + g["d_AH"], 2.7)      # on the line
            self.assertLess(abs(new[2][0] - pos[2][0]), 1.0)        # same image
            self.assertEqual([p for i, p in enumerate(new) if i != 2],
                             [p for i, p in enumerate(pos) if i != 2])

    def test_delta_outside_the_pair(self):
        with self.assertRaises(ValueError):
            x.place(frame(2.7, 2.9), (0, 2, 1), CELL, 2.7)


class Prepare(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        b = Path(tmp.name)
        self.runs, self.out, self.dirty = b / "labels", b / "g3", ""
        text = write_label_input.text(False)
        frames = []
        # (R_NN window 2.65, R_NN window 2.85, set)
        for step, r1, r2, st in ((100, 2.70, 2.86, "test"), (200, 2.66, 2.95, "test"),
                                 (300, 2.65, 2.85, "pool")):
            d = "{}/s{:06d}".format(x.SOURCE, step)
            f = self.runs / d
            f.mkdir(parents=True)
            (f / "label.inp").write_text(text)
            (f / "coords.inc").write_text(x.coords_text(ELS, frame(r1, r2)))
            (f / "cell.inc").write_text("ABC 18.2000 18.2000 18.2000\n")
            frames.append({"step": step, "set": st, "filter": [], "dir": d})
        (self.runs / x.SOURCE / "RUN_INFO.json").write_text(json.dumps(
            {"frames": frames, "label_input_sha256": hashlib.sha256(text.encode()).hexdigest()}))
        bias = b / "bias.json"
        bias.write_text(json.dumps({"pairs": [
            {"window_A": 2.65, "donor_N": 1, "H": 3, "acceptor_N": 2},
            {"window_A": 2.85, "donor_N": 4, "H": 6, "acceptor_N": 5}]}))
        self.label = ({"energy": 0.0}, [])
        for p in (mock.patch.object(x, "SRC_RUNS", self.runs),
                  mock.patch.object(x, "BIAS_INFO", bias),
                  mock.patch.object(x, "OUT", self.out),
                  mock.patch.object(x, "read_label", lambda d: self.label),
                  mock.patch.object(x, "machine_info",
                                    lambda: ("neumann", "cp2k/x", ["EPYC_9734"])),
                  mock.patch.object(x, "git", lambda *a: self.dirty if a[0] == "status"
                                    else "abc123")):
            p.start()
            self.addCleanup(p.stop)

    def run_main(self, *argv):
        with contextlib.redirect_stdout(io.StringIO()) as s:
            x.main(list(argv))
        return s.getvalue()

    def test_check_picks_the_closest_test_frames_and_writes_nothing(self):
        out = self.run_main("--check")
        self.assertIn("window 2.65 A: bias-1-4-T/s000200", out)
        self.assertIn("window 2.85 A: bias-1-4-T/s000100", out)
        self.assertIn("22 single points", out)
        self.assertFalse(self.out.exists())

    def test_run_dir(self):
        self.run_main("--layout", LAYOUT)
        info = json.loads((self.out / "RUN_INFO.json").read_text())
        chunk = (self.out / "chunks" / "g3.txt").read_text().split()
        self.assertEqual(len(chunk), 22)
        self.assertEqual(chunk, info["chunk"])
        self.assertEqual(info["commit"], "abc123")
        for scan in info["scans"]:
            src = (self.runs / scan["frame"] / "coords.inc").read_text().split("\n")
            for p in scan["points"]:
                d = self.out / p["dir"]
                new = (d / "coords.inc").read_text().split("\n")
                self.assertEqual([i + 1 for i, (a, b) in enumerate(zip(src, new)) if a != b],
                                 [scan["H"]])                       # only the H moved
                self.assertEqual((d / "label.inp").read_text(), write_label_input.text(False))
        job = (self.out / "job-n12.sh").read_text()
        self.assertIn("#SBATCH -n 112", job)
        self.assertNotIn("@NODE@", job)

    def test_refusals(self):
        self.dirty = " M file"
        with self.assertRaises(SystemExit):
            self.run_main("--layout", LAYOUT)
        self.dirty = ""
        self.label = (None, ["not ended"])
        with self.assertRaises(SystemExit):
            self.run_main("--layout", LAYOUT)
        self.assertFalse(self.out.exists())
        self.label = ({"energy": 0.0}, [])
        self.out.mkdir()
        with self.assertRaises(SystemExit):
            self.run_main("--layout", LAYOUT)


if __name__ == "__main__":
    unittest.main()
