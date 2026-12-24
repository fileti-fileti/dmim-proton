"""Tests for src/prep_label_retry.py (synthetic runs in the format of runs/phase1-labels/)."""
import contextlib
import difflib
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
import prep_label_retry as x  # noqa: E402
import write_label_input  # noqa: E402
from test_extract_labels import NAFSI, fake_out, forces_of  # noqa: E402

FAKE_INP = "label input NaFSI\n"
ORIG_E = -4855.8882


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


@contextlib.contextmanager
def quiet():
    with contextlib.redirect_stdout(io.StringIO()) as s:
        yield s


class TestInput(unittest.TestCase):
    def test_cg_text_changes_only_the_minimizer_and_the_cap(self):
        base = write_label_input.text(True)
        new = x.cg_text(base)
        diff = [l for l in difflib.unified_diff(base.splitlines(), new.splitlines(), n=0,
                                                lineterm="")
                if l[:1] in "+-" and not l.startswith(("+++", "---"))]
        self.assertEqual([l for l in diff if not l.startswith(("-#", "+#"))], [
            "-        MINIMIZER DIIS", "+        MINIMIZER CG", "+        LINESEARCH 2PNT",
            "-        MAX_SCF 200", "+        MAX_SCF 60"])
        self.assertIn("      MAX_SCF 15\n", new)          # inner loop unchanged
        self.assertEqual(new.count("EPS_SCF 1.0E-7"), 2)
        self.assertIn("PRECONDITIONER FULL_KINETIC", new)
        self.assertIn("D3_EXCLUDE_KIND 7", new)
        self.assertEqual(write_label_input.force_eval_block(new).replace(
            "MINIMIZER CG\n        LINESEARCH 2PNT", "MINIMIZER DIIS").replace(
            "MAX_SCF 60", "MAX_SCF 200"), write_label_input.force_eval_block(base))

    def test_refuses_an_input_without_a_change(self):
        with self.assertRaises(SystemExit):
            x.cg_text(write_label_input.text(True).replace("MINIMIZER DIIS", "MINIMIZER CG"))

    def test_committed_input_is_the_generated_one(self):
        self.assertEqual(x.CG_INPUT.read_text(), x.cg_text(x.base_text()))


class Fake(object):
    """Source runs (the consistency frame ok, the seven stalled), a manifest, a retry dir."""

    def __init__(self, base):
        self.base = Path(base)
        self.src = self.base / "runs" / "phase1-labels"
        self.retry = self.base / "runs" / "phase1-labels-na-retry"
        self.manifest = self.base / "data" / "MANIFEST.json"

    def write(self, failed=None):
        frames = [x.CONSISTENCY] + x.STALLED
        by_src = {}
        for d in frames:
            fdir = self.src / d
            fdir.mkdir(parents=True)
            (fdir / "label.inp").write_text(FAKE_INP)
            (fdir / "coords.inc").write_text("".join(
                "  {:<2s} {:16.6f} {:16.6f} {:16.6f}\n".format(e, 1.0 * i, 2.0, 3.5)
                for i, e in enumerate(NAFSI)))
            (fdir / "cell.inc").write_text("ABC 19.4600 19.4600 19.4600\n")
            (fdir / "label.out").write_text(
                fake_out(NAFSI, energy=ORIG_E) if d == x.CONSISTENCY else
                fake_out(NAFSI, ended=False, scf_ok=False))
            by_src.setdefault(d.split("/")[0], []).append(d)
        for s in by_src:
            (self.src / s / "RUN_INFO.json").write_text(json.dumps({
                "label_input": "inputs/labels/label_na.inp", "label_input_sha256": sha(FAKE_INP)}))
        self.manifest.parent.mkdir(parents=True)
        self.manifest.write_text(json.dumps({
            "commit": "daf93ea", "frames": [{"frame": x.CONSISTENCY}, {"frame": "na-1-1/s005001"}],
            "failed": [{"frame": d} for d in (x.STALLED if failed is None else failed)]}))
        return self


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.fake = Fake(tmp.name)
        saved = {k: getattr(x, k) for k in ("SRC_RUNS", "RETRY", "MANIFEST", "git",
                                            "machine_info")}
        self.addCleanup(lambda: [setattr(x, k, v) for k, v in saved.items()])
        x.SRC_RUNS, x.RETRY, x.MANIFEST = self.fake.src, self.fake.retry, self.fake.manifest
        x.machine_info = lambda: ("neumann", "cp2k/test-module", {"EPYC_9734": {}, "batch": {}})
        self.dirty = False
        x.git = lambda *a: ("M x" if self.dirty else "") if a[0] == "status" else "c0ffee"

    def prep(self):
        with quiet():
            x.prepare("n12:EPYC_9734:112:2")


