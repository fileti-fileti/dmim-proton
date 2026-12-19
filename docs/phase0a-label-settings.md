# Phase 0a (i) — label settings (basis, cutoff, print keys)

Status: approved. Agent's proposal 2026-12-16; owner, 2026-12-16: "ok, commita e aprova o
doc da fase 0a" (frames, settings, rule, stress check, print keys). D3 on Na: ADR-0106.
Ran 2026-12-16 (jobs 4662–4669; report `results/phase0a-label-settings/`). Rule amended
2026-12-17 after the results were seen (ADR-0107); R′ round ran 2026-12-17 (jobs
4677–4684; report `results/phase0a-label-settings-rp/`, 2026-12-19): label input R.

## Question
Which basis and cutoff does the single-point label input (BLYP-D3, GTH-BLYP; ADR-0102,
ADR-0104) need so that forces, energies and stress differ from a converged reference by
less than the error the MLIP will make, and what does one label cost?
Benchmark: exempt from the reading rule and from `docs/claims.md` (ADR-0017). The rule
below is still fixed before any run, as BRAINSTORM (Phase 0a) asks.

## Why it gates the labels
- Every label uses one input (ADR-0102); a later change means relabelling everything.
- Stress at the AIMD settings looks unusable. The 2026 NaFSI:DMIm reruns at the same
  FORCE_EVAL plus the analytical stress (`~/aveiro/DMim/{11,14,18}/PRODUCTION.out`, running
  average on the last `MD| Pressure` line, read 2026-12-16) give −27.3 kbar (1:1, 20,000
  steps), −16.3 kbar (1:4, 11,386) and −16.8 kbar (1:8, 5,010) at the paper-1 cells.
  [Inf] Mostly Pulay stress of DZVP-MOLOPT-SR at 350/40 Ry; an NPT MLMD trained on it
  would contract. The MLMD density is checked against experiment (BRAINSTORM §8), so the
  stress labels matter.
- Forces at the AIMD settings may be adequate; the test measures by how much they differ.

## Fixed, not tested
- The seed FORCE_EVAL (`inputs/phase0b-seeds/force_eval.inc`): CP2K 2024.1
  (`cp2k/2024.1-gcc-12.2.0-iy4ur5k`), BLYP + D3 (`dftd3.dat`, reference BLYP), GTH-BLYP-qN,
  XC_GRID NN10 smoothing, OT/DIIS with FULL_KINETIC, EPS_DEFAULT 1e-12.
- EPS_SCF 1e-7 (inner and outer) in every test run and every label: the legacy REFTRAJ
  label value (`docs/legacy-data.md`); the AIMD uses 1e-6.
