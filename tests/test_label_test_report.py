"""Tests for src/label_test_report.py (synthetic CP2K outputs in the real format)."""
import contextlib
import copy
import io
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import label_test_report as r  # noqa: E402
import prep_label_test as prep  # noqa: E402

DOC = (ROOT / "docs" / "phase0a-label-settings.md").read_text()
FLAT = " ".join(DOC.split())  # line breaks of the doc ignored
EV = 1.0 / r.F_AU  # hartree/bohr per meV/A

HFSI = ["N", "C", "H", "H"]          # 1-based: N3 = 1, acidic H = 4
NAFSI = ["N", "C", "Na", "O"]        # 1-based: N3 = 1, Na = 3, first shell = 4
WALL = {"S0": 50.0, "S1": 60.0, "S2": 80.0, "S3": 200.0, "S4": 300.0, "R": 400.0,
        "S0-numstress": 130.0, "S0-d3na": 50.0, "Rp": 500.0}
ADR = (ROOT / "docs" / "decisions" /
       "0107-stress-out-of-label-rule-nvt-at-experimental-density.md")
STRESS = [[-1.6, -0.27, -0.10], [-0.27, -1.6, 0.06], [-0.10, 0.06, -2.2]]


def fake_out(els, forces, energy, stress, kind="Analytical", hirsh=None, mu=(29.2, 21.6, 20.3),
             quantum=87.4, wall=83.0, ended=True, scf_ok=True, repeats=1):
    hirsh = hirsh or [0.1] * len(els)
    L = [" GLOBAL| Total number of message passing processes                           112", ""]
    for _ in range(repeats):
        L.append("  *** SCF run converged in    11 steps ***" if scf_ok
                 else "  *** SCF run NOT converged ***")
        L += ["", " !------!", "                           Hirshfeld Charges", "",
              "  #Atom  Element  Kind  Ref Charge     Population                    Net charge"]
        for i, (e, q) in enumerate(zip(els, hirsh), 1):
            L.append("{:7d} {:>7s} {:6d} {:11.3f} {:14.3f} {:>28.3f}".format(i, e, 1, 1.0,
                                                                            1.0 - q, q))
        L += ["", "  Total Charge                                                            0.001",
              " !------!", "", " ELECTRIC/MAGNETIC MOMENTS",
              "  Dipole vectors are based on the periodic (Berry phase) operator.",
              "  They are defined modulo integer multiples of the cell matrix [Debye].",
              "  [X] [ {:14.8f} {:14.8f} {:14.8f} ] [i]".format(quantum, 0.0, 0.0),
              "  [Y]=[ {:14.8f} {:14.8f} {:14.8f} ]*[j]".format(0.0, quantum, 0.0),
              "  [Z] [ {:14.8f} {:14.8f} {:14.8f} ] [k]".format(0.0, 0.0, quantum),
              "  Dipole moment [Debye]",
              "    X= {:14.7E} Y= {:14.7E} Z= {:14.7E}  Total= {:14.7f}".format(*mu, 1.0), "",
              " ENERGY| Total FORCE_EVAL ( QS ) energy [a.u.]:            {:.15f}".format(
                  energy)]
    L += ["", " ATOMIC FORCES in [a.u.]", "",
          " # Atom   Kind   Element          X              Y              Z"]
    for i, (e, f) in enumerate(zip(els, forces), 1):
        L.append("{:7d} {:6d} {:>6s} {:20.8f} {:14.8f} {:14.8f}".format(i, 1, e, *f))
    L += [" SUM OF ATOMIC FORCES           0.00008548    -0.00708368     0.00657209     0.00966324",
          "", " STRESS| {} stress tensor [GPa]".format(kind),
          " STRESS|                        x                   y                   z"]
    for a, row in zip("xyz", stress):
        L.append(" STRESS|      {}  {:20.11E}{:20.11E}{:20.11E}".format(a, *row))
    L += [" STRESS| 1/3 Trace                                            -1.83022115031E+00",
          "", " STRESS| Eigenvectors and eigenvalues of the {} stress tensor [GPa]".format(
              kind.lower()),
          " STRESS|                        1                   2                   3", "",
          " *** WARNING in dbcsr_mm.F:291 :: Using a non-square number of MPI ranks ***", "",
          " SUBROUTINE                       CALLS  ASD         SELF TIME        TOTAL TIME",
          "                                MAXIMUM       AVERAGE  MAXIMUM  AVERAGE  MAXIMUM",
          " CP2K                                 1  1.0    0.019    0.030 {:8.3f} {:8.3f}".format(
              wall - 0.5, wall)]
    if ended:
        L.append("  **** **** ******  **  PROGRAM ENDED AT                 2026-12-16 09:04:19.870")
    return "\n".join(L) + "\n"


