"""Tests for src/extract_labels.py (synthetic CP2K label outputs in the real format)."""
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
import extract_labels as x  # noqa: E402

HFSI = ["N", "C", "H", "H"]
NAFSI = ["Na", "N", "O", "F"]
STRESS = [[1.5, -0.2, 0.4], [-0.2, 1.7, -0.4], [0.4, -0.4, 2.1]]   # GPa, CP2K sign
MU = (-42.42907, -5.477146, 29.73342)                              # Debye
QUANTUM = 87.41831775                                              # Debye


def forces_of(n, k=1):
    return [[0.001 * (i + 1) * k, -0.002 * k, 0.0005 * i] for i in range(n)]


def fake_out(els, energy=-2839.251611940788735, forces=None, stress=STRESS, ended=True,
             scf_ok=True, outer=5, repeats=1, mull_els=None, hirsh_n=None, quantum=True):
    """A label.out in the format of runs/phase1-labels/seed-1-4/s000100/label.out."""
    forces = forces or forces_of(len(els))
    mull_els = mull_els or els
    hirsh_n = len(els) if hirsh_n is None else hirsh_n
    L = [" GLOBAL| Total number of message passing processes                           112"]
    for _ in range(repeats):
        if scf_ok:
            L += ["  *** SCF run converged in     9 steps ***", "",
                  "  outer SCF iter =    {} RMS gradient =   0.98E-07 energy =      {:.10f}"
                  .format(outer, energy)]
            if outer is not None:
                L.append("  outer SCF loop converged in   {} iterations or   69 steps".format(
                    outer))
        else:
            L += ["  outer SCF iter =  200 RMS gradient =   0.12E-05", "",
                  "  *** SCF run NOT converged ***"]
        L += ["", " !------!", "                     Mulliken Population Analysis", "",
              " #  Atom  Element  Kind  Atomic population                           Net charge"]
        for i, e in enumerate(mull_els, 1):
            L.append("{:8d} {:>5s} {:8d} {:19.6f} {:38.6f}".format(i, e, 1, 4.9, 0.01 * i))
        L += [" # Total charge                           1664.000000                  0.000000",
              "", " !------!", "", " !------!", "                           Hirshfeld Charges",
              "", "  #Atom  Element  Kind  Ref Charge     Population                    "
              "Net charge"]
        for i in range(1, hirsh_n + 1):
            L.append("{:7d} {:>7s} {:6d} {:11.3f} {:14.3f} {:>28.3f}".format(
                i, els[(i - 1) % len(els)], 1, 5.0, 5.2, -0.1 * i))
        L += ["", "  Total Charge                                                            0.002",
              " !------!", "", " ELECTRIC/MAGNETIC MOMENTS",
              "  Reference Point [Bohr]              0.00000000      0.00000000      0.00000000",
              "  Charges",
              "    Electronic=   1664.00000000    Core= -1664.00000000    Total=    -0.00000000",
              "  Dipole vectors are based on the periodic (Berry phase) operator.",
              "  They are defined modulo integer multiples of the cell matrix [Debye]."]
        if quantum:
            L += ["  [X] [ {:14.8f} {:14.8f} {:14.8f} ] [i]".format(QUANTUM, 0.0, 0.0),
                  "  [Y]=[ {:14.8f} {:14.8f} {:14.8f} ]*[j]".format(0.0, QUANTUM, 0.0),
                  "  [Z] [ {:14.8f} {:14.8f} {:14.8f} ] [k]".format(0.0, 0.0, QUANTUM)]
        L += ["  Dipole moment [Debye]",
              "    X= {:14.7E} Y= {:14.7E} Z= {:14.7E}  Total=     52.0989591".format(*MU), "",
              " ENERGY| Total FORCE_EVAL ( QS ) energy [a.u.]:            {:.15f}".format(
                  energy), "", " ATOMIC FORCES in [a.u.]", "",
              " # Atom   Kind   Element          X              Y              Z"]
        for i, (e, f) in enumerate(zip(els, forces), 1):
            L.append("{:7d} {:6d} {:>6s} {:20.8f} {:14.8f} {:14.8f}".format(i, 1, e, *f))
        L += [" SUM OF ATOMIC FORCES           0.00221049     0.00153743    -0.00053714     "
              "0.00274563", "", " STRESS| Analytical stress tensor [GPa]",
              " STRESS|                        x                   y                   z"]
        for a, row in zip("xyz", stress):
            L.append(" STRESS|      {}  {:20.11E}{:20.11E}{:20.11E}".format(a, *row))
        L += [" STRESS| 1/3 Trace                                            1.76E+00", "",
              " STRESS| Eigenvectors and eigenvalues of the analytical stress tensor [GPa]",
              " STRESS|                        1                   2                   3"]
    L += ["", " CP2K                                 1  1.0    0.030    0.043 2206.667 2206.760"]
    if ended:
        L.append("  **** **** ******  **  PROGRAM ENDED AT                 2026-12-20 05:28:29.606")
    return "\n".join(L) + "\n"


