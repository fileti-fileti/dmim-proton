"""Tests for src/prep_label_cg.py (synthetic dataset, runs and outputs)."""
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
import prep_label_cg as x  # noqa: E402
from extract_labels import HA_EV  # noqa: E402
from test_extract_labels import NAFSI, fake_out, forces_of  # noqa: E402

BASE_HA = {"na-1-1": -4855.0, "na-1-4": -3212.0, "na-1-8": -2452.0}
NOISE = [0.0, 0.01, -0.01, 0.02, -0.02, 0.005, -0.005, 0.015, -0.015, 0.012]   # Ha
STALLED = ["na-1-1/s000900"]
FLAGGED = ["na-1-4/s000300", "na-1-8/s000500"]
OUTLIER = 0.3                                   # Ha above the base: ~ 8 eV


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def frames_of(src):
    """(dir, set, energy Ha, outer) of a source: 10 frames, steps 100..1000."""
    out = []
    for k, n in enumerate(NOISE):
        d = "{}/s{:06d}".format(src, 100 * (k + 1))
        e = BASE_HA[src] + n + (OUTLIER if d in FLAGGED else 0.0)
        out.append((d, "test" if k == 9 else "pool", e, 90 if d in FLAGGED else 5))
    return out


class Fake(object):
    def __init__(self, base):
        b = Path(base)
        self.src, self.retry1 = b / "phase1-labels", b / "na-retry"
        self.out, self.data = b / "na-cg", b / "data"

    def write(self, extra_flag=None):
        self.data.mkdir(parents=True)
        man = {"commit": "daf93ea", "files": {}, "frames": [], "failed": []}
        for src in BASE_HA:
            lines, rows = [], frames_of(src)
            for d, st, e, n in rows:
                fdir = self.src / d
                fdir.mkdir(parents=True)
                (fdir / "label.inp").write_text("na input\n")
                (fdir / "coords.inc").write_text("".join(
                    "  {} {:.6f} 1.000000 2.000000\n".format(el, 1.0 * i)
                    for i, el in enumerate(NAFSI)))
                (fdir / "cell.inc").write_text("ABC 19.4600 19.4600 19.4600\n")
                if d in STALLED:
                    (fdir / "label.out").write_text(fake_out(NAFSI, ended=False, scf_ok=False))
                    man["failed"].append({"frame": d})
                    continue
                (fdir / "label.out").write_text(fake_out(NAFSI, energy=e))
                ev = e * HA_EV + (50.0 if d == extra_flag else 0.0)
                lines.append('Lattice="x" REF_energy={:.8f} config_type={} set={} step=1 '
                             'frame="{}" pbc="T T T"'.format(ev, src, st, d))
                man["frames"].append({"frame": d, "outer_scf_iter": n})
            name = "{}.all.extxyz".format(src)
            (self.data / name).write_text("\n".join(lines) + "\n")
            man["files"][name] = {"frames": len(lines)}
            (self.src / src / "RUN_INFO.json").write_text(json.dumps(
                {"label_input_sha256": sha("na input\n")}))
        (self.data / "MANIFEST.json").write_text(json.dumps(man))
        return self


@contextlib.contextmanager
def quiet():
    with contextlib.redirect_stdout(io.StringIO()) as s:
        yield s


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.fake = Fake(tmp.name)
        names = ("SRC_RUNS", "RETRY1", "OUT", "DATA", "git", "FLAGGED", "STALLED")
        saved = {k: getattr(x, k) for k in names}
        saved_mi = x.r1.machine_info
        def restore():
            for k, v in saved.items():
                setattr(x, k, v)
        self.addCleanup(restore)
        self.addCleanup(setattr, x.r1, "machine_info", saved_mi)
        x.SRC_RUNS, x.RETRY1 = self.fake.src, self.fake.retry1
        x.OUT, x.DATA = self.fake.out, self.fake.data
        x.FLAGGED, x.STALLED = list(FLAGGED), list(STALLED)
        x.r1.machine_info = lambda: ("neumann", "cp2k/test", {"EPYC_9734": {}})
        x.git = lambda *a: "" if a[0] == "status" else "c0ffee"


class TestPlan(Base):
    def test_screen_and_frames(self):
        self.fake.write()
        p = x.plan()
        self.assertEqual(p["relabel"], STALLED + FLAGGED)
        self.assertEqual(len(p["check"]), 2)
        for d in p["check"]:
            self.assertTrue(d.startswith(x.CHECK_SOURCES))
            self.assertNotIn(d, FLAGGED)
        ref = p["refs"]["na-1-4"]
        self.assertAlmostEqual(ref["median_eV"], (BASE_HA["na-1-4"] + 0.005) * HA_EV, places=4)

    def test_refuses_another_screen(self):
        self.fake.write(extra_flag="na-1-1/s000400")
        with self.assertRaises(SystemExit) as cm:
            x.plan()
        self.assertIn("energy screen", str(cm.exception))

    def test_robust(self):
        med, mad = x.robust([1.0, 2.0, 3.0, 4.0, 100.0])
        self.assertEqual(med, 3.0)
        self.assertAlmostEqual(mad, 1.4826)
        self.assertEqual(x.screen({"na-1-1": [("a", "pool", v, 5) for v in (1, 2, 3, 4)] +
                                   [("b", "pool", 100.0, 5)]}), ["b"])