def base_forces(n, frame):
    k = int(frame[1:])
    return [[0.001 * (i + 1) * k, -0.002 * k, 0.0005 * i] for i in range(n)]


class FakeRuns(object):
    """Eight frames, every setting identical to R unless a test perturbs it."""

    def __init__(self, layout="112 MPI x 2 threads", rp=False, rp_layout="64 MPI x 2 threads"):
        self.layout, self.rp, self.rp_layout = layout, rp, rp_layout
        self.spec = {}
        for f in r.FRAMES:
            els = NAFSI if f == "F8" else HFSI
            order = prep.run_order(f)
            self.spec[f] = {"els": els, "order": order, "runs": {}}
            for s in order:
                self.spec[f]["runs"][s] = {
                    "forces": base_forces(len(els), f), "energy": -10.0 - 0.1 * int(f[1:]),
                    "stress": copy.deepcopy(STRESS), "hirsh": [0.1] * len(els),
                    "mu": [29.2, 21.6, 20.3], "wall": WALL[s], "ended": True, "scf_ok": True}
            self.spec[f]["runs"]["Rp"] = copy.deepcopy(self.spec[f]["runs"]["R"])
            self.spec[f]["runs"]["Rp"]["wall"] = WALL["Rp"]

    def run(self, f, s):
        return self.spec[f]["runs"][s]

    def write(self, base):
        for f, sp in self.spec.items():
            d = Path(base) / f
            d.mkdir(parents=True)
            els = sp["els"]
            (d / "coords.inc").write_text("".join(
                "  {:<2s} {:16.6f} {:16.6f} {:16.6f}\n".format(e, 0.0, 0.0, float(i))
                for i, e in enumerate(els)))
            (d / "cell.inc").write_text("ABC 18.2000 18.2000 18.2000\n")
            (d / "job.sh").write_text("#!/bin/bash\n")
            (d / "slurm-1.out").write_text("Job 1 on n12: {}; date\n".format(self.layout))
            runs = {}
            for s in sp["order"]:
                (d / "{}.inp".format(s)).write_text("input {} {}\n".format(f, s))
                basis, cut, rel, stress, d3 = prep.run_spec(s)
                runs[s] = {"basis": basis, "cutoff_Ry": cut, "rel_cutoff_Ry": rel,
                           "stress": stress, "d3_on_na": d3}
                x = sp["runs"][s]
                kind = "Numerical" if stress == "DIAGONAL_NUMERICAL" else "Analytical"
                (d / "{}.out".format(s)).write_text(fake_out(
                    els, x["forces"], x["energy"], x["stress"], kind, x["hirsh"], x["mu"],
                    wall=x["wall"], ended=x["ended"], scf_ok=x["scf_ok"],
                    repeats=8 if kind == "Numerical" else 1))
            files = ["coords.inc", "cell.inc", "job.sh"] + ["{}.inp".format(s)
                                                             for s in sp["order"]]
            sub = {"acidic_H": [4] if f != "F8" else [], "N3": [1]}
            if f == "F8":
                sub.update({"Na": [3], "Na_first_shell_O_N": [4]})
            info = {"frame": f, "layout": "112 MPI x 2 threads", "n_atoms": len(els),
                    "runs": runs, "run_order": sp["order"], "atoms_1based": sub,
                    "inputs_sha256": {n: r.sha256(d / n) for n in files}}
            (d / "RUN_INFO.json").write_text(json.dumps(info))
            if self.rp:
                self.write_rp(d, f, els)

    def write_rp(self, d, f, els):
        x = self.spec[f]["runs"]["Rp"]
        (d / "Rp.inp").write_text("input {} Rp\n".format(f))
        (d / "job-Rp.sh").write_text("#!/bin/bash\n")
        (d / "Rp-slurm-2.out").write_text("Job 2 on n09: {}; date\n".format(self.rp_layout))
        (d / "Rp.out").write_text(fake_out(els, x["forces"], x["energy"], x["stress"],
                                           "Analytical", x["hirsh"], x["mu"], wall=x["wall"],
                                           ended=x["ended"], scf_ok=x["scf_ok"]))
        rp = {"frame": f, "layout": "64 MPI x 2 threads",
              "runs": {"Rp": {"basis": "TZV2P-MOLOPT-GTH", "cutoff_Ry": 800,
                              "rel_cutoff_Ry": 60, "stress": "ANALYTICAL", "d3_on_na": False}},
              "frame_run_info_sha256": r.sha256(d / "RUN_INFO.json"),
              "inputs_sha256": {n: r.sha256(d / n) for n in
                                ("coords.inc", "cell.inc", "Rp.inp", "job-Rp.sh")}}
        (d / "RUN_INFO-Rp.json").write_text(json.dumps(rp))