LABEL_INP = {"seed-1-4": "label input HFSI\n", "na-1-1": "label input NaFSI\n"}


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


class FakeRuns(object):
    """runs/phase1-labels with two sources; frames: (step, set, outputs or None, reused)."""

    def __init__(self, base):
        self.base = Path(base)
        self.spec = {
            "seed-1-4": {"els": HFSI, "comp": "HFSI:DMIm 1:4", "frames": [
                (20, "transfer", fake_out(HFSI), False),
                (100, "pool", fake_out(HFSI, energy=-2839.3), True),
                (200, "pool", fake_out(HFSI, energy=-2839.2), False),
                (8100, "test", fake_out(HFSI), False)]},
            "na-1-1": {"els": NAFSI, "comp": "NaFSI:DMIm 1:1", "frames": [
                (5001, "pool", fake_out(NAFSI), False),
                (5585, "pool", fake_out(NAFSI, ended=False, scf_ok=False), False),
                (63802, "test", None, False)]}}

    def write(self):
        to_run, reused = 0, 0
        for src, sp in self.spec.items():
            sdir = self.base / src
            frames = []
            for step, st, out, re_used in sp["frames"]:
                fdir = sdir / "s{:06d}".format(step)
                fdir.mkdir(parents=True)
                (fdir / "label.inp").write_text(LABEL_INP[src])
                (fdir / "coords.inc").write_text("".join(
                    "  {:<2s} {:16.6f} {:16.6f} {:16.6f}\n".format(e, 1.0 * i, 2.0, 3.5)
                    for i, e in enumerate(sp["els"])))
                (fdir / "cell.inc").write_text("ABC 18.2000 18.2000 18.2000\n")
                rec = {"step": step, "set": st, "filter": [],
                       "dir": "{}/s{:06d}".format(src, step)}
                if out is not None:
                    (fdir / "label.out").write_text(out)
                if re_used:
                    rec["reused_from"] = {"file": "runs/phase0a-labels/F1/R.out",
                                          "sha256": sha(out)}
                    reused += 1
                else:
                    to_run += 1
                frames.append(rec)
            frames.append({"step": 300, "set": "pool", "filter": ["min distance 0.7 A"]})
            (sdir / "RUN_INFO.json").write_text(json.dumps({
                "source": src, "composition": sp["comp"],
                "label_input_sha256": sha(LABEL_INP[src]), "frames": frames}))
        (self.base / "RUN_INFO.json").write_text(json.dumps({"to_run": to_run,
                                                             "reused": reused}))
        return self.base


def read_extxyz(text):
    """Frames of an extxyz written by extract_labels: (n, header dict, atom rows)."""
    lines, out, i = text.split("\n"), [], 0
    while i < len(lines) and lines[i].strip():
        n = int(lines[i])
        head, buf, k, quoted = {}, "", None, False
        for ch in lines[i + 1] + " ":
            if ch == '"':
                quoted = not quoted
            elif ch == "=" and not quoted and k is None:
                k, buf = buf, ""
            elif ch == " " and not quoted:
                if k is not None:
                    head[k] = buf
                k, buf = None, ""
            else:
                buf += ch
        rows = [lines[i + 2 + a].split() for a in range(n)]
        out.append((n, head, rows))
        i += n + 2
    return out


@contextlib.contextmanager
def quiet():
    with contextlib.redirect_stdout(io.StringIO()) as s:
        yield s


