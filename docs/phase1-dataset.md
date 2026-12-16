# Phase 1 — targeted dataset (300 K, 400 K, dimer bias)

## Purpose
The H+ training set built in one pass, without iterative active learning (ADR-0103).
Dataset generation: exempt from the reading rule (ADR-0017); the train/test split below is
still fixed before any of these runs produce output.

## Sources
| Source | Systems | Status |
|---|---|---|
| 300 K seed PROD (`docs/phase0b-seeds.md`) | HFSI:DMIm 1:1, 1:4, 1:8 | done (4618–4620) |
| 400 K AIMD (this doc) | 1:1, 1:4, 1:8 | 1:4 done (4622); 1:1, 1:8 not submitted |
| AIMD with a bias on DMImH+···DMIm dimer formation (R_NN) | 1:4, 1:8 | design below; inputs not written |
| Legacy Na frames relabelled at BLYP-D3 (ADR-0102) | NaFSI:DMIm | Phase 1 label plan |
| Clusters and conformers (BRAINSTORM §7, Phase 1) | dimers, HFSI | Phase 1 label plan |

All AIMD at the seed FORCE_EVAL (`inputs/phase0b-seeds/force_eval.inc`: CP2K 2024.1,
BLYP-D3, DZVP-MOLOPT-SR-GTH, GTH-BLYP, 350/40 Ry, EPS_SCF 1e-6). AIMD supplies
geometries only: every label is a single point at the label input fixed by Phase 0a (i),
with energy, forces, stress, dipole and charges; forces printed during AIMD are never
labels (ADR-0104).

## Train/test split (agent's choice, 2026-12-11, fixed before any 400 K or biased output)
- 400 K, each composition, by PROD step index: steps 1–7,000 (3.5 ps) → training and
  validation pool; 7,001–8,000 (0.5 ps) → unused gap; 8,001–10,000 (last 1 ps) → test.
- Biased runs: run 1-4-T (below), started from the 400 K test block, stays out of
  training.
- Test frames never enter training or any choice (model, hyperparameters, stride).

## 400 K branch
- **Start:** last frame of the seed GEO_OPT (`runs/phase0b-seeds/hfsi-dmim-<c>/GEO-pos-1.xyz`),
  the same geometry the 300 K EQUIL started from (checked 2026-12-11: byte-identical to the
  seed `coords.inc` for 1:1, 1:4, 1:8). GEO_OPT stopped at its 200-iteration cap, as in the
  seeds.
- **Stages** (`inputs/phase1-400k/`): EQUIL 5,000 steps (2.5 ps, massive Nosé 10 fs) →
  PROD 10,000 steps (5 ps, Nosé 100 fs), 400 K, 0.5 fs, NVT at the 300 K cell. Same inputs
  as the seeds except `TEMPERATURE 400` and, in PROD, forces every 10 steps (5 fs;
  `PROD-frc-1.xyz`, Hartree/bohr); positions every step as in the seeds. Checked by
  `tests/test_prep_400k_runs.py`. EQUIL frames are not used.
- **Nodes and layout:** given to `src/prep_400k_runs.py` by the owner. 1:4 first, on n12
  (`EPYC_9734`) with 224 MPI × 2 (owner, 2026-12-11), the layout of the legacy paper-1
  scripts `~/aveiro/DMim/*/script-epyc` (jobs 2829 and 2978). 1:1 and 1:8: after seeds
  4618 and 4620 end (n10 64 × 2, n11 48 × 2, as the seeds) or on n12.
- **Expected cost** [Inf]: 15,000 steps. n12 with 224 × 2: 4.5 s/step for 500 atoms
  (legacy job 2829) → ~19 h per box. Old nodes at the seed rates (15.0–18.7 s/step, EQUIL,
  2026-12-11) → ~2.6–3.3 days per box.
- **Before labelling:** check every frame for broken FSI or DMIm bonds (S–F, S–N, S–O,
  ring) [Inf: not expected in 7.5 ps at 400 K].