def analyse(fake, ref="R"):
    with tempfile.TemporaryDirectory() as tmp:
        fake.write(tmp)
        frames = {n: r.load_frame(Path(tmp) / n, ref == "Rp") for n in r.FRAMES}
        return r.analyse(frames, ref)


def shift_forces(run, atom, mev):
    run["forces"][atom][0] += mev * EV


class ParseTest(unittest.TestCase):
    def test_round_trip(self):
        frc = [[0.00133867, 0.01282070, -0.01555996], [0.02558662, -0.01726516, -0.00299185]]
        text = fake_out(["N", "H"], frc, -2837.364685323458161, STRESS, hirsh=[-0.224, 0.164],
                        mu=(29.24413, 21.61467, 20.33140), wall=83.007)
        p = r.parse_output(text)
        self.assertTrue(p["ended"])
        self.assertFalse(p["scf_failed"])
        self.assertEqual(p["energy"], [-2837.364685323458161])
        self.assertEqual(p["forces"], [(["N", "H"], [tuple(x) for x in frc])])
        self.assertEqual(list(p["stress"]), ["Analytical"])
        for a, b in zip(p["stress"]["Analytical"][0], STRESS):
            for x, y in zip(a, b):
                self.assertAlmostEqual(x, y, places=10)
        self.assertEqual(p["hirshfeld"], [[-0.224, 0.164]])
        self.assertAlmostEqual(p["dipole"][0]["mu"][0], 29.24413, places=5)
        self.assertEqual(p["dipole"][0]["quantum"], [87.4, 87.4, 87.4])
        self.assertEqual(p["wall_s"], 83.007)
        self.assertEqual(len(p["warnings"]), 1)

    def test_eigen_block_is_not_a_tensor(self):
        p = r.parse_output(fake_out(["N"], [[0, 0, 0]], -1.0, STRESS))
        self.assertEqual(len(p["stress"]["Analytical"]), 1)

    def test_numerical_stress_with_repeated_blocks(self):
        p = r.parse_output(fake_out(["N"], [[0, 0, 0]], -1.0, STRESS, kind="Numerical",
                                    repeats=8))
        self.assertEqual(len(p["energy"]), 8)
        self.assertEqual(list(p["stress"]), ["Numerical"])

    def test_refusals(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "S0.out"
            path.write_text(fake_out(["N"], [[0, 0, 0]], -1.0, STRESS, ended=False))
            with self.assertRaisesRegex(r.ReportError, "not ended"):
                r.standard_run(path)
            path.write_text(fake_out(["N"], [[0, 0, 0]], -1.0, STRESS, scf_ok=False))
            with self.assertRaisesRegex(r.ReportError, "SCF"):
                r.standard_run(path)
            path.write_text(fake_out(["N"], [[0, 0, 0]], -1.0, STRESS, repeats=2))
            with self.assertRaisesRegex(r.ReportError, "2 energy blocks"):
                r.standard_run(path)
            with self.assertRaisesRegex(r.ReportError, "missing"):
                r.standard_run(Path(tmp) / "S9.out")


class MetricTest(unittest.TestCase):
    def test_units(self):
        self.assertAlmostEqual(r.F_AU, 51422.0675, places=3)
        self.assertAlmostEqual(r.E_AU, 27211.386, places=3)

    def test_rmse(self):
        fa = [[0.0, 0.0, 0.0]] * 4
        fb = [[0.001, 0.0, 0.0]] + [[0.0, 0.0, 0.0]] * 3
        self.assertAlmostEqual(r.rmse(fa, fb), (1e-6 / 12) ** 0.5 * r.F_AU)
        self.assertAlmostEqual(r.rmse(fa, fb, [0]), (1e-6 / 3) ** 0.5 * r.F_AU)
        self.assertEqual(r.rmse(fa, fb, [1, 2]), 0.0)
        self.assertAlmostEqual(r.max_abs_df(fa, fb), 0.001 * r.F_AU)

    def test_pressure_sign_is_cp2k(self):
        self.assertAlmostEqual(r.pressure(STRESS), (-1.6 - 1.6 - 2.2) / 3)

    def test_dipole_modulo_quantum(self):
        a = {"mu": [1.0, 2.0, 3.0], "quantum": [87.4, 87.4, 87.4]}
        b = {"mu": [1.0 + 87.4, 2.0 - 2 * 87.4, 3.5], "quantum": [87.4, 87.4, 87.4]}
        self.assertAlmostEqual(r.dipole_delta(a, b), 0.5)


class ChooseTest(unittest.TestCase):
    BASIS = {s: prep.SETTINGS[s][0] for s in r.SETTINGS}

    def test_cheapest(self):
        cost = {"S0": 3, "S1": 4, "S2": 5, "S3": 9, "S4": 12, "R": 15}
        self.assertEqual(r.choose(["S1", "S3"], cost, self.BASIS), "S1")

    def test_tie_prefers_dzvp(self):
        cost = {"S0": 3, "S1": 4, "S2": 10.9, "S3": 10.0, "S4": 12, "R": 15}
        self.assertEqual(r.choose(["S2", "S3"], cost, self.BASIS), "S2")
        cost["S2"] = 11.1
        self.assertEqual(r.choose(["S2", "S3"], cost, self.BASIS), "S3")

    def test_none_passing_gives_none(self):
        cost = {"S0": 3, "S1": 4, "S2": 5, "S3": 9, "S4": 12, "R": 15}
        self.assertIsNone(r.choose([], cost, self.BASIS))


class AnalyseTest(unittest.TestCase):
    def test_all_identical(self):
        res = analyse(FakeRuns())
        self.assertEqual(res["passing"], r.CANDIDATES)
        self.assertTrue(res["refcheck"]["pass"])
        self.assertEqual(res["label"], "S0")
        self.assertTrue(res["stress_check"]["pass"])
        self.assertAlmostEqual(res["cost"]["S0"], 50.0 * 224 / 3600)
        self.assertEqual(res["atoms"]["F8"], {"all": 4, "acidic_H": 0, "N3": 1, "Na": 1})

    def test_force_failure_on_one_frame(self):
        fake = FakeRuns()
        shift_forces(fake.run("F2", "S0"), 3, 16.0 * 12 ** 0.5)  # RMSE all 16, subset 22.6
        res = analyse(fake)
        fails = res["rule"]["S0"]["failures"]
        self.assertEqual([f[:2] for f in fails], [("F2", "force RMSE all"),
                                                  ("F2", "force RMSE H+N3")])
        self.assertAlmostEqual(res["rule"]["S0"]["frames"]["F2"]["rmse_all"], 16.0, places=3)
        self.assertEqual(res["label"], "S1")

    def test_subset_only_failure(self):
        fake = FakeRuns()
        shift_forces(fake.run("F4", "S1"), 3, 20.0 * 6 ** 0.5)  # all 14.1, subset 20
        res = analyse(fake)
        self.assertEqual([f[:2] for f in res["rule"]["S1"]["failures"]],
                         [("F4", "force RMSE H+N3")])

    def test_na_forces_not_in_rule(self):
        fake = FakeRuns()
        shift_forces(fake.run("F8", "S0"), 2, 40.0)  # Na only: all 11.5, subset 0, Na 23.1
        res = analyse(fake)
        self.assertTrue(res["rule"]["S0"]["pass"])
        self.assertGreater(res["rule"]["S0"]["frames"]["F8"]["rmse_na"], r.TOL_F)

    def test_energy_offset_cancels_and_pair_failure(self):
        fake = FakeRuns()
        for f in r.FRAMES:
            fake.run(f, "S2")["energy"] += 0.5            # per-element offset: cancels
        res = analyse(fake)
        self.assertTrue(res["rule"]["S2"]["pass"])
        fake.run("F7", "S2")["energy"] += 1.1 * 4 / r.E_AU   # 1.1 meV/atom on F7 only
        res = analyse(fake)
        fails = res["rule"]["S2"]["failures"]
        self.assertEqual(sorted(f[0] for f in fails), ["F3-F7", "F4-F7"])
        self.assertAlmostEqual(res["rule"]["S2"]["pairs"]["F3-F7"], -1.1, places=6)

    def test_stress_reported_outside_the_verdict(self):   # ADR-0107
        self.assertFalse(r.STRESS_IN_RULE)
        fake = FakeRuns()
        fake.run("F5", "S1")["stress"][0][1] += 0.06
        fake.run("F6", "S1")["stress"][2][2] += 0.18     # dP 0.06
        fake.run("F1", "S2")["stress"][1][1] += 0.12     # dP 0.04, diagonal only
        res = analyse(fake)
        self.assertTrue(res["rule"]["S1"]["pass"])
        self.assertAlmostEqual(res["rule"]["S1"]["frames"]["F5"]["doff_max"], 0.06)
        self.assertAlmostEqual(res["rule"]["S1"]["frames"]["F6"]["dP"], 0.06)
        self.assertAlmostEqual(res["rule"]["S2"]["frames"]["F1"]["ddiag_max"], 0.12)
        self.assertEqual(res["label"], "S0")

    def test_stress_in_rule_when_switched_on(self):   # the rule of the first report
        fake = FakeRuns()
        fake.run("F5", "S1")["stress"][0][1] += 0.06
        fake.run("F6", "S1")["stress"][2][2] += 0.18
        r.STRESS_IN_RULE = True
        try:
            res = analyse(fake)
        finally:
            r.STRESS_IN_RULE = False
        self.assertEqual([f[:2] for f in res["rule"]["S1"]["failures"]],
                         [("F5", "max |dsigma_ij|"), ("F6", "|dP|")])

    def test_reference_check_failure_blocks_the_choice(self):
        fake = FakeRuns()
        shift_forces(fake.run("F5", "S3"), 3, 16.0 * 12 ** 0.5)
        res = analyse(fake)
        self.assertFalse(res["refcheck"]["pass"])
        self.assertIsNone(res["label"])
        self.assertIn("R'", res["verdict"])

    def test_stress_check(self):
        fake = FakeRuns()
        fake.run("F3", "S0-numstress")["stress"] = [[-1.6 + 0.02, 0, 0], [0, -1.6, 0],
                                                    [0, 0, -2.2]]
        res = analyse(fake)
        self.assertFalse(res["stress_check"]["pass"])
        self.assertAlmostEqual(res["stress_check"]["dsigma_ii"][0], 0.02)
        self.assertEqual(res["label"], "S0")

    def test_d3_on_na(self):
        fake = FakeRuns()
        shift_forces(fake.run("F8", "S0-d3na"), 2, 30.0)
        res = analyse(fake)
        self.assertAlmostEqual(res["d3_on_na"]["rmse_na"], 30.0 / 3 ** 0.5, places=3)  # 8-decimal a.u.
        self.assertEqual(res["d3_on_na"]["rmse_shell"], 0.0)

    def test_render(self):
        fake = FakeRuns()
        shift_forces(fake.run("F2", "S0"), 3, 16.0 * 12 ** 0.5)
        text = r.render(analyse(fake), "abc", True)
        self.assertIn("Verdict: label input: S1 (DZVP-MOLOPT-SR-GTH 450/60)", text)
        self.assertIn("F2 force RMSE all: 16.000 > 15.0", text)
        self.assertIn("Stress check (F3 at S0", text)
        self.assertRegex(text, r"\nF2 +16\.00\*")


class RefPrimeTest(unittest.TestCase):
    def test_identical(self):
        res = analyse(FakeRuns(rp=True), "Rp")
        self.assertEqual(res["candidates"], r.CANDIDATES + ["R"])
        self.assertEqual(res["label"], "S0")
        self.assertAlmostEqual(res["cost"]["Rp"], 500.0 * 128 / 3600)
        self.assertAlmostEqual(res["cost"]["R"], 400.0 * 224 / 3600)
        self.assertEqual(res["layouts"]["Rp"], ["64 MPI x 2 threads"])

    def test_only_R_passes(self):
        fake = FakeRuns(rp=True)
        for s in r.CANDIDATES:
            shift_forces(fake.run("F1", s), 3, 16.0 * 12 ** 0.5)
        res = analyse(fake, "Rp")
        self.assertEqual(res["passing"], ["R"])
        self.assertEqual(res["label"], "R")

    def test_none_passes_gives_ref_prime(self):
        fake = FakeRuns(rp=True)
        for s in r.CANDIDATES + ["R"]:
            shift_forces(fake.run("F6", s), 3, 16.0 * 12 ** 0.5)
        res = analyse(fake, "Rp")
        self.assertEqual(res["label"], "Rp")
        self.assertIn("(no candidate passes)", res["verdict"])

    def test_reference_check_does_not_block(self):
        fake = FakeRuns(rp=True)
        shift_forces(fake.run("F5", "S3"), 3, 16.0 * 12 ** 0.5)
        res = analyse(fake, "Rp")
        self.assertFalse(res["refcheck"]["pass"])
        self.assertEqual(res["label"], "S0")

    def test_r_mode_ignores_ref_prime(self):
        fake = FakeRuns(rp=True)
        fake.run("F2", "Rp")["ended"] = False
        self.assertEqual(analyse(fake)["label"], "S0")

    def test_refusals(self):
        with tempfile.TemporaryDirectory() as tmp:
            FakeRuns().write(tmp)
            with self.assertRaisesRegex(r.ReportError, "RUN_INFO-Rp.json: missing"):
                r.load_frame(Path(tmp) / "F1", True)
        with tempfile.TemporaryDirectory() as tmp:
            FakeRuns(rp=True, rp_layout="112 MPI x 2 threads").write(tmp)
            with self.assertRaisesRegex(r.ReportError, "RUN_INFO-Rp.json says 64 MPI x 2"):
                r.load_frame(Path(tmp) / "F1", True)

    def test_render(self):
        text = r.render(analyse(FakeRuns(rp=True), "Rp"), "abc", True)
        self.assertIn("reference Rp", text)
        self.assertIn("  Rp  TZV2P-MOLOPT-GTH 800/60  (64 MPI x 2 threads)", text)
        self.assertIn("[reported; the R' round has no further points]", text)
        self.assertIn("dP and dsigma_ij reported, outside the verdict", text)


class LoadRefusalTest(unittest.TestCase):
    def test_checksum(self):
        with tempfile.TemporaryDirectory() as tmp:
            FakeRuns().write(tmp)
            (Path(tmp) / "F3" / "S2.inp").write_text("changed\n")
            with self.assertRaisesRegex(r.ReportError, "checksum"):
                r.load_frame(Path(tmp) / "F3")

    def test_layout_of_the_log(self):
        with tempfile.TemporaryDirectory() as tmp:
            FakeRuns(layout="64 MPI x 2 threads").write(tmp)
            with self.assertRaisesRegex(r.ReportError, "ran at 64 MPI x 2"):
                r.load_frame(Path(tmp) / "F1")

    def test_unfinished_run(self):
        fake = FakeRuns()
        fake.run("F6", "R")["ended"] = False
        with tempfile.TemporaryDirectory() as tmp:
            fake.write(tmp)
            with self.assertRaisesRegex(r.ReportError, "not ended"):
                r.load_frame(Path(tmp) / "F6")

    def test_main_refuses(self):
        fake = FakeRuns()
        fake.run("F1", "S3")["scf_ok"] = False
        with tempfile.TemporaryDirectory() as tmp:
            fake.write(tmp)
            with contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaisesRegex(SystemExit, "SCF did not converge"):
                    r.main(["--runs", tmp])


class DocTest(unittest.TestCase):
    def test_tolerances_match_doc(self):
        self.assertIn("force RMSE ≤ {:g} meV/Å".format(r.TOL_F), FLAT)
        self.assertIn("|ΔΔE| ≤ {:g} meV/atom on every pair".format(r.TOL_E), FLAT)
        self.assertIn("|ΔP| ≤ {0:g} GPa and every |Δσ_ij| ≤ {0:g} GPa".format(r.TOL_S), FLAT)
        self.assertIn("every |Δσ_ii| ≤ {:g} GPa".format(r.TOL_NUM), FLAT)
        self.assertIn("on a cost tie within {:g} %".format(r.TIE * 100), FLAT)

    def test_pairs_and_frames_match_doc(self):
        m = re.search(r"pairs ((?:F\d–F\d, )+F\d–F\d)", FLAT)
        self.assertEqual([tuple(p.split("–")) for p in m.group(1).split(", ")], r.PAIRS)
        self.assertEqual(sorted(prep.FRAMES), r.FRAMES)
        self.assertRegex(DOC, r"mean\s+over F1–F7")
        self.assertEqual(r.COST_FRAMES, r.FRAMES[:7])

    def test_adr_0107(self):
        adr = " ".join(ADR.read_text().split())
        self.assertIn("decides on forces (all atoms; transferable H + N3; 15 meV/Å) and ΔΔE "
                      "(1 meV/atom) only", adr)
        self.assertIn("- Status: Accepted", adr)
        self.assertFalse(r.STRESS_IN_RULE)

    def test_settings_and_extras_match_prep(self):
        self.assertEqual(sorted(prep.SETTINGS), sorted(r.SETTINGS))
        self.assertEqual(prep.ORDER, r.SETTINGS)
        self.assertEqual(prep.SETTINGS[r.REF], ("TZV2P-MOLOPT-GTH", 600, 60))
        self.assertEqual(r.TIE_BASIS, prep.SETTINGS["S0"][0])
        self.assertEqual(prep.EXTRAS[r.NUMSTRESS[1]][:2], (r.NUMSTRESS[0], r.NUMSTRESS[2]))
        self.assertEqual(prep.EXTRAS[r.NUMSTRESS[1]][2], "DIAGONAL_NUMERICAL")
        self.assertEqual(prep.EXTRAS[r.D3NA[1]][:2], (r.D3NA[0], r.D3NA[2]))
        self.assertTrue(prep.EXTRAS[r.D3NA[1]][3])
        self.assertEqual(r.REF_CHECK, ("S3", "S4"))
        self.assertIn("if S3 vs S4 (TZVP, 450 → 600 Ry) fails the rule", FLAT)


if __name__ == "__main__":
    unittest.main()
