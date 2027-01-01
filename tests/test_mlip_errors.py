"""Tests for src/mlip_errors.py (synthetic test sets with known errors)."""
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
import mlip_errors as x  # noqa: E402
from extract_labels import GPA_EV_A3, extxyz_frame  # noqa: E402

CELL = 18.2


def base(at, proton=None):
    """A DMIm N3 at `at` with its two C (one C-H); proton: N3-H distance along +x."""
    a = [("N", at), ("C", [at[0], at[1] + 1.3, at[2]]), ("C", [at[0], at[1] - 1.3, at[2]]),
         ("H", [at[0], at[1] + 2.4, at[2]])]
    return a + ([("H", [at[0] + proton, at[1], at[2]])] if proton else [])


def fsi(at):
    return [("S", at), ("S", [at[0], at[1], at[2] + 2.7]), ("O", [at[0], at[1] + 1.4, at[2]]),
            ("F", [at[0], at[1] - 1.5, at[2]])]


def frame(source, comp, atoms, step=100):
    n = len(atoms)
    return {"els": [e for e, _ in atoms],
            "pos": [["{:.6f}".format(c) for c in p] for _, p in atoms],
            "cell": ["{:.4f}".format(CELL)] * 3, "energy": -1000.0,
            "forces": [[0.1, -0.2, 0.3]] * n,
            "stress": [0.01] * 6, "dipole": [0.0] * 3, "dipole_quantum": [CELL] * 3,
            "hirshfeld": [0.0] * n, "mulliken": [0.0] * n, "source": source, "set": "test",
            "step": step, "composition": comp, "frame": "{}/s{:06d}".format(source, step)}


NEAR = frame("bias-1-4-T", "HFSI:DMIm 1:4",
             base([5.0, 5.0, 5.0], 1.3) + base([7.7, 5.0, 5.0]) + fsi([12.0, 12.0, 12.0]))
FAR = frame("300k-1-4", "HFSI:DMIm 1:4",
            base([5.0, 5.0, 5.0], 1.05) + base([9.0, 5.0, 5.0]) + fsi([12.0, 12.0, 12.0]))
NA = frame("na-1-4", "NaFSI:DMIm 1:4",
           base([5.0, 5.0, 5.0]) + [("Na", [7.4, 5.0, 5.0])] + fsi([12.0, 12.0, 12.0]))
IM = frame("im-1-4", "HFSI:Im 1:4",
           base([5.0, 5.0, 5.0], 1.05) + base([9.0, 5.0, 5.0], 1.02) + fsi([12.0, 12.0, 12.0]))


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.b = Path(tmp.name)
        self.data = self.b / "data"
        self.data.mkdir()
        self.frames = [NEAR, FAR, NA, IM]
        files = {}
        for f in self.frames:
            name = f["source"] + ".test.extxyz"
            (self.data / name).write_text(extxyz_frame(f))
            files[name] = {"sha256": hashlib.sha256((self.data / name).read_bytes()).hexdigest()}
        files["300k-1-4.pool.extxyz"] = {"sha256": "never read"}
        (self.data / "MANIFEST.json").write_text(json.dumps({"files": files}))

    def model(self, name="m", dx=lambda f, i: 0.0, de=0.0, ds=0.0, frames=None):
        """A mace_eval_configs-like file: dx (eV/A) added to the x force of atom i."""
        text = ""
        for f in self.frames if frames is None else frames:
            lines = extxyz_frame(f).rstrip("\n").split("\n")
            s = f["stress"]
            t = [[s[0] + ds, s[5], s[4]], [s[5], s[1], s[3]], [s[4], s[3], s[2]]]
            lines[1] = lines[1].replace("mulliken_charges:R:1",
                                        "mulliken_charges:R:1:MACE_forces:R:3")
            lines[1] += ' MACE_energy={} MACE_stress="_JSON {}"'.format(
                f["energy"] + de, json.dumps(t))
            for i, r in enumerate(f["forces"]):
                lines[2 + i] += " {:.8f} {:.8f} {:.8f}".format(r[0] + dx(f, i), r[1], r[2])
            text += "\n".join(lines) + "\n"
        path = self.b / (name + ".extxyz")
        path.write_text(text)
        return path

    def run_main(self, *models):
        out = io.StringIO()
        args = ["--ref", str(self.data)]
        for m in models:
            args += ["--model", m]
        with contextlib.redirect_stdout(out):
            x.main(args)
        return out.getvalue()

    def errors(self, path):
        refs = x.read_refs([self.data])
        return x.errors(refs, x.describe_all(refs), x.read_model(path, refs))

    def refuses(self, text, call, *args):
        with self.assertRaises(SystemExit) as e:
            call(*args)
        self.assertIn(text, str(e.exception))