## Dimer bias (design: agent, 2026-12-11; owner's ok 2026-12-11, "sim, aprovado")
- **CV:** R_NN = distance between the donor N3 (of a DMImH+) and the acceptor N3 (of a
  neutral DMIm), one CP2K `COLVAR` `DISTANCE` per pair, harmonic `RESTRAINT` in
  `MOTION/CONSTRAINT/COLLECTIVE`. R_NN describes dimer formation (the bottleneck in [7])
  and is symmetric in donor and acceptor, so it leaves the proton free; a restraint on
  H···N(acceptor) was considered and dropped, since holding it short forces the transfer
  (it biases δ).
- **δ** = d(N_d–H*) − d(N_a–H*) (H*: the H on the donor at the start; δ < 0 on the
  donor, δ > 0 on the acceptor). Not biased; computed from positions at analysis.
- **Temperature and protocol:** 400 K, NVT, the 400 K PROD thermostat (Nosé 100 fs),
  0.5 fs, seed FORCE_EVAL plus the `COLVAR` blocks only. Each run: pull 1,000 steps
  (0.5 ps; the target moves linearly from the starting R_NN to the window with
  `TARGET_GROWTH`, then `TARGET_LIMIT` holds it) + hold 4,000 steps (2 ps). Positions every
  step, forces every 10 steps, as the 400 K PROD. Pull frames are kept (they sample the
  approach path).
- **Spring:** K = 40 kcal/mol/Å² for every window; CP2K 2024.1 restraint form
  K(x − x0)² (input reference, `cp2k.psmp --xml`, 2026-12-11), so the width of R_NN is
  ≈ 0.10 Å at 400 K [Inf: harmonic estimate].
- **Pairs:** in the start frame, donor = N3 carrying an H within 1.2 Å; acceptor = N3 of a
  neutral DMIm; each atom in one pair only; N atoms of different pairs ≥ 7 Å apart
  (minimum image); windows filled shortest first with the pair whose R_NN is closest to the
  target, preferring pairs with the N_d–H* bond within 60° of the N_d→N_a direction. Up
  to 4 pairs per run; windows left over go to an extra run of the same box.
