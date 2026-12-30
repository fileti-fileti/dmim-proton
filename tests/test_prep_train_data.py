"""src/prep_train_data.py: valid block, nested subsets, epochs, configs and refusals."""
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
import prep_train_data as t  # noqa: E402


def frame(src, st, step):
    return ('1\nLattice="9 0 0 0 9 0 0 0 9" REF_energy=-1.0 config_type={0} set={1} step={2} '
            'composition="HFSI:DMIm 1:4" frame="{0}/s{2:06d}" pbc="T T T"\nH 0 0 {2}\n'
            .format(src, st, step))


# a: 40 pool frames (valid block: the last 4, 3700-4000), transfer at both sides and at an
# edge of the block; b: 10 pool frames (10 % is 1, the minimum 2 applies)
SPEC = {("a", "pool"): range(100, 4001, 100), ("a", "transfer"): [150, 3650, 3750, 3990],
        ("a", "test"): [5000], ("b", "pool"): range(1, 11)}


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.data = self.tmp / "labels"
        self.data.mkdir()
        files = {}
        for (src, st), steps in SPEC.items():
            text = "".join(frame(src, st, s) for s in steps)
            name = "{}.{}.extxyz".format(src, st)
            (self.data / name).write_text(text)
            files[name] = {"frames": len(steps),
                           "sha256": hashlib.sha256(text.encode()).hexdigest()}
        self.man = {"commit": "abc", "files": files}
        self.save()
        self.cfg = self.tmp / "cfg"
        self.cfg.mkdir()
        self.configs(150, 300, 630)
        git = t.git
        self.addCleanup(setattr, t, "git", git)
        t.git = lambda *a: "" if a[0] == "status" else "c0"

    def save(self):
        (self.data / "MANIFEST.json").write_text(json.dumps(self.man))

    def configs(self, *ep, **kw):
        pat = kw.get("pat", (40, 80, 160))
        for (key, _), n, p in zip(t.SUBSETS, ep, pat):
            name = t.CONFIGS[key]
            (self.cfg / name).write_text(
                'name: "{}"\ntrain_file: d/train_{}.extxyz\nmax_num_epochs: {}\n'
                "patience: {}\nscheduler_patience: {}\nbatch_size: 2\nlr: {}\n".format(
                    name[:-5], key, n, p, p // 4, kw.get(key, "0.0002")))

    def main(self, *a):
        with contextlib.redirect_stdout(io.StringIO()) as s:
            t.main(list(a), datasets=(self.data,), config_dir=self.cfg)
        return s.getvalue()

    def refused(self, text, *a):
        with self.assertRaises(SystemExit) as cm:
            self.main(*(a or ("--check",)))
        self.assertIn(text, str(cm.exception))


class TestSplit(Base):
    def sets(self):
        return t.split(t.load((self.data,))[0])

    def ids(self, key):
        return [(f["source"], f["step"]) for f in self.sets()[0][key]]

    def test_valid_block(self):
        self.assertEqual(self.ids("valid"), [("a", 3700), ("a", 3750), ("a", 3800), ("a", 3900),
                                             ("a", 3990), ("a", 4000), ("b", 9), ("b", 10)])

    def test_train_disjoint_and_complete(self):
        tr, va = self.ids("f100"), self.ids("valid")
        self.assertFalse(set(tr) & set(va))
        self.assertEqual(len(tr) + len(va), 40 + 4 + 10)
        self.assertIn(("a", 3650), tr)
        self.assertNotIn(("a", 5000), tr + va)        # the test frame

    def test_nested(self):
        f100, f050, f025 = (self.ids(k) for k in ("f100", "f050", "f025"))
        self.assertTrue(set(f025) < set(f050) < set(f100))
        self.assertEqual((len(f100), len(f050), len(f025)), (46, 23, 12))
        self.assertEqual(f050[:3], [("a", 100), ("a", 200), ("a", 400)])   # 150 is 2nd

    def test_epochs_same_steps(self):
        self.assertEqual(t.epochs({"f100": [0] * 46, "f050": [0] * 23, "f025": [0] * 12}),
                         {"f100": 150, "f050": 313, "f025": 575})


class TestRun(Base):
    def setUp(self):
        super(TestRun, self).setUp()
        self.configs(150, 313, 575)
        self.out = self.tmp / "out"

    def test_check(self):
        self.assertIn("configs: ok", self.main("--check"))
        self.assertFalse(self.out.exists())

    def test_out(self):
        self.main("--out", str(self.out))
        sums = dict(reversed(line.split("  ")) for line in
                    (self.out / "SHA256SUMS").read_text().splitlines())
        self.assertEqual(sorted(sums), ["MANIFEST.json", "train_f025.extxyz",
                                        "train_f050.extxyz", "train_f100.extxyz",
                                        "valid.extxyz"])
        for name, h in sums.items():
            self.assertEqual(t.sha256(self.out / name), h)
        self.assertTrue((self.out / "valid.extxyz").read_text().startswith(
            frame("a", "pool", 3700)))
        man = json.loads((self.out / "MANIFEST.json").read_text())
        self.assertEqual(man["files"]["valid.extxyz"]["frames"], 8)
        self.assertEqual(man["max_num_epochs"], {"f100": 150, "f050": 313, "f025": 575})
        self.refused("exists", "--out", str(self.out))

    def test_dirty_tree(self):
        t.git = lambda *a: " M x"
        self.refused("uncommitted", "--out", str(self.out))

    def test_changed_data(self):
        p = self.data / "b.pool.extxyz"
        p.write_text(p.read_text() + frame("b", "pool", 11))
        self.refused("differs from its manifest")

    def test_test_frame_in_a_pool_file(self):
        text = frame("b", "test", 1)
        (self.data / "b.pool.extxyz").write_text(text)
        self.man["files"]["b.pool.extxyz"] = {
            "frames": 1, "sha256": hashlib.sha256(text.encode()).hexdigest()}
        self.save()
        self.refused("not training side")

    def test_configs(self):
        self.configs(150, 313, 574)
        self.refused("max_num_epochs 574")
        self.configs(150, 313, 575, f050="0.001")
        self.refused("beyond name")
        self.configs(150, 313, 575, pat=(40, 80, 40))
        self.refused("patience 40, expected 160")


class TestRepoConfigs(unittest.TestCase):
    def test_a3_values(self):
        """M4: the A3 values, as fixed in docs/mlip-validation.md."""
        e = t.read_flat_yaml((t.CONFIG_DIR / t.CONFIGS["f100"]).read_text(), "m0")
        want = {"E0s": "estimated", "loss": "weighted", "energy_weight": "1.0",
                "forces_weight": "100.0", "stress_weight": "0.0", "lr": "0.0002",
                "batch_size": "2", "max_num_epochs": "150", "patience": "40",
                "scheduler_patience": "10", "r_max": "6.0", "ema_decay": "0.99",
                "amsgrad": "true", "default_dtype": "float64", "seed": "1",
                "multiheads_finetuning": "False"}
        self.assertEqual({k: t.get(e, k) for k in want}, want)
        self.assertIsNone(t.get(e, "test_file"))


if __name__ == "__main__":
    unittest.main()
