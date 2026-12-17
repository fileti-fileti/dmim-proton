"""Tests for src/prep_ref_prime.py (R' inputs added to the Phase 0a frame dirs)."""
import contextlib
import difflib
import io
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import prep_label_test as base  # noqa: E402
import prep_ref_prime as rp  # noqa: E402
from prep_seed_runs import sha256  # noqa: E402

DOC = " ".join((ROOT / "docs" / "phase0a-label-settings.md").read_text().split())
FE = (ROOT / "inputs" / "phase0b-seeds" / "force_eval.inc").read_text()
HFSI = ["N", "C", "H", "O", "S", "F"]
NAFSI = HFSI + ["Na"]


def fake_frame(base_dir, name, els):
    run = Path(base_dir) / name
    run.mkdir(parents=True)
    (run / "coords.inc").write_text("".join(
        "  {:<2s} {:16.6f} {:16.6f} {:16.6f}\n".format(e, 0.0, 0.0, float(i))
        for i, e in enumerate(els)))
    (run / "cell.inc").write_text("ABC 18.2000 18.2000 18.2000\n")
    (run / "R.inp").write_text("existing\n")
    fe = base.force_eval_text(FE, *base.SETTINGS["R"], with_na="Na" in els)
    m = re.search(r"D3_EXCLUDE_KIND (\d+)", fe)
    info = {"frame": name, "n_atoms": len(els), "cell_A": 18.2,
            "scf": {"guess": "ATOMIC", "eps_scf": "1.0E-7"},
            "d3_exclude_kind": int(m.group(1)) if m else None,
            "inputs_sha256": {n: sha256(run / n) for n in ("coords.inc", "cell.inc")}}
    (run / "RUN_INFO.json").write_text(json.dumps(info))
    return run


class SettingTest(unittest.TestCase):
    def test_matches_doc(self):
        b, c, r = rp.SETTING
        self.assertIn("R′ = TZV2P {}/{} Ry".format(c, r), DOC)
        self.assertEqual(b, base.SETTINGS["R"][0])
        self.assertEqual(r, base.SETTINGS["R"][2])

    def test_only_the_cutoff_differs_from_R(self):
        for with_na in (False, True):
            a = base.force_eval_text(FE, *base.SETTINGS["R"], with_na=with_na).split("\n")
            b = base.force_eval_text(FE, *rp.SETTING, with_na=with_na).split("\n")
            diff = [l for l in difflib.unified_diff(a, b, lineterm="", n=0)
                    if l[:1] in "+-" and not l.startswith(("+++", "---"))]
            self.assertEqual(diff, ["-      CUTOFF 600", "+      CUTOFF 800"])


class AddTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = rp.RUNS_DIR
        rp.RUNS_DIR = Path(self.tmp.name)

    def tearDown(self):
        rp.RUNS_DIR = self.old
        self.tmp.cleanup()

    def add(self, name):
        with contextlib.redirect_stdout(io.StringIO()):
            rp.add(name, "batch", "n09", 64, 2, "abc123", "cp2k/x", "neumann")

    def test_files_and_inputs(self):
        run = fake_frame(self.tmp.name, "F1", HFSI)
        before = {n: sha256(run / n) for n in ("coords.inc", "cell.inc", "R.inp",
                                                "RUN_INFO.json")}
        self.add("F1")
        self.assertEqual({n: sha256(run / n) for n in before}, before)
        inp = (run / "Rp.inp").read_text()
        for key in ("  PROJECT Rp\n", "  RUN_TYPE ENERGY_FORCE\n", "      CUTOFF 800\n",
                    "      REL_CUTOFF 60\n", "SCF_GUESS ATOMIC", "  STRESS_TENSOR ANALYTICAL\n",
                    "@INCLUDE coords.inc", "@INCLUDE cell.inc"):
            self.assertIn(key, inp)
        self.assertEqual(set(re.findall(r"BASIS_SET (\S+)", inp)), {"TZV2P-MOLOPT-GTH"})
        self.assertEqual(inp.count("EPS_SCF 1.0E-7"), 2)
        self.assertNotIn("D3_EXCLUDE_KIND", inp)
        job = (run / "job-Rp.sh").read_text()
        for key in ("#SBATCH --job-name=labels-F1-Rp\n", "#SBATCH -p batch\n",
                    "#SBATCH -n 64\n", "#SBATCH --cpus-per-task=2\n",
                    "#SBATCH --nodelist=n09\n", "#SBATCH --output=Rp-slurm-%j.out\n",
                    "#SBATCH --error=Rp-slurm-%j.err\n", "module load cp2k/x\n",
                    "for s in Rp; do"):
            self.assertIn(key, job)
        info = json.loads((run / "RUN_INFO-Rp.json").read_text())
        self.assertEqual(info["layout"], "64 MPI x 2 threads")
        self.assertEqual(info["runs"]["Rp"]["cutoff_Ry"], 800)
        self.assertEqual(info["frame_run_info_sha256"], before["RUN_INFO.json"])
        self.assertEqual(info["inputs_sha256"]["Rp.inp"], sha256(run / "Rp.inp"))
        self.assertEqual(info["inputs_sha256"]["coords.inc"], before["coords.inc"])

    def test_na_frame_keeps_the_exclusion(self):
        run = fake_frame(self.tmp.name, "F8", NAFSI)
        self.add("F8")
        inp = (run / "Rp.inp").read_text()
        k = int(re.search(r"D3_EXCLUDE_KIND (\d+)", inp).group(1))
        self.assertEqual(base.kind_order(inp)[k - 1], "Na")
        self.assertEqual(json.loads((run / "RUN_INFO-Rp.json").read_text())["d3_exclude_kind"],
                         k)

    def test_refusals(self):
        run = fake_frame(self.tmp.name, "F2", HFSI)
        self.add("F2")
        with self.assertRaisesRegex(SystemExit, "already has Rp.inp"):
            self.add("F2")
        run = fake_frame(self.tmp.name, "F3", HFSI)
        (run / "coords.inc").write_text((run / "coords.inc").read_text().replace("0.0", "0.1", 1))
        with self.assertRaisesRegex(SystemExit, "differs from RUN_INFO"):
            self.add("F3")
        with self.assertRaisesRegex(SystemExit, "does not exist"):
            self.add("F5")


if __name__ == "__main__":
    unittest.main()