class TestPrepareCompare(Base):
    def setUp(self):
        super().setUp()
        self.fake.write()
        self.cg = x.CG_INPUT.read_text()

    def prep(self):
        with quiet():
            x.prepare("n12:EPYC_9734:112:2")
        return json.loads((self.fake.out / "RUN_INFO.json").read_text())

    def test_reuse_and_layout(self):
        d = FLAGGED[0]
        (self.fake.retry1 / d).mkdir(parents=True)
        (self.fake.retry1 / d / "label.inp").write_text(self.cg)
        for name in ("coords.inc", "cell.inc"):
            (self.fake.retry1 / d / name).write_text((self.fake.src / d / name).read_text())
        (self.fake.retry1 / d / "label.out").write_text(fake_out(NAFSI, energy=-3212.0))
        info = self.prep()
        self.assertEqual(len(info["frames"]), 5)
        self.assertIn("reused_from", info["frames"][d])
        self.assertNotIn(d, info["chunk"])
        self.assertEqual(info["chunk"][:2], [f for f, r in info["frames"].items()
                                             if r["role"] == "check"])
        self.assertEqual(info["frames"][STALLED[0]]["reason"], "stalled")
        self.assertEqual(info["frames"][FLAGGED[1]]["reason"], "energy outlier")
        for f in info["frames"]:
            self.assertEqual((self.fake.out / f / "label.inp").read_text(), self.cg)

    def test_refuses_a_running_reuse(self):
        d = STALLED[0]
        (self.fake.retry1 / d).mkdir(parents=True)
        (self.fake.retry1 / d / "label.inp").write_text(self.cg)
        for name in ("coords.inc", "cell.inc"):
            (self.fake.retry1 / d / name).write_text((self.fake.src / d / name).read_text())
        (self.fake.retry1 / d / "label.out").write_text(fake_out(NAFSI, ended=False))
        with self.assertRaises(SystemExit) as cm:
            self.prep()
        self.assertIn("still running", str(cm.exception))

    def run_outputs(self, info, check_e=None, flagged=None, stalled=None):
        for d, fr in info["frames"].items():
            src = d.split("/")[0]
            if fr["role"] == "check":
                e = [r[2] for r in frames_of(src) if r[0] == d][0]
                text = fake_out(NAFSI, energy=e if check_e is None else e + check_e)
            elif d in FLAGGED:
                text = (flagged or {}).get(d, fake_out(NAFSI, energy=BASE_HA[src]))
            else:
                text = stalled or fake_out(NAFSI, energy=BASE_HA[src] + 0.01)
            (self.fake.out / d / "label.out").write_text(text)

    def verdict(self):
        with quiet():
            return x.compare(self.fake.out)

    def test_pending(self):
        info = self.prep()
        self.assertEqual(self.verdict()[1], "not finished")

    def test_pass_with_accepted_and_dropped(self):
        info = self.prep()
        same = [r for r in frames_of("na-1-8") if r[0] == FLAGGED[1]][0][2]
        self.run_outputs(info, flagged={
            FLAGGED[0]: fake_out(NAFSI, energy=BASE_HA["na-1-4"] + OUTLIER,
                                 forces=forces_of(len(NAFSI), 2)),      # outlier, differs
            FLAGGED[1]: fake_out(NAFSI, energy=same)})                  # reproduces DIIS
        res, v = self.verdict()
        self.assertIn("method check passes: 2 of 3 relabel frames accepted (1 dropped)", v)
        self.assertFalse(res[FLAGGED[0]]["accepted"])
        self.assertTrue(res[FLAGGED[1]]["accepted"] and res[FLAGGED[1]]["reproduces"])
        self.assertTrue(res[STALLED[0]]["accepted"])
        self.assertLessEqual(abs(res[STALLED[0]]["dev_mad"]), x.MAD_MAX)

    def test_stalled_not_converged_is_dropped(self):
        info = self.prep()
        self.run_outputs(info, stalled=fake_out(NAFSI, ended=False, scf_ok=False))
        res, v = self.verdict()
        self.assertIn("2 of 3 relabel frames accepted (1 dropped)", v)
        self.assertFalse(res[STALLED[0]].get("accepted", False))

    def test_method_check_fails(self):
        info = self.prep()
        self.run_outputs(info, check_e=1e-5)                 # 0.068 meV/atom > 0.01
        self.assertIn("method check fails", self.verdict()[1])

    def test_refuses_changed_inputs(self):
        info = self.prep()
        self.run_outputs(info)
        d = next(iter(info["frames"]))
        (self.fake.out / d / "label.inp").write_text("edited\n")
        with self.assertRaises(SystemExit):
            self.verdict()


if __name__ == "__main__":
    unittest.main()