- RUN_TYPE ENERGY_FORCE; ATOMIC guess in every single point (the measured cost is an upper
  bound for labels that restart from a neighbouring frame's wavefunction).
- Na (frame F8 only): DZVP-MOLOPT-SR-GTH with GTH-BLYP-q9 in every setting. `BASIS_MOLOPT`
  of this CP2K has no TZVP- or TZV2P-MOLOPT-GTH for Na (checked 2026-12-16); Na triple-zeta
  sets exist only in `BASIS_MOLOPT_UCL` and `BASIS_MOLOPT_UZH`. D3 is off for every pair
  with Na (`D3_EXCLUDE_KIND`, ADR-0106).

## Settings
| ID | Basis (C, H, N, O, F, S) | CUTOFF / REL_CUTOFF (Ry) | Why |
|---|---|---|---|
| S0 | DZVP-MOLOPT-SR-GTH | 350 / 40 | AIMD and paper 1 |
| S1 | DZVP-MOLOPT-SR-GTH | 450 / 60 | AIMD basis, finer grid |
| S2 | DZVP-MOLOPT-SR-GTH | 600 / 60 | |
| S3 | TZVP-MOLOPT-GTH | 450 / 60 | basis and cutoff of the labels of [8] (BLYP-D3) and [9] (PBE-D3), azole electrolytes |
| S4 | TZVP-MOLOPT-GTH | 600 / 60 | |
| R | TZV2P-MOLOPT-GTH | 600 / 60 | reference |

- Changed from BRAINSTORM (DZVP-SR vs TZV2P × 350/450/600): TZVP at 450 Ry, the published
  choice for these systems, is added; TZV2P serves only as the reference, since TZV2P at
  350/450 Ry is unlikely to be the cheapest setting that passes [Inf].
- Reference check: if S3 vs S4 (TZVP, 450 → 600 Ry) fails the rule below on any frame,
  600 Ry is not taken as converged. One more setting, R′ = TZV2P 800/60 Ry, then runs on
  every frame and becomes the reference, and R joins the candidates. No further points.
  Failed 2026-12-17 (report at `43156fb`): R′ runs on F1–F8 as jobs 4677–4684 (n09,
  64 × 2; inputs by `src/prep_ref_prime.py` at `2dfc713`); its cost is measured at that
  layout and is not comparable with the 112 × 2 runs.

## Frames (fixed before any run)
| ID | Box | Source | Frame |
|---|---|---|---|
| F1, F2 | HFSI:DMIm 1:1, 300 K | seed PROD, job 4618 | steps 3,500 and 7,000 |
| F3, F4 | HFSI:DMIm 1:4, 300 K | seed PROD, job 4619 | steps 3,500 and 7,000 |
| F5, F6 | HFSI:DMIm 1:8, 300 K | seed PROD, job 4620 | steps 3,500 and 7,000 |
| F7 | HFSI:DMIm 1:4, 400 K | PROD, job 4622 | shared proton: among the census frames (steps 10–7,000, every 10), the one with the smallest \|δ\| over the H+ with R_NN ≤ 2.8 Å (definitions of `src/dimer_census.py`) |
| F8 | NaFSI:DMIm 1:4, 300 K | `data/legacy-inputs/paper1-final-frames/1-4.xyz` | paper-1 final frame |

- Training side only: F7 lies in the 400 K training pool (`docs/phase1-dataset.md`). F1–F6
  lie in the same step range; the 300 K split is not fixed yet and must keep them out of
  test. F8 is excluded from any Na test set fixed later.
- Cell: the run's `cell.inc` (paper-1 cells); F8 18.2 Å (`SOURCE.txt`). Frames are read by
  step index (restart duplicates removed, `docs/phase0b-seeds.md`).

## Quantities
Per frame and setting S, against the reference R on the same frame:
- Forces: RMSE of the force-component differences over all atoms (meV/Å), and the same over
  the transferable H plus the N3 atoms; F8 also over Na. Max |ΔF| reported, not in the rule.
- Energy: for two frames of one box, ΔΔE = [E_S(a) − E_S(b)] − [E_R(a) − E_R(b)] per atom
  (meV/atom); pairs F1–F2, F3–F4, F3–F7, F4–F7, F5–F6 (F8 has no pair). Absolute energies
  are not compared: per-element offsets go into the model's reference energies [Inf].
- Stress: ΔP = P_S − P_R with P = +tr(σ)/3 of the analytical stress tensor as CP2K prints
  it (GPa; CP2K's sign, that of `MD| Pressure`; corrected 2026-12-17 from −tr(σ)/3, which
  does not change |ΔP|), and every off-diagonal Δσ_ij.
- Cost: core-hours per frame (wall time of the single point × CPUs of the layout), mean
  over F1–F7, one layout for all.
- Reported, not in the rule: dipole (Berry phase) and Hirshfeld charges per setting.
- D3 artifact on Na (ADR-0106; reported, not in the rule): F8 at S0 once more with D3 on Na
  (the paper-1 form), against F8 at S0 with the exclusion: force RMSE over Na, over the O
  and N atoms within 3.0 Å of a Na (agent's choice of first shell), over all atoms, and ΔP.

## Rule (fixed 2026-12-16, before any run; owner's ok 2026-12-16)
- A setting passes if, on every frame: force RMSE ≤ 15 meV/Å (all atoms, and the
  transferable-H + N3 subset); |ΔΔE| ≤ 1 meV/atom on every pair; |ΔP| ≤ 0.05 GPa and every
  |Δσ_ij| ≤ 0.05 GPa. R passes by definition.
- Label input = the cheapest passing setting; on a cost tie within 10 %, the DZVP-MOLOPT-SR
  one (the AIMD basis). The cost does not change the rule; the owner sees it before the
  Phase 1 labels start.
- Why these numbers [Inf]: MLIPs for azole electrolytes report force RMSE 38–58 meV/Å
  ([8], [9]; `docs/background/papers.md`); 15 meV/Å added in quadrature to 40 raises it by
  ~7 %. 1 meV/atom: agent's proposal, of the order of MLIP energy errors on liquids.
  0.05 GPa: ≈ 2.5 % in density for a bulk modulus of ~2 GPa (not measured for these
  mixtures).
- Reading (owner, 2026-12-17, before the report was run; `src/label_test_report.py`):
  Δσ_ij = the off-diagonal elements; on F8 the transferable-H + N3 subset is the N3 atoms,
  and the Na RMSE is reported, not in the rule; cost = CP2K timer × CPUs of the layout; the
  reference check applies the whole rule; a cost tie goes to the cheapest DZVP-MOLOPT-SR
  setting.
- Amended 2026-12-17, after the results were seen (ADR-0107): forces and ΔΔE decide; ΔP
  and Δσ_ij are reported, outside the verdict. Production MLMD runs NVT at the
  experimental density.
- If the chosen basis is not DZVP-MOLOPT-SR, the MLIP vs AIMD checks (F(δ) at 400 K, RDFs;
  BRAINSTORM §8) compare across basis sets; the S0-vs-label differences on F7 are reported
  with them.

## Stress check
Whether CP2K's analytical stress accounts for the NN10 smoothing of the XC grid is not
verified [Inf: plausible gap]. One frame (F3) at S0: `STRESS_TENSOR DIAGONAL_NUMERICAL`
vs `ANALYTICAL`. Pass: every |Δσ_ii| ≤ 0.01 GPa (a fifth of the rule's tolerance). Fail:
stress labels are not trusted with this XC grid, and the owner decides before any label.

## Print keys and charges
- `FORCE_EVAL/STRESS_TENSOR ANALYTICAL`, `FORCE_EVAL/PRINT/FORCES`,
  `FORCE_EVAL/PRINT/STRESS_TENSOR`, as the 2026 reruns
  (`data/legacy-inputs/aveiro-DMim/11/PRODUCTION.inp`).
- `DFT/PRINT/MOMENTS` with `PERIODIC T` (Berry-phase dipole, the dipole data LES needs;
  BRAINSTORM §7).
- Charges: `DFT/PRINT/HIRSHFELD` as the label charge; `DFT/PRINT/MULLIKEN` printed as
  well; Löwdin, printed by the 2026 reruns, dropped.
- Every input passes `cp2k.psmp --check` before submission.

## Expected cost [Inf]
Anchor: legacy REFTRAJ, PBE-D3, DZVP-MOLOPT-SR, 650/65 Ry: 150.8–203.4 s/frame at 48 × 2
or 64 × 2 (≈ 4–7 core-h/frame; `docs/legacy-data.md`), restarting from the previous frame.
Triple-zeta sets cost several times more. 8 frames × 6 settings plus the numerical stress and the F8 D3 run:
of order 500–1,500 core-h. Measured per setting in the report.

## How to run (after the owner's ok)
1. `src/prep_label_test.py` (+ tests), clean tree: frames by the rule above, one run dir
   per frame `runs/phase0a-labels/F<n>/` with one input per setting, `job.sh` (settings in
   sequence; F8 adds the S0 run with D3 on Na) and `RUN_INFO.json` (commit, source
   checksums, input checksums); `cp2k.psmp --check` on every input; a test checks that
   `D3_EXCLUDE_KIND` points to the Na `&KIND`.
2. Owner's ok, then `sbatch job.sh` per frame: n12 (`EPYC_9734`), 112 MPI × 2 (layout of
   4649), two jobs at a time.
3. `src/label_test_report.py` (+ tests): energies, forces, stress, timings; prints the
   table and the rule's verdict. Registered as `results/phase0a-label-settings/`.
4. The label input is written from the chosen setting (`inputs/labels/`); journal and
   status block.

## Open points
- D3 on Na: decided 2026-12-16, off for every pair with a metal cation (ADR-0106, after
  [36]).
- Phase 0a (ii) (optional error bar, D7) is outside this doc.

## Residual risks
- 8 frames, one with Na; the transferable-H statistics come from F1–F7 only (atom counts
  in the report).
- The Na basis is not tested for convergence.
- The ATOMIC guess makes the measured cost an upper bound.

## Results
- 2026-12-16 runs, rule with stress, report at `43156fb` (`results/phase0a-label-settings/`;
  numbers there and in the journal, 2026-12-17): no setting passes; the reference check
  fails (|ΔP| 0.191–0.246 GPa on F1–F8; F8 force RMSE 20.407 meV/Å), so R′ runs. Stress
  check passes (+0.0011/+0.0013/+0.0012 GPa).
- R′ round (amended rule, ADR-0107; report at `7b46b1b`, `results/phase0a-label-settings-rp/`,
  2026-12-19): only R passes, so the label input is R = TZV2P-MOLOPT-GTH 600/60 Ry.
  - Force RMSE against R′, all atoms (meV/Å): S0–S2 75.12–167.60, S3–S4 28.34–60.10,
    R 5.93–11.67; transferable H + N3: R 6.16–11.96. |ΔΔE| of R ≤ 0.024 meV/atom.
  - Reference check (S3 vs S4) still fails on F8 (20.407 meV/Å); the doc has no further
    points.
  - Reported, outside the verdict: ΔP of R against R′ −0.114 to −0.369 GPa (stress labels
    not converged; production NVT, ADR-0107). Na force RMSE on F8 (Na basis
    DZVP-MOLOPT-SR in every setting): S0 1,152.35, S1 157.85, S3 160.32, S2 38.96,
    S4 39.89, R 37.71 meV/Å.
  - Cost per frame (CP2K timer × CPUs, ATOMIC guess): R 34.60 core-h (mean F1–F7) and
    52.12 (F8) at 112 × 2; R′ 111.28 and 172.59 at 64 × 2. Jobs 4677–4684: 953.2801
    core-h (ledger).
  - The label basis is not DZVP-MOLOPT-SR, so the MLIP vs AIMD checks compare across
    basis sets (Rule, last point).
