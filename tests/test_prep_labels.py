"""Tests for src/prep_labels.py and inputs/phase1-labels/job.sh."""
import json
import math
import os
import random
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import prep_labels as p  # noqa: E402
import write_label_input  # noqa: E402
from prep_400k_runs import fill  # noqa: E402

DOC = (ROOT / "docs" / "phase1-dataset.md").read_text()
TEMPLATE = (ROOT / "inputs" / "phase1-labels" / "job.sh").read_text()
CELL = 30.0


def add(a, b, s=1.0):
    return [x + s * y for x, y in zip(a, b)]


def fsi(o):
    """One FSI with bond lengths near BLYP values; S-N-S linear (geometry is not the point)."""
    s1, s2 = add(o, [1.58, 0, 0]), add(o, [-1.58, 0, 0])
    at = [("N", o), ("S", s1), ("S", s2)]
    for s, sx in ((s1, 1), (s2, -1)):
        at += [("F", add(s, [0, 1.58, 0])), ("O", add(s, [0.5 * sx, -0.7, 1.1])),
               ("O", add(s, [0.5 * sx, -0.7, -1.1]))]
    return at


def dmimh(c):
    """DMImH+: planar ring N1 C2 N3 C4 C5, methyls on N1 and C2, acidic H on N3 (last atom)."""
    r = 1.37 / (2 * math.sin(math.radians(36)))
    at, u = [], []
    for el, ang in zip("NCNCC", (90, 162, 234, 306, 18)):
        uu = [math.cos(math.radians(ang)), math.sin(math.radians(ang)), 0.0]
        u.append(uu)
        at.append((el, add(c, uu, r)))
    for k, d in ((0, 1.47), (1, 1.49)):
        cm = add(c, u[k], r + d)
        at.append(("C", cm))
        v = [-u[k][1], u[k][0], 0.0]
        for th in (0, 120, 240):
            t = math.radians(th)
            dv = [0.334 * u[k][i] + 0.943 * (math.cos(t) * v[i] + math.sin(t) * [0, 0, 1][i])
                  for i in range(3)]
            at.append(("H", add(cm, dv, 1.09)))
    for k in (3, 4):
        at.append(("H", add(at[k][1], u[k], 1.08)))
    at.append(("H", add(at[2][1], u[2], 1.02)))
    return at, at[2][1], u[2]


def system():
    base, n3, u = dmimh([15, 15, 15])
    atoms = fsi([5, 5, 5]) + base
    els, pos = [e for e, _ in atoms], [list(r) for _, r in atoms]
    return els, pos, [len(atoms) - 1], n3, u