class Errors(Case):
    def test_groups(self):
        r = self.errors(self.model())
        self.assertEqual({g: v["frames"] for g, v in r.items()},
                         {"bias-1-4-T": 1, "300k-1-4": 1, "na-1-4": 1, "im-1-4": 1,
                          x.POOL: 2, x.NEAR: 1})
        self.assertEqual((r[x.POOL]["F"]["all"], r[x.POOL]["E"]), (0.0, 0.0))

    def test_transferable_h_only(self):
        """0.1 eV/A on x of the N-H of the pool: 100/sqrt(3) on it, diluted elsewhere."""
        h = {id(NEAR): 4, id(FAR): 4}
        r = self.errors(self.model(dx=lambda f, i: 0.1 if h.get(id(f)) == i else 0.0))
        f, n = r[x.POOL]["F"], len(NEAR["els"])
        self.assertAlmostEqual(f["H+"], 100 / 3 ** 0.5, places=3)
        self.assertAlmostEqual(f["all"], 100 / (3 * n) ** 0.5, places=3)
        self.assertAlmostEqual(f["H"], 100 / 9 ** 0.5, places=3)     # 3 H per frame
        self.assertEqual(f["C"], 0.0)
        self.assertIsNone(f["Na"])
        self.assertEqual(r["im-1-4"]["F"]["H+"], 0.0)
        self.assertIsNone(r["na-1-4"]["F"]["H+"])

    def test_na_and_im_stay_out_of_the_pool(self):
        r = self.errors(self.model(dx=lambda f, i: 0.3 if f in (NA, IM) else 0.0))
        self.assertEqual(r[x.POOL]["F"]["all"], 0.0)
        self.assertAlmostEqual(r["na-1-4"]["F"]["Na"], 300 / 3 ** 0.5, places=3)

    def test_energy_and_stress(self):
        n = len(NEAR["els"])
        r = self.errors(self.model(de=-0.013, ds=2 * GPA_EV_A3))["bias-1-4-T"]
        self.assertAlmostEqual(r["E"], 13.0 / n, places=5)
        self.assertAlmostEqual(r["E_mean"], -13.0 / n, places=5)
        self.assertAlmostEqual(r["S"], 2 / 6 ** 0.5, places=6)

    def test_stress_order(self):
        self.assertEqual(x.voigt("_JSON [[1, 6, 5], [6, 2, 4], [5, 4, 3]]"), [1, 2, 3, 4, 5, 6])

    def test_h_off_n_is_counted_apart(self):
        atoms = base([5.0, 5.0, 5.0]) + base([9.0, 5.0, 5.0]) + fsi([12.0, 12.0, 12.0]) + \
            [("H", [12.9, 13.4, 12.0])]
        fr = {"info": {"Lattice": "18.2 0 0", "composition": "HFSI:DMIm 1:4", "frame": "f"},
              "species": [e for e, _ in atoms], "pos": [p for _, p in atoms]}
        idx, off, near = x.describe(fr, [0, 4])
        self.assertEqual((idx["H+"], off, near), ([], 1, False))

    def test_lost_proton_refused(self):
        fr = {"info": {"Lattice": "18.2 0 0", "composition": "HFSI:DMIm 1:4", "frame": "f"},
              "species": ["N", "S", "S"], "pos": [[1, 1, 1], [5, 5, 5], [8, 5, 5]]}
        self.refuses("0 H+ for 2 S", x.describe, fr, [0])


class Rules(Case):
    def test_g1_limits(self):
        r = {x.POOL: {"F": {"all": 60.0, "H+": 80.0}}}
        self.assertTrue(x.g1(r))
        r[x.POOL]["F"]["all"] = 60.01
        self.assertFalse(x.g1(r))
        r[x.POOL]["F"].update({"all": 1.0, "H+": 80.01})
        self.assertFalse(x.g1(r))

    def test_id1_limit(self):
        self.assertFalse(x.still_improving(33.0, 30.0))
        self.assertTrue(x.still_improving(33.1, 30.0))

    def test_report(self):
        a = self.model("a", dx=lambda f, i: 0.050)
        b = self.model("b", dx=lambda f, i: 0.060)
        out = self.run_main("f100={}".format(a))
        self.assertIn("G1 f100: all atoms 28.87 (<= 60), transferable H 28.87 (<= 80): pass", out)
        self.assertNotIn("ID-1", out)
        out = self.run_main("f100={}".format(a), "f050={}".format(b))
        self.assertIn("ID-1: RMSE(f050) - RMSE(f100) = 5.77 meV/A, 20.0 % of RMSE(f100) "
                      "(limit 10 %): still improving", out)


class Refusals(Case):
    def test_model_file(self):
        refs = x.read_refs([self.data])
        self.refuses("1 of the 4 test frames missing", x.read_model,
                     self.model(frames=[NEAR, FAR, NA]), refs)
        self.refuses("repeated", x.read_model, self.model(frames=[NEAR, NEAR]), refs)
        other = dict(NEAR, forces=[[0.1, -0.2, 0.31]] * len(NEAR["els"]))
        self.refuses("labels differ", x.read_model, self.model(frames=[other]), refs)
        self.refuses("non-finite", x.read_model, self.model(de=float("nan")), refs)

    def test_changed_test_file(self):
        with (self.data / "na-1-4.test.extxyz").open("a") as f:
            f.write("\n")
        self.refuses("sha256 differs", x.read_refs, [self.data])


if __name__ == "__main__":
    unittest.main()