- **Runs** (R_NN targets in Å):

  | Run | Box | Start frame (400 K run of the same box) | Windows | Use |
  |---|---|---|---|---|
  | 1-4-A | 1:4 | end of EQUIL (positions and velocities) | 3.2, 3.6, 4.0, 4.4 | training |
  | 1-4-B | 1:4 | PROD step 3,500 (velocities redrawn at 400 K) | 3.4, 3.8, 4.2 | training |
  | 1-8-A | 1:8 | end of EQUIL (positions and velocities) | 3.1, 3.5, 3.9 | training |
  | 1-4-T | 1:4 | PROD step 10,000 (test block; positions and velocities) | 2.65, 2.85, 3.2, 4.0 | test only |

  Training windows changed 2026-12-15 (owner's ok) after the dimer census: short windows
  were covered by the unbiased 400 K pool, so each training run holds a 0.2 Å grid from the
  first uncovered R_NN (0.1 Å scan of the census rule, `dimer_census.py --scan`: 1:4
  3.2 Å, 1:8 3.1 Å), interleaved between 1-4-A and 1-4-B; 1-8-A follows the 1-4-A
  pattern. Max pull ~0.004 Å/fs (toy check: 0.005). 1-4-T unchanged. Residual risk: 1:8
  at 0.4 Å spacing only (no 1-8-B; ADR-0105 round).
  Owner, 2026-12-15, from the pair selection (`src/prep_bias_runs.py --check`): 1-8-A 4.3
  dropped (no fourth pair ≥ 7 Å from the others in the 1:8 start frame; its acceptors at
  10–13 Å exceed the verified pull rate); 1-4-B excludes the atoms of the 1-4-A pairs (3 of
  4 repeated: the dimers persist over 1.75 ps), which leaves 4.6 without a pair. 1-4-T
  starts from `PROD-1.restart` (positions and velocities), as 1-4-A.

  1-4-T is the held-out biased run of the split above; it starts inside the 400 K test
  block and never enters training or any choice. Its use: δ histograms per window,
  AIMD vs MLMD under the same restraints (reading rule in the MLIP validation doc, before
  the comparison).
- **δ test** (rule fixed before 1-4-A runs): pool the hold frames of 1-4-A with R_NN
  target ≤ 2.8 Å (forces every 5 fs). If every 0.1 Å bin of δ in [−0.5, +0.5] Å holds
  ≥ 10 frames, no δ windows are added. Otherwise one extra 1:4 run: 4 pairs held at R_NN
  2.7 Å and δ restrained at −0.3, −0.1, +0.1, +0.3 Å, same protocol.
  Dropped 2026-12-15 by the dimer census (δ covered in 1:4 and 1:8;
  `results/phase1-dimer-census/`).
- **Dimer census before the biased runs** (rule fixed 2026-12-15, before any census output;
  dataset design, exempt from the reading rule; owner's ok 2026-12-15). Why: on the last
  EQUIL frame of 4622 (the 1-4-A start) 5 of the 8 H+ have a neutral N3 at R_NN
  2.64–2.84 Å, and 2 of them sit on another N3 than in `seed.json` (seen 2026-12-15 while
  preparing the toy check; EQUIL frames are not used). If spontaneous dimers already give
  a window's frames, the run adds only cost.
  - Data: training pool of the 400 K PROD only, steps 10, 20, …, 7,000 (5 fs, 700 frames;
    reading stops at 7,000): 4622 (1:4, 8 H+) → 1-4-A, 1-4-B; 4649 (1:8, 4 H+) → 1-8-A.
  - Per H+ (seed `seed.json`) and frame: host = nearest N3; partner = the N3 nearest the H
    among N3 hosting no H+; R_NN = d(host, partner); |δ| = d(H, partner) − d(H, host)
    (no fixed donor, so δ is folded). An H+ whose nearest heavy atom is not an N3 is
    counted apart. `src/dimer_census.py` (tests in `tests/test_dimer_census.py`).
  - Window covered: ≥ 400 H+-frames with R_NN in target ± 0.2 Å (what one window gives:
    4,000 hold steps at 5 fs), from ≥ 2 H+ with ≥ 100 frames each (a window samples one
    pair).
  - A run with all four windows covered is dropped; otherwise it runs as designed (cost is
    per run). 1-4-T always runs (held-out test).
  - δ covered: frames with R_NN ≤ 2.8 Å fill every 0.1 Å bin of |δ| over [0, 0.5) with
    ≥ 20 (the δ test's 10 per signed bin, folded) → δ test and δ run dropped. Otherwise the
    δ test stays; if 1-4-A is dropped, the δ run is made directly.
  - Residual risk of a dropped run: fewer pair environments than the windows would add;
    the planned MLMD round (ADR-0105) covers that.
  - Output registered as a result; decision in the journal.
- **Toy check before any biased run** (ask first; `src/prep_toy_restraint.py`,
  `inputs/phase1-toy/`): [DMImH][FSI] + DMIm, 40 atoms, from the end of the 4622 EQUIL
  (donor: the DMImH+ whose N–H is closest to an FSI; acceptor: nearest neutral N3; R_NN
  4.90 Å); 15 Å box (image gap 4.26 Å); seed FORCE_EVAL + the R_NN `COLVAR`; MD block of
  the 400 K PROD. Two 200-step runs, same start: target R0 ∓ 0.005 Å/fs
  (`TARGET_GROWTH [angstrom*fs^-1]`) to R0 ∓ 0.3 Å (`TARGET_LIMIT`; step 120 if
  honoured); `K [kcalmol*angstrom^-2] 40`. Inputs pass `cp2k.psmp --check` (2026-12-15).
  Readout fixed before the run: (1) target in the restart history: rate within 1 % of
  0.005 Å/fs, both signs, stops at the limit; (2) does the restart carry the grown target
  (a resubmitted biased run must resume its pull)? (3) mean R_NN(long) − R_NN(short),
  steps 121–200, > 0 (`src/rnn_series.py`). Changed 2026-12-15 (owner's ok) from ~20
  steps read from positions: 10 fs moves R_NN ~0.02 Å [Inf], too little to tell the units
  apart. Whether `MOTION/PRINT/FORCES` includes the restraint force no longer matters: AIMD
  forces are not labels (ADR-0104). Answered from the input reference: form K(x − x0)²,
  `INTERMOLECULAR` exists.
- **Expected cost** [Inf]: 4 runs × 5,000 steps; n12 with 224 × 2 at ~4.5–5 s/step →
  ~6–7 h per run, ~26 h in all; old nodes at the seed rates → ~21–26 h per run.

## Not planned
- Iterative active learning (ADR-0103).
- 450 K: by [7] (448 K, ~20 % of H change site once in 1.3 ns; `docs/background/papers.md`)
  an unbiased 5 ps run is expected to show no productive transfer at 400–450 K, so 450 K
  adds no transfer coverage; the dimer bias provides it. Agent's proposal, owner's ok
  2026-12-11 ("ok sem 450 K").

## Residual risks
- 400 K at the 300 K cell: higher pressure than the liquid at 400 K; the frames serve
  coverage, not properties. MLMD at 350/400 K needs its own density choice (open).
- The 400 K and 300 K runs share the starting geometry; the slow memory of the Na
  arrangement is shared too.

## How to run
1. Clean tree, then: `python3 src/prep_400k_runs.py <c> --partition <p> --node <n>
   --ntasks <N> --cpt <M>` (writes `runs/phase1-400k/hfsi-dmim-<c>/` with `RUN_INFO.json`:
   commit, seed run and commit, `GEO-pos-1.xyz` checksum, input checksums).
2. Owner's ok, then in the run dir: `sbatch job.sh`. A killed job is resubmitted
   unchanged.

## Results
- Jobs: 4622 (1:4 at 400 K; n12, `EPYC_9734`, 224 MPI × 2; submitted 2026-12-11 07:54;
  run dir at `d7e476d`). No output analysed yet.
- Toy check, job 4650 (n12, 112 × 2, 27 min, 2026-12-15; run dir at `b4e588f`): (1) the
  target follows R0 ∓ 0.005 Å/fs (relative error < 1e-6, both signs) and is held from step
  120; (2) the restart carries the grown target; (3) mean R_NN(long) − R_NN(short), steps
  121–200: +0.52 Å. Passed. The Lagrange-multiplier log is zero for restraints and writes
  one file per step: left out of the biased-run inputs.
- Dimer census (2026-12-15, `results/phase1-dimer-census/`, commit `4fbe6aa`): no run
  dropped (uncovered: 1-4-A 3.8; 1-4-B 3.4, 4.4; 1-8-A 3.1, 3.8); δ covered in both boxes
  → δ test and δ run dropped.
- 400 K 1:8, job 4649 (n12, 112 × 2): COMPLETED 2026-12-15 (EQUIL 5,000 + PROD 10,000).
  400 K 1:1: job 4648 (n09, 64 × 2) cancelled at PROD step 5,503 (owner's ok,
  2026-12-16), continued from `PROD-1.restart` as job 4661 (n12, 112 × 2; same `job.sh`,
  sbatch flags `-p EPYC_9734 -n 112 --cpus-per-task=2 --nodelist=n12`).
- Biased runs, n12 `EPYC_9734`, 112 MPI × 2, run dirs at `b00f9bf`: 4651 1-4-A, 4652
  1-4-T, 4653 1-4-B, 4654 1-8-A; 5,000 steps each, COMPLETED 2026-12-15/16. Not analysed.