class TestUnits(unittest.TestCase):
    def test_constants(self):
        self.assertAlmostEqual(x.F_EV_A, 51.42206747632595, places=9)
        self.assertAlmostEqual(x.GPA_EV_A3, 1.0 / 160.2176634, places=15)
        self.assertAlmostEqual(x.DEBYE_EA, 0.2081943, places=7)


class TestReadLabel(unittest.TestCase):
    def frame(self, out, els=HFSI):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        d = Path(tmp.name)
        (d / "coords.inc").write_text("".join("  {} 0.000000 1.000000 2.000000\n".format(e)
                                              for e in els))
        (d / "cell.inc").write_text("ABC 18.2000 18.2000 18.2000\n")
        if out is not None:
            (d / "label.out").write_text(out)
        return x.read_label(d)

    def test_ok_and_units(self):
        lab, reasons = self.frame(fake_out(HFSI))
        self.assertEqual(reasons, [])
        self.assertEqual(lab["els"], HFSI)
        self.assertEqual(lab["pos"][1], ["0.000000", "1.000000", "2.000000"])
        self.assertEqual(lab["cell"], ["18.2000"] * 3)
        self.assertAlmostEqual(lab["energy"], -2839.251611940788735 * x.HA_EV, places=6)
        self.assertAlmostEqual(lab["forces"][2][0], 0.003 * x.F_EV_A, places=10)
        self.assertEqual(lab["outer_scf_iter"], 5)
        self.assertEqual(lab["mulliken"], [0.01, 0.02, 0.03, 0.04])
        self.assertEqual(lab["hirshfeld"], [-0.1, -0.2, -0.3, -0.4])
        self.assertAlmostEqual(lab["dipole"][0], MU[0] * x.DEBYE_EA, places=8)
        self.assertAlmostEqual(lab["dipole_quantum"][2], QUANTUM * x.DEBYE_EA, places=8)
        self.assertEqual(lab["wall_s"], 2206.760)

    def test_stress_sign_and_voigt(self):
        # CP2K prints P = +tr/3 = +1.7667 GPa (compression); ASE stress is its negative
        lab, _ = self.frame(fake_out(HFSI))
        s = lab["stress"]
        self.assertAlmostEqual(s[0], -1.5 * x.GPA_EV_A3, places=12)
        self.assertAlmostEqual(s[2], -2.1 * x.GPA_EV_A3, places=12)
        self.assertAlmostEqual(s[3], 0.4 * x.GPA_EV_A3, places=12)    # yz
        self.assertAlmostEqual(s[4], -0.4 * x.GPA_EV_A3, places=12)   # xz
        self.assertAlmostEqual(s[5], 0.2 * x.GPA_EV_A3, places=12)    # xy
        self.assertLess(sum(s[:3]) / 3.0, 0.0)
        self.assertEqual(lab["stress_asym_GPa"], 0.0)

    def test_asymmetric_stress_is_symmetrised_and_recorded(self):
        st = [[1.0, 0.2, 0.0], [0.4, 1.0, 0.0], [0.0, 0.0, 1.0]]
        lab, _ = self.frame(fake_out(HFSI, stress=st))
        self.assertAlmostEqual(lab["stress"][5], -0.3 * x.GPA_EV_A3, places=12)
        self.assertAlmostEqual(lab["stress_asym_GPa"], 0.2, places=12)

    def test_na_elements(self):
        lab, reasons = self.frame(fake_out(NAFSI), NAFSI)
        self.assertEqual(reasons, [])
        self.assertEqual(lab["els"], NAFSI)

    def test_failed(self):
        cases = [
            (None, ["no label.out"]),
            (fake_out(HFSI, ended=False), ["not ended"]),
            (fake_out(HFSI, ended=False, scf_ok=False),
             ["not ended", "SCF not converged", "0 'outer SCF loop converged' lines"]),
            (fake_out(HFSI, outer=None), ["0 'outer SCF loop converged' lines"]),
            (fake_out(HFSI, repeats=2), ["2 'outer SCF loop converged' lines"]),
            (fake_out(HFSI, mull_els=["N", "C", "H", "O"]),
             ["Mulliken atoms differ from coords.inc"]),
            (fake_out(HFSI, hirsh_n=3), ["3 Hirshfeld charges for 4 atoms"]),
            (fake_out(HFSI, quantum=False), ["no Berry-phase cell quantum"]),
        ]
        for out, want in cases:
            lab, reasons = self.frame(out)
            self.assertIsNone(lab)
            self.assertEqual(reasons, want)

    def test_force_atoms_differ(self):
        lab, reasons = self.frame(fake_out(["N", "C", "H", "O"]))
        self.assertIsNone(lab)
        self.assertIn("force atoms differ from coords.inc", reasons)

    def test_two_energy_blocks(self):
        out = fake_out(HFSI).replace(
            " ATOMIC FORCES in [a.u.]",
            " ENERGY| Total FORCE_EVAL ( QS ) energy [a.u.]:   -1.0\n ATOMIC FORCES in [a.u.]")
        lab, reasons = self.frame(out)
        self.assertEqual(reasons, ["2 energy blocks"])

    def test_bad_coords_and_cell_refuse(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        d = Path(tmp.name)
        (d / "coords.inc").write_text("  N 0.0 1.0\n")
        with self.assertRaises(SystemExit):
            x.read_coords(d / "coords.inc")
        (d / "cell.inc").write_text("A 18.2 0 0\nB 0 18.2 0\nC 0 0 18.2\n")
        with self.assertRaises(SystemExit):
            x.read_cell(d / "cell.inc")


class TestCollect(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.fake = FakeRuns(Path(self.tmp.name) / "runs")

    def test_counts_and_failed(self):
        res = x.collect(self.fake.write())
        self.assertEqual(len(res["ok"]), 5)
        self.assertEqual(res["dropped"], 2)
        self.assertEqual(sorted(f["frame"] for f in res["failed"]),
                         ["na-1-1/s005585", "na-1-1/s063802"])
        self.assertEqual([f["reasons"] for f in res["failed"] if f["set"] == "test"],
                         [["no label.out"]])
        reused = [f for f in res["ok"] if f["reused"]]
        self.assertEqual([f["frame"] for f in reused], ["seed-1-4/s000100"])
        text = x.summary(res)
        self.assertIn("seed-1-4: pool 2/2, transfer 1/1, test 1/1 ok", text)
        self.assertIn("na-1-1: pool 1/2, test 0/1 ok", text)
        self.assertIn("total: ok 5, failed 2, dropped by the filter 2", text)
        self.assertIn("na-1-1/s005585 (pool): not ended; SCF not converged", text)

    def test_input_checksum_refuses(self):
        runs = self.fake.write()
        (runs / "seed-1-4" / "s000200" / "label.inp").write_text("edited\n")
        with self.assertRaises(SystemExit) as cm:
            x.collect(runs)
        self.assertIn("label.inp differs", str(cm.exception))

    def test_reused_checksum_refuses(self):
        runs = self.fake.write()
        p = runs / "seed-1-4" / "s000100" / "label.out"
        p.write_text(p.read_text() + "\n")
        with self.assertRaises(SystemExit) as cm:
            x.collect(runs)
        self.assertIn("reused label.out differs", str(cm.exception))

    def test_frame_count_refuses(self):
        runs = self.fake.write()
        (runs / "RUN_INFO.json").write_text(json.dumps({"to_run": 4, "reused": 1}))
        with self.assertRaises(SystemExit) as cm:
            x.collect(runs)
        self.assertIn("frame dirs", str(cm.exception))

    def test_unknown_set_refuses(self):
        self.fake.spec["na-1-1"]["frames"][0] = (5001, "valid", fake_out(NAFSI), False)
        with self.assertRaises(SystemExit):
            x.collect(self.fake.write())


class TestRelabel(unittest.TestCase):
    """--relabel: check frame seed-1-4/s000200; relabel na-1-1/ s005001 (wrong state,
    replaced), s005585 (stalled, recovered), s063802 (far from the median, dropped)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.runs = FakeRuns(Path(self.tmp.name) / "runs").write()
        self.cg = Path(self.tmp.name) / "cg"
        self.outs = {"seed-1-4/s000200": fake_out(HFSI, energy=-2839.2),
                     "na-1-1/s005001": fake_out(NAFSI, energy=-2839.5, outer=13),
                     "na-1-1/s005585": fake_out(NAFSI, energy=-2839.51, outer=14),
                     "na-1-1/s063802": fake_out(NAFSI, energy=-2838.0)}

    def write(self, source_runs=None):
        frames = {}
        for d, out in self.outs.items():
            src, fdir = self.runs / d, self.cg / d
            fdir.mkdir(parents=True)
            (fdir / "label.inp").write_text("CG input\n")
            for name in ("coords.inc", "cell.inc"):
                (fdir / name).write_text((src / name).read_text())
            if out is not None:
                (fdir / "label.out").write_text(out)
            old = src / "label.out"
            frames[d] = {"role": "check" if d.startswith("seed") else "relabel",
                         "reason": "test", "coords_sha256": x.sha256(src / "coords.inc"),
                         "original_label_sha256": x.sha256(old) if old.exists() else None}
        ref = {"median_eV": -2839.5 * x.HA_EV, "mad_eV": 1.0}
        (self.cg / "RUN_INFO.json").write_text(json.dumps({
            "source_runs": str(source_runs or self.runs), "label_input": "cg.inp",
            "label_input_sha256": sha("CG input\n"), "frames": frames,
            "references": {"seed-1-4": ref, "na-1-1": ref}}))

    def collect(self):
        with quiet():
            return x.collect(self.runs, self.cg)

    def test_accepted_and_dropped(self):
        self.write()
        res = self.collect()
        ok = {f["frame"]: f for f in res["ok"]}
        self.assertEqual(len(ok), 6)
        for d, e in (("na-1-1/s005001", -2839.5), ("na-1-1/s005585", -2839.51)):
            self.assertAlmostEqual(ok[d]["energy"], e * x.HA_EV, places=6)
            self.assertEqual(ok[d]["label_sha256"], sha(self.outs[d]))
        self.assertEqual(ok["na-1-1/s005585"]["set"], "pool")
        self.assertEqual([(f["frame"], f["reasons"]) for f in res["failed"]],
                         [("na-1-1/s063802", ["dropped by the CG relabel rule"])])
        self.assertIn("relabelled frames: 2 accepted, 1 dropped", x.summary(res))

    def test_method_check_fails_drops_all(self):
        self.outs["seed-1-4/s000200"] = fake_out(HFSI, energy=-2839.3)
        self.write()
        res = self.collect()
        self.assertEqual(sorted(f["frame"] for f in res["failed"]),
                         ["na-1-1/s005001", "na-1-1/s005585", "na-1-1/s063802"])
        self.assertEqual(len(res["ok"]), 4)   # the check frame keeps its first label

    def test_refusals(self):
        self.write(source_runs=self.runs / "other")
        with self.assertRaises(SystemExit) as cm:
            self.collect()
        self.assertIn("relabels", str(cm.exception))

    def test_unfinished_refuses(self):
        self.outs["na-1-1/s005585"] = None
        self.write()
        with self.assertRaises(SystemExit) as cm:
            self.collect()
        self.assertIn("has not finished", str(cm.exception))

    def test_other_cell_refuses(self):
        self.write()
        (self.cg / "na-1-1/s005001/cell.inc").write_text("ABC 18.3 18.3 18.3\n")
        with self.assertRaises(SystemExit) as cm:
            self.collect()
        self.assertIn("cell.inc of the relabel differs", str(cm.exception))

    def test_manifest(self):
        self.write()
        git = x.git
        self.addCleanup(setattr, x, "git", git)
        x.git = lambda *a: "" if a[0] == "status" else "abc123"
        out = Path(self.tmp.name) / "out"
        first = x.sha256(self.runs / "na-1-1/s005001/label.out")
        with quiet():
            x.main(["--out", str(out), "--runs", str(self.runs), "--relabel", str(self.cg)])
        rel = json.loads((out / "MANIFEST.json").read_text())["relabel"]
        self.assertEqual({d: f["accepted"] for d, f in rel["frames"].items()},
                         {"na-1-1/s005001": True, "na-1-1/s005585": True,
                          "na-1-1/s063802": False})
        self.assertEqual(rel["frames"]["na-1-1/s005001"]["first_label_sha256"], first)
        self.assertEqual(len(read_extxyz((out / "na-1-1.pool.extxyz").read_text())), 2)


class TestWrite(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.runs = FakeRuns(Path(self.tmp.name) / "runs").write()
        self.out = Path(self.tmp.name) / "out"
        self.git = x.git
        self.addCleanup(setattr, x, "git", self.git)

    def fake_git(self, dirty=False):
        x.git = lambda *a: ("M src/x.py" if dirty else "") if a[0] == "status" else "abc123"

    def test_check_writes_nothing(self):
        self.fake_git(dirty=True)
        with quiet() as s:
            x.main(["--check", "--runs", str(self.runs)])
        self.assertIn("failed frames: 2", s.getvalue())
        self.assertFalse(self.out.exists())

    def test_out_refusals(self):
        self.fake_git(dirty=True)
        with self.assertRaises(SystemExit):
            x.main(["--out", str(self.out), "--runs", str(self.runs)])
        self.fake_git()
        self.out.mkdir()
        with self.assertRaises(SystemExit):
            x.main(["--out", str(self.out), "--runs", str(self.runs)])

    def test_out(self):
        self.fake_git()
        with quiet():
            x.main(["--out", str(self.out), "--runs", str(self.runs)])
        names = sorted(p.name for p in self.out.iterdir())
        self.assertEqual(names, ["MANIFEST.json", "na-1-1.pool.extxyz",
                                 "seed-1-4.pool.extxyz", "seed-1-4.test.extxyz",
                                 "seed-1-4.transfer.extxyz"])
        man = json.loads((self.out / "MANIFEST.json").read_text())
        self.assertEqual(man["commit"], "abc123")
        self.assertEqual(man["files"]["seed-1-4.pool.extxyz"]["frames"], 2)
        self.assertEqual(man["files"]["seed-1-4.pool.extxyz"]["sha256"],
                         x.sha256(self.out / "seed-1-4.pool.extxyz"))
        self.assertEqual(len(man["frames"]), 5)
        self.assertEqual(len(man["failed"]), 2)
        self.assertEqual(man["dropped_by_filter"], 2)
        frames = read_extxyz((self.out / "seed-1-4.pool.extxyz").read_text())
        self.assertEqual([h["step"] for _, h, _ in frames], ["100", "200"])
        n, head, rows = frames[0]
        self.assertEqual(n, 4)
        self.assertEqual(head["Lattice"], "18.2000 0.0 0.0 0.0 18.2000 0.0 0.0 0.0 18.2000")
        self.assertEqual(head["Properties"], x.PROPERTIES)
        self.assertEqual(head["config_type"], "seed-1-4")
        self.assertEqual(head["set"], "pool")
        self.assertEqual(head["composition"], "HFSI:DMIm 1:4")
        self.assertEqual(head["frame"], "seed-1-4/s000100")
        self.assertEqual(head["pbc"], "T T T")
        self.assertAlmostEqual(float(head["REF_energy"]), -2839.3 * x.HA_EV, places=6)
        st = [float(v) for v in head["REF_stress"].split()]
        self.assertAlmostEqual(st[0], -1.5 * x.GPA_EV_A3, places=10)
        self.assertEqual(len(head["REF_dipole"].split()), 3)
        self.assertEqual(rows[2][:4], ["H", "2.000000", "2.000000", "3.500000"])
        self.assertAlmostEqual(float(rows[2][4]), 0.003 * x.F_EV_A, places=7)
        self.assertEqual([len(r) for r in rows], [9] * 4)
        self.assertEqual(rows[3][7:], ["-0.400000", "0.040000"])

    def test_ase_reads_it(self):
        try:
            import ase.io
        except ImportError:
            self.skipTest("ase not installed (stdlib run)")
        self.fake_git()
        with quiet():
            x.main(["--out", str(self.out), "--runs", str(self.runs)])
        atoms = ase.io.read(str(self.out / "seed-1-4.pool.extxyz"), index=":")
        self.assertEqual(len(atoms), 2)
        a = atoms[0]
        self.assertEqual(a.get_chemical_symbols(), HFSI)
        self.assertTrue(all(a.pbc))
        self.assertAlmostEqual(a.cell[1][1], 18.2)
        self.assertAlmostEqual(a.info["REF_energy"], -2839.3 * x.HA_EV, places=6)
        self.assertEqual(len(a.info["REF_stress"]), 6)
        self.assertEqual(a.arrays["REF_forces"].shape, (4, 3))
        self.assertAlmostEqual(a.arrays["mulliken_charges"][3], 0.04)
        self.assertEqual(a.info["config_type"], "seed-1-4")


if __name__ == "__main__":
    unittest.main()