class SelectionTest(unittest.TestCase):
    def test_grids_match_doc(self):
        self.assertEqual(len(p.grid(*p.PROD_POOL)), 70)
        self.assertEqual(len(p.grid(*p.PROD_TEST)), 20)
        self.assertEqual(len(p.grid(*p.BIAS_STEPS)), 50)
        self.assertEqual(p.STRIDE * 0.5, 50.0)
        for text in ("steps 100, 200, …, 7,000: 70 per run", "steps 8,100, …, 10,000: 20 per run",
                     "steps 100, …, 5,000: 50 per run", "100 per box, evenly spaced over the pool",
                     "steps N − 2,000, …, N − 100: 20 per box", "≤ N − 3,000 → pool",
                     "steps divisible by 20", "|δ| < 0.2 Å", "At most 50 per run",
                     "R_NN ≤ 2.8 Å"):
            self.assertIn(text, DOC)
        self.assertEqual(p.DELTA_RNN_MAX, 2.8)
        self.assertEqual((p.TRANSFER_STRIDE, p.TRANSFER_MAX, p.TRANSFER_DELTA), (20, 50, 0.2))

    def test_uniform_total_is_1100(self):
        steps = {"prod": set(range(0, 10001)), "bias-train": set(range(0, 5001)),
                 "bias-test": set(range(0, 5001)), "legacy": set(range(5001, 65803))}
        n = {"pool": 0, "test": 0}
        for e in p.SOURCES:
            for s in p.plan_steps(e[4], steps[e[4]]).values():
                n[s] += 1
        self.assertEqual(n, {"pool": 870, "test": 230})

    def test_legacy_plan(self):
        steps = set(range(5001, 65803))
        out = p.plan_steps("legacy", steps)
        pool = sorted(s for s, v in out.items() if v == "pool")
        test = sorted(s for s, v in out.items() if v == "test")
        self.assertEqual(len(pool), 100)
        self.assertEqual((pool[0], pool[-1]), (5001, 65802 - 3000))
        self.assertEqual(test, list(range(65802 - 2000, 65802, 100)))
        gaps = [b - a for a, b in zip(pool, pool[1:])]
        self.assertLessEqual(max(gaps) - min(gaps), 1)
        self.assertAlmostEqual(gaps[0] * 0.5 / 1000, 0.3, delta=0.02)   # ~0.3 ps
        self.assertNotIn(65802, out)

    def test_missing_step_refused(self):
        with self.assertRaises(ValueError):
            p.plan_steps("prod", set(range(0, 9000)))

    def test_evenly(self):
        items = list(range(1000))
        out = p.evenly(items, 50)
        self.assertEqual(len(out), 50)
        self.assertEqual((out[0], out[-1]), (0, 999))
        self.assertTrue(all(a < b for a, b in zip(out, out[1:])))
        self.assertEqual(p.evenly(items[:7], 50), items[:7])
        self.assertEqual(p.evenly(items[:51], 50), [i for i in range(51) if i != 25])

    def test_transfer_grid(self):
        prod, bias = p.transfer_grid("prod"), p.transfer_grid("bias-train")
        self.assertEqual((len(prod), len(bias)), (280, 200))
        for g, last in ((prod, 7000), (bias, 5000)):
            self.assertTrue(all(s % 20 == 0 and s % 100 and 0 < s <= last for s in g))

    def test_transfer_record(self):
        self.assertIsNone(p.transfer_record([(1, None, None), (2, 2.9, 0.0), (3, 2.7, 0.2)]))
        self.assertEqual(p.transfer_record([(3, 2.8, 0.19), (2, 2.6, 0.05), (1, 2.7, 0.05)]),
                         (1, 2.7, 0.05))

    def test_chunks(self):
        items = list(range(93))
        out = p.chunks(items, 20)
        self.assertEqual(sum(out, []), items)
        self.assertEqual([len(c) for c in out], [19, 19, 19, 18, 18])
        self.assertEqual(p.chunks([], 20), [])

    def test_sources(self):
        names = [e[0] for e in p.SOURCES]
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual(sorted(e[0] for e in p.SOURCES if e[5]),
                         ["400k-1-4", "400k-1-8", "bias-1-4-A", "bias-1-4-B", "bias-1-8-A",
                          "seed-1-4", "seed-1-8"])
        self.assertEqual([e[0] for e in p.SOURCES if e[4] == "bias-test"], ["bias-1-4-T"])

    def test_source_line(self):
        line = ("1-1.xyz: last 502 lines of /x/OLD-simulations/1:1/PRODUCTION-pos-1.xyz "
                "(i =    65802, time =    32901.000, E =     -4852.9356159184); cubic cell "
                "19.4600 A from PRODUCTION.inp; extracted 2026-12-10")
        m = p.SOURCE_LINE.match(line)
        self.assertEqual((m.group(1), m.group(3), m.group(4), m.group(5)),
                         ("1-1.xyz", "/x/OLD-simulations/1:1/PRODUCTION-pos-1.xyz", "65802",
                          "19.4600"))