class TestPrepare(Base):
    def test_layout(self):
        self.fake.write()
        self.prep()
        r = self.fake.retry
        info = json.loads((r / "RUN_INFO.json").read_text())
        self.assertEqual(info["commit"], "c0ffee")
        self.assertEqual(info["chunks"]["test"], [x.CONSISTENCY, x.TEST_STALLED])
        self.assertEqual(sorted(info["chunks"]["rest"]),
                         sorted(d for d in x.STALLED if d != x.TEST_STALLED))
        self.assertEqual((r / "chunks" / "test.txt").read_text(),
                         "na-1-4/s019410\nna-1-1/s019013\n")
        self.assertEqual(len(info["frames"]), 8)
        cg = x.CG_INPUT.read_text()
        for d, fr in info["frames"].items():
            self.assertEqual((r / d / "label.inp").read_text(), cg)
            self.assertEqual((r / d / "coords.inc").read_text(),
                             (self.fake.src / d / "coords.inc").read_text())
            self.assertFalse((r / d / "label.out").exists())
            self.assertEqual(fr["original"], d)
        self.assertEqual(info["frames"][x.CONSISTENCY]["role"], "consistency")
        self.assertEqual(info["label_input_sha256"], x.sha256(x.CG_INPUT))
        job = (r / "job-n12.sh").read_text()
        for s in ("#SBATCH -p EPYC_9734", "#SBATCH -n 112", "#SBATCH --cpus-per-task=2",
                  "#SBATCH --nodelist=n12", "module load cp2k/test-module"):
            self.assertIn(s, job)
        self.assertEqual(info["job"]["cpus"], 224)

    def test_refusals(self):
        self.fake.write()
        self.dirty = True
        with self.assertRaises(SystemExit):
            self.prep()
        self.dirty = False
        self.fake.retry.mkdir(parents=True)
        with self.assertRaises(SystemExit):
            self.prep()

    def test_refuses_other_failed_frames(self):
        self.fake.write(failed=x.STALLED[:-1])
        with self.assertRaises(SystemExit) as cm:
            self.prep()
        self.assertIn("expected the seven", str(cm.exception))

    def test_refuses_a_changed_original_input(self):
        self.fake.write()
        (self.fake.src / x.STALLED[2] / "label.inp").write_text("edited\n")
        with self.assertRaises(SystemExit):
            self.prep()

    def test_refuses_a_stalled_frame_that_converged(self):
        self.fake.write()
        (self.fake.src / x.STALLED[0] / "label.out").write_text(fake_out(NAFSI))
        with self.assertRaises(SystemExit):
            self.prep()


class TestCompare(Base):
    def setUp(self):
        super().setUp()
        self.fake.write()
        self.prep()

    def out(self, d, text):
        (self.fake.retry / d / "label.out").write_text(text)

    def verdict(self):
        with quiet() as s:
            res, v = x.compare(self.fake.retry)
        return res, v, s.getvalue()

    def test_pending(self):
        self.assertIn("not finished", self.verdict()[1])
        self.out(x.CONSISTENCY, fake_out(NAFSI, energy=ORIG_E, outer=12))
        self.out(x.TEST_STALLED, fake_out(NAFSI, ended=False))       # running
        self.assertIn("not finished", self.verdict()[1])

    def test_pass(self):
        self.out(x.CONSISTENCY, fake_out(NAFSI, energy=ORIG_E, outer=12))
        self.out(x.TEST_STALLED, fake_out(NAFSI, outer=30))
        res, v, text = self.verdict()
        self.assertIn("option A passes", v)
        self.assertEqual(res[x.CONSISTENCY]["rmse_meV_A"], 0.0)
        self.assertEqual(res[x.CONSISTENCY]["outer"], 12)
        self.assertAlmostEqual(res[x.TEST_STALLED]["core_h"], 2206.760 * 224 / 3600.0)
        self.assertIn("rest chunk: 0 of 6 converged", text)

    def test_force_tolerance(self):
        f = [[a + 0.00003 for a in row] for row in forces_of(len(NAFSI))]   # 1.54 meV/A
        self.out(x.CONSISTENCY, fake_out(NAFSI, energy=ORIG_E, forces=f))
        self.out(x.TEST_STALLED, fake_out(NAFSI))
        res, v, _ = self.verdict()
        self.assertAlmostEqual(res[x.CONSISTENCY]["rmse_meV_A"],
                               0.00003 * 51.42206747632595 * 1000.0, places=6)
        self.assertIn("option A fails (consistency frame outside the tolerance)", v)

    def test_energy_tolerance(self):
        self.out(x.CONSISTENCY, fake_out(NAFSI, energy=ORIG_E + 2e-6))  # 0.0136 meV/atom
        self.out(x.TEST_STALLED, fake_out(NAFSI))
        res, v, _ = self.verdict()
        self.assertAlmostEqual(res[x.CONSISTENCY]["dE_meV_atom"],
                               2e-6 * 27.211386245988 * 1000.0 / 4, places=6)
        self.assertIn("outside the tolerance", v)

    def test_stalled_not_converged(self):
        self.out(x.CONSISTENCY, fake_out(NAFSI, energy=ORIG_E))
        self.out(x.TEST_STALLED, fake_out(NAFSI, ended=False, scf_ok=False))
        self.assertIn("option A fails (stalled test frame not converged)", self.verdict()[1])

    def test_refuses_changed_inputs_or_original(self):
        self.out(x.CONSISTENCY, fake_out(NAFSI, energy=ORIG_E))
        p = self.fake.src / x.CONSISTENCY / "label.out"
        p.write_text(p.read_text() + "\n")
        with self.assertRaises(SystemExit):
            self.verdict()
        (self.fake.retry / x.TEST_STALLED / "label.inp").write_text("edited\n")
        with self.assertRaises(SystemExit):
            self.verdict()


if __name__ == "__main__":
    unittest.main()