class FilterTest(unittest.TestCase):
    def test_close_pairs_matches_brute_force(self):
        rnd = random.Random(7)
        for cell, n in ((12.0, 300), (4.0, 20)):
            pos = [[rnd.uniform(-cell, 2 * cell) for _ in range(3)] for _ in range(n)]
            brute = {(i, j) for i in range(n) for j in range(i + 1, n)
                     if p.norm(p.mic(pos[i], pos[j], cell)) < 1.6}
            got = [(i, j) for i, j, _ in p.close_pairs(pos, cell, 1.6)]
            self.assertEqual(len(got), len(set(got)))
            self.assertEqual(set(got), brute)

    def test_topology_and_pass(self):
        els, pos, acid, _, _ = system()
        topo = p.topology(els, pos, CELL, acid)
        self.assertEqual(p.bond_counts(topo), p.expected_bonds(els))
        self.assertEqual(p.check_frame(els, pos, CELL, topo), [])
        self.assertNotIn(acid[0], {k for i, j, _ in topo for k in (i, j)})

    def test_broken_bond(self):
        els, pos, acid, _, _ = system()
        topo = p.topology(els, pos, CELL, acid)
        f = els.index("F")
        pos[f] = add(pos[f], [0, 0.5, 0])            # S-F 2.08 A
        fails = p.check_frame(els, pos, CELL, topo)
        self.assertEqual(len(fails), 1)
        self.assertTrue(fails[0].startswith("bond F-S"))

    def test_shared_and_lost_proton(self):
        els, pos, acid, n3, u = system()
        topo = p.topology(els, pos, CELL, acid)
        pos[acid[0]] = add(n3, u, 1.45)              # H between two N: passes
        self.assertEqual(p.check_frame(els, pos, CELL, topo), [])
        pos[acid[0]] = add(n3, u, 2.5)
        fails = p.check_frame(els, pos, CELL, topo)
        self.assertEqual(fails, ["H {} has no heavy atom within 1.6 A".format(acid[0] + 1)])

    def test_short_distance(self):
        els, pos, acid, _, _ = system()
        topo = p.topology(els, pos, CELL, acid)
        f = els.index("F")
        pos[acid[0]] = add(pos[f], [0, 0, 0.7])
        fails = p.check_frame(els, pos, CELL, topo)
        self.assertEqual(len(fails), 1)
        self.assertRegex(fails[0], r"^atoms \d+ \d+ at 0\.700 A < 0\.8$")

    def test_expected_bonds_refuses_partial_molecules(self):
        with self.assertRaises(ValueError):
            p.expected_bonds(["F", "C"])


class FilesTest(unittest.TestCase):
    def frame(self, step, nat=2):
        lines = ["{:8d}".format(nat), " i = {:8d}, time = {:.3f}, E = -1.0".format(step, step / 2)]
        lines += ["  C  {:.6f} 0.0 0.0".format(step + k) for k in range(nat)]
        return "\n".join(lines) + "\n"

    def test_index_and_read(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "t.xyz"
            path.write_text(self.frame(0) + self.frame(1) + self.frame(2).replace("2.0", "9.0")
                            + self.frame(2))
            nat, off, dups = p.index_xyz(path)
            self.assertEqual((nat, sorted(off), dups), (2, [0, 1, 2], 1))
            els, pos = p.read_frame(path, off[2])
            self.assertEqual((els, pos[0]), (["C", "C"], [2.0, 0.0, 0.0]))
            path.write_text(self.frame(0) + self.frame(1)[:-20])
            with self.assertRaises(ValueError):
                p.index_xyz(path)

    def test_formats_match_phase0a(self):
        self.assertEqual(p.coords_text(["C"], [[1.0, -2.5, 3.25]]),
                         "  C          1.000000        -2.500000         3.250000\n")
        self.assertEqual(p.cell_text(18.2), "ABC 18.2000 18.2000 18.2000\n")
        src = (ROOT / "src" / "prep_label_test.py").read_text()
        self.assertIn('"  {:<2s} {:16.6f} {:16.6f} {:16.6f}\\n"', src)
        self.assertIn('"ABC {0:.4f} {0:.4f} {0:.4f}\\n"', src)


class ReuseTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.saved = (p.ROOT, p.PHASE0A)
        p.ROOT, p.PHASE0A = self.root, self.root / "runs" / "phase0a-labels"
        self.label = write_label_input.text(False)
        run = self.root / "runs" / "seeds" / "hfsi-dmim-1-4"
        run.mkdir(parents=True)
        self.src = {"kind": "run", "xyz": run / "PROD-pos-1.xyz", "sha256": "abc",
                    "name": "seed-1-4"}
        self.f = p.PHASE0A / "F3"
        self.f.mkdir(parents=True)
        (self.f / "RUN_INFO.json").write_text(json.dumps({"source": {
            "run": "runs/seeds/hfsi-dmim-1-4", "file": "PROD-pos-1.xyz", "step": 3500,
            "file_sha256": "abc"}}))
        (self.f / "R.inp").write_text(self.label.replace("PROJECT label", "PROJECT R"))
        (self.f / "coords.inc").write_text("C\n")
        (self.f / "cell.inc").write_text("ABC\n")
        (self.f / "R.out").write_text("*** SCF run converged in 15 steps ***\nPROGRAM ENDED AT x\n")

    def tearDown(self):
        p.ROOT, p.PHASE0A = self.saved
        self._tmp.cleanup()

    def test_match(self):
        self.assertEqual(p.reuse_of(self.src, 3500, "C\n", "ABC\n", self.label),
                         self.f / "R.out")
        self.assertIsNone(p.reuse_of(self.src, 7000, "C\n", "ABC\n", self.label))

    def test_mismatch_refused(self):
        with self.assertRaises(SystemExit):
            p.reuse_of(self.src, 3500, "N\n", "ABC\n", self.label)
        with self.assertRaises(SystemExit):
            p.reuse_of(self.src, 3500, "C\n", "ABC\n", write_label_input.text(True))
        (self.f / "R.out").write_text("SCF run NOT converged\nPROGRAM ENDED AT x\n")
        with self.assertRaises(SystemExit):
            p.reuse_of(self.src, 3500, "C\n", "ABC\n", self.label)


class JobTemplateTest(unittest.TestCase):
    def test_fill_and_syntax(self):
        keys = set(re.findall(r"@([A-Z]+)@", TEMPLATE))
        self.assertEqual(keys, {"NODE", "PARTITION", "NTASKS", "CPT", "MODULE"})
        job = fill(TEMPLATE, {"NODE": "n12", "PARTITION": "EPYC_9734", "NTASKS": 112,
                              "CPT": 2, "MODULE": "cp2k/x"})
        for line in ("#SBATCH -n 112", "#SBATCH --cpus-per-task=2", "#SBATCH --nodelist=n12",
                     "#SBATCH -p EPYC_9734", "module load cp2k/x"):
            self.assertIn(line + "\n", job)
        self.assertIn("grep -qs 'PROGRAM ENDED AT' label.out", job)
        self.assertIn("cp2k.psmp -i label.inp -o label.out", job)
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "job.sh"
            path.write_text(job)
            self.assertEqual(subprocess.call(["bash", "-n", str(path)]), 0)

    def test_every_frame_of_a_chunk_runs(self):
        """mpirun forwards stdin to rank 0: jobs 4704 and 4705 (2026-12-19) ran only the first
        frame of their chunk while the loop read the chunk on stdin."""
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            stubs = d / "bin"
            stubs.mkdir()
            (stubs / "module").write_text("#!/bin/sh\nexit 0\n")
            (stubs / "mpirun").write_text(
                "#!/bin/sh\ncat > /dev/null\necho 'PROGRAM ENDED AT x' > label.out\n")
            for x in stubs.iterdir():
                x.chmod(0o755)
            frames = ["a/s1", "a/s2", "a/s3"]
            for f in frames:
                (d / f).mkdir(parents=True)
            (d / "a" / "s2" / "label.out").write_text("PROGRAM ENDED AT y\n")
            (d / "chunk.txt").write_text("\n".join(frames) + "\n")
            (d / "job.sh").write_text(fill(TEMPLATE, {"NODE": "n12", "PARTITION": "p",
                                                      "NTASKS": 2, "CPT": 1, "MODULE": "m"}))
            env = {k: v for k, v in os.environ.items()
                   if not k.startswith("BASH_FUNC_") and k not in ("BASH_ENV", "ENV")}
            env.update(PATH=str(stubs) + ":" + env["PATH"], SLURM_CPUS_PER_TASK="1",
                       SLURM_JOB_ID="1", SLURM_NTASKS="2")
            r = subprocess.run(["bash", "job.sh", "chunk.txt"], cwd=str(d), env=env,
                               stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, universal_newlines=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertTrue(all((d / f / "label.out").exists() for f in frames), r.stdout)
            self.assertIn("a/s2 already ended", r.stdout)
            self.assertEqual((d / "a" / "s2" / "label.out").read_text(), "PROGRAM ENDED AT y\n")


if __name__ == "__main__":
    unittest.main()
