# Phase 1 — targeted dataset (300 K, 400 K, dimer bias)

## Purpose
The H+ training set built in one pass, without iterative active learning (ADR-0103).
Dataset generation: exempt from the reading rule (ADR-0017); the train/test split below is
still fixed before any of these runs produce output.

## Sources
| Source | Systems | Status |
|---|---|---|
| 300 K seed PROD (`docs/phase0b-seeds.md`) | HFSI:DMIm 1:1, 1:4, 1:8 | done (4618–4620) |
| 400 K AIMD (this doc) | 1:1, 1:4, 1:8 | done (1:1 4648 + 4661, 1:4 4622, 1:8 4649) |
| AIMD with a bias on DMImH+···DMIm dimer formation (R_NN) | 1:4, 1:8 | done (4651–4654) |
| Legacy Na frames relabelled at BLYP-D3 (ADR-0102) | NaFSI:DMIm | selection below; not labelled |
| Clusters and conformers (BRAINSTORM §7, Phase 1) | dimers, HFSI | not in the first label batch (below) |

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
- 300 K seed PROD, each composition (agent's proposal 2026-12-19; owner's ok 2026-12-19): the
  400 K blocks, by PROD step index: 1–7,000 → pool; 7,001–8,000 → gap; 8,001–10,000 →
  test. Fixed after 4618–4620 ended, before any analysis read their frames after step
  7,000 (journal); F1–F6 of Phase 0a (steps 3,500 and 7,000) lie in the pool.
- Legacy Na (paper-1 production `~/aveiro/DMim/OLD-simulations/<c>/PRODUCTION-pos-1.xyz`,
  steps 5,001–65,802, 5,010–65,034 and 4,444–64,881 for 1:1, 1:4, 1:8, by the first and
  last frames), each composition, with N = last step of the file: steps
  ≤ N − 3,000 → pool; N − 2,999 to N − 2,001 → gap; N − 2,000 to N − 1 → test. The final
  frame N (F8 for 1:4) is in no set.
- Test frames never enter training or any choice (model, hyperparameters, stride).

## Frame selection for the labels (agent's proposal 2026-12-19; owner's ok 2026-12-19)
Label input: R = TZV2P-MOLOPT-GTH 600/60 Ry, the only passing setting of Phase 0a (i)
(`runs/phase0a-labels/report/phase0a-report-Rp.txt`, 2026-12-19). Stride 50 fs (100 steps
at 0.5 fs), the upper end of BRAINSTORM's 20–50 fs; restart duplicates removed by step
index.

| Source | Runs | Pool frames (training + validation) | Test frames | Frames |
|---|---|---|---|---|
| 300 K seed PROD | 4618, 4619, 4620 | steps 100, 200, …, 7,000: 70 per run | steps 8,100, …, 10,000: 20 per run | 270 |
| 400 K PROD | 4648 + 4661 (1:1), 4622, 4649 | as 300 K: 70 per run | as 300 K: 20 per run | 270 |
| Biased, training | 4651 (1-4-A), 4653 (1-4-B), 4654 (1-8-A) | steps 100, …, 5,000: 50 per run | — | 150 |
| Biased, test | 4652 (1-4-T) | — | steps 100, …, 5,000: 50 | 50 |
| Legacy Na | `OLD-simulations/{1:1,1:4,1:8}` | 100 per box, evenly spaced over the pool (~0.3 ps apart) | steps N − 2,000, …, N − 100: 20 per box | 360 |
| Total, uniform | | 870 | 230 | 1,100 |
| Transfer subset (below) | every H+ pool: 300 K and 400 K PROD (1:4, 1:8), 4651, 4653, 4654 | ≤ 50 per run | — | ≤ 350 (expected ~100) |

- **Transfer subset** (owner's ok 2026-12-19, after the stride discussion): the uniform
  50 fs grid keeps ~1/10 of the census frames near the transfer midpoint (400 K, 5 fs
  stride, R_NN ≤ 2.8 Å, |δ| in [0, 0.1) and [0.1, 0.2) Å: 59 and 76 H+-frames in 1:4, 32
  and 47 in 1:8; `results/phase1-dimer-census/`), i.e. ~6 and ~3 frames in the first bin.
  Candidates: pool frames on a 10 fs grid (steps divisible by 20) with at least one H+ at
  R_NN ≤ 2.8 Å and |δ| < 0.2 Å, definitions of `src/dimer_census.py`; frames already on the
  uniform grid are not taken twice. At most 50 per run, evenly spaced over its candidate
  list; training side only, the test sets are unchanged. 1:1 gives none (no neutral DMIm).
  Expected ~100 frames [Inf from the census counts above, halved for the 10 fs grid].

- **Physical filter** before labelling, on every selected frame: bonds (S–F, S–N, S–O, ring,
  C–H), no H without a heavy atom within bonding distance (an H between two N is not a
  failure), and the minimum interatomic distance (ADR-0105). A failing frame is dropped and
  counted, not replaced. Thresholds fixed in the prep script and its tests before any frame
  is selected.
  Fixed 2026-12-19 (owner's ok, before any selection; `src/prep_labels.py`): topology = the
  bonds of the first frame of each source file within S–F 2.0, S–N 2.0, S–O 1.8, C–N 1.8,
  C–C 1.8, C–H 1.4 Å, acidic H left out, checked against the formula (FSI 2 S–F, 4 S–O,
  2 S–N; DMIm 5 C–N, 2 C–C, 8 C–H, methyl–ring bonds included). A frame fails if a topology
  bond exceeds its limit, an H has no heavy atom within 1.6 Å, or two atoms are < 0.8 Å apart.
- **Reuse:** a selected frame that already has an R single point in `runs/phase0a-labels/`
  (F1–F6 lie on the grid) takes that output as its label if the label input equals that
  `R.inp` apart from coordinates and header.
- **Not in this batch:** clusters and conformers (ADR-0103): design and count proposed after
  model 0's validations, since the round-1 T frames (short R_NN, H+···O(FSI); ADR-0105)
  target the same configurations in the liquid. HFSI:Im 1:4 (4685): only if the gate picks
  Im (BRAINSTORM §7).
- **Why 50 fs** [Inf]: consecutive AIMD frames are correlated over tens of fs; 20 fs costs
  2.5× for frames that add less, and the planned round (ADR-0105) adds MLMD frames where
  model 0 is weak. The transfer region, which the grid thins out, has its own subset.
  More frames from the same 5 ps runs add no slow structural diversity (ion pairing,
  H-bond network): that comes from the ns MLMD of round 1, which also covers 1:2 and
  350 K.
- **Why 120 Na frames per box** instead of ~1,000 in all: the paper-1 dynamics ran at S0,
  where the Na force error against R′ is 1,152 meV/Å (F8), so these geometries come from a
  potential that is wrong near Na [Inf]. They seed the Na arm; round 1 labels Na MLMD
  frames of model 0 at 1:1, 1:4 and 1:8 (ADR-0105).
- **Cost** (upper bound: ATOMIC guess, n12 112 × 2): H+ 740 × 34.60 = 25,604 core-h; Na
  360 × 52.12 (F8, the largest Na box) = 18,763 core-h; transfer subset ≤ 350 × 34.60 =
  12,110 core-h (~3,460 for the expected ~100); ≤ 56,477 core-h in all (~47,800 with ~100
  transfer frames), ~60 h of the 800 CPUs of n09–n12 at the expected size if every node ran
  at the n12 rate [Inf: other nodes not measured].
- **Is it enough?** Judged on data, not fixed here. The MLIP validation doc fixes, before
  model 0 is trained, a learning curve (the same protocol on 25, 50 and 100 % of the pool)
  read on the test force RMSE and the §8 observables (RDF, CN, F(δ)), with the rule for
  "still improving at 100 %" and what it triggers written there; the U frames of round 1
  (ADR-0105) give the error away from the AIMD.
- **Residual risk:** every AIMD geometry was sampled at S0 (force error 79–150 meV/Å against
  R′ on F1–F7, all atoms); ~1,200 frames (1,100 uniform + the transfer subset) is below
  the 2,000–3,000 of BRAINSTORM. Round 1 (planned) and round 2 (only after a failed
  validation) cover both; the learning curve says whether Phase 1 itself is short.
- **Prep:** `src/prep_labels.py` (+ tests), clean tree: selection, filter, one run dir per
  source under `runs/phase1-labels/` with `RUN_INFO.json` (commit, source checksums, frame
  steps, input checksums); `cp2k.psmp --check` on one input per source. The run form (one
  job per frame or chained frames that reuse the previous wavefunction) and the node
  layouts come with the script, for the owner's ok.
  Run form (owner's ok 2026-12-19): chunks of ≤ 20 frames per job, one single point per
  frame in sequence, ATOMIC guess (the Phase 0a input unchanged; wavefunction reuse not
  adopted, its saving unmeasured); a resubmitted chunk skips the frames that have ended. Layouts
  (the owner's): n12 112 × 2 (two jobs at a time), n09 and n10 64 × 2, n11 48 × 2; NaFSI
  chunks on n12 only.
- **Extraction** (format: agent's proposal 2026-12-24; owner's ok 2026-12-24):
  `src/extract_labels.py` (+ tests). A frame enters the dataset only if its `label.out`
  ended, the outer SCF converged and it holds one block of each label over the atoms of its
  `coords.inc`; any other frame is listed as failed, not replaced. Output in
  `data/phase1-labels/`: one extended XYZ per source and set
  (`<source>.{pool,transfer,test}.extxyz`), ASE/MACE units and keys: `REF_energy` (eV),
  `REF_forces` (eV/Å), `REF_stress` (eV/Å³, Voigt xx yy zz yz xz xy, ASE sign = minus the
  tensor CP2K prints), `REF_dipole` (Berry phase, e·Å, modulo `dipole_quantum`),
  `hirshfeld_charges` and `mulliken_charges` (e, per atom); `config_type` = source.
  `MANIFEST.json`: commit, units, file and `label.out` checksums, failed frames. Not yet
  checked: MACE's reader of `REF_stress` in Voigt form (SDumont, first training).
- **Stalled NaFSI frames: CG retest** (agent's proposal 2026-12-24; owner's ok 2026-12-24;
  rule fixed before any retest output). The 7 frames that aborted at the outer SCF cap
  spent 1,915–2,175 inner steps in the steepest-descent fallback of OT DIIS (fixed step
  0.15), with the RMS gradient between 1.8e-7 and 5.7e-5 in their last 3 outer iterations
  (EPS_SCF 1e-7); the slow converged Na frames show the same fallback (665–2,071 SD steps
  at 80–196 outer iterations; 0 in a normal frame). Option A:
  `inputs/labels/label_na_cg.inp` = `label_na.inp` with OT `MINIMIZER CG`, `LINESEARCH
  2PNT` and `OUTER_SCF MAX_SCF 60`; preconditioner, `EPS_SCF` and the inner `MAX_SCF`
  unchanged, so a converged label is the same state as the others.
  Run dir `runs/phase1-labels-na-retry/` (`src/prep_label_retry.py`, n12 112 × 2).
  - Test chunk: `na-1-4/s019410` (converged with DIIS after 196 outer iterations) must
    converge with CG and reproduce its label: force RMSE ≤ 1 meV/Å and |ΔE| ≤ 0.01
    meV/atom; `na-1-1/s019013` (stalled) must converge within the cap.
  - Both pass → CG on the other 6 stalled frames (second job, owner's ok); a frame of the
    six that still fails is dropped and counted, not replaced. Either fails → option B
    (CG with `PRECONDITIONER FULL_ALL`) on the same two frames, same rule. B fails → the 7
    frames are dropped (5 pool, 2 test); residual risk: the Na test set loses its hardest
    frames to converge.
  - Cost [Inf; CG step cost unmeasured]: test ~200–450 core-h if CG converges in 10–20
    outer iterations, ≤ ~1,350 at the cap; the six ~600–1,300.
  - Consistency frame (job 4842, 2026-12-24): `na-1-4/s019410` converged with CG in 13
    outer iterations (80.4 core-h, no SD step) but 7.547 eV (0.2773 Ha) below its DIIS
    label, force RMSE 149.3 meV/Å (RMS per element: F 964, O 563, S 415 meV/Å; Na
    Mulliken charges unchanged). By the rule, option A fails on this frame. The DIIS label
    is the outlier: +9.88 eV from the na-1-4 median (neighbours −0.17 to +1.84 eV), the CG
    energy +2.33 eV.
  - Energy screen of `data/phase1-labels/` (per source, > 4 robust MAD from the median,
    MAD = 1.4826 × median absolute deviation; the threshold was chosen after these numbers
    were seen): no H+ frame; 6 NaFSI frames, 5 of them slow under DIIS (47–196 outer
    iterations): `na-1-1/s010256`, `na-1-4/s005010` (6 iterations; the first frame of its
    file), `na-1-4/s019410`, `na-1-4/s064834` (test), `na-1-8/s005604`, `na-1-8/s063081`
    (test).
- **NaFSI frames: CG relabel** (agent's proposal 2026-12-24; owner's ok 2026-12-24; fixed
  before any run of it). It replaces option B above, whose premise (a converged DIIS label
  is the right state) the consistency frame refuted. `src/prep_label_cg.py`, run dir
  `runs/phase1-labels-na-cg/`, the CG input, n12 112 × 2.
  - Method check: two normal NaFSI frames, `na-1-1/s054628` and `na-1-8/s016628` (pool,
    ≤ 7 DIIS outer iterations, energy closest to the source median), must reproduce their
    DIIS labels: force RMSE ≤ 1 meV/Å and |ΔE| ≤ 0.01 meV/atom.
  - Relabel: the 7 stalled and the 6 flagged frames. A CG label is accepted if it
    converged and either lies within 4 MAD of its source median (median and MAD without
    the 13) or reproduces its DIIS label (method-check tolerances); otherwise the frame is
    dropped and counted.
  - Method check fails: no CG label is used, and the 13 frames are dropped (the 6 flagged
    DIIS labels too).
  - Frames job 4842 ran with the same input are reused (checksums checked); the six rest
    frames of `runs/phase1-labels-na-retry/` are not run. Until the relabel ends, the 6
    flagged frames stay out of any training; the dataset is extracted again after it.
  - Cost [Inf]: ~1,000–2,600 core-h for the 13 frames to run (80.4 core-h for
    `s019410`; the na-1-1 box is larger), ~1,000 core-h for a frame that reaches the cap.
- **HFSI:Im 1:4 labels** (agent's proposal 2026-12-24; owner's ok 2026-12-24). Why now: the
  gate (BRAINSTORM §7, fixed 2026-12-10) puts Im in the P1 MLMD if the structural part of
  the proton MSD in DMIm 1:4 at 300 K has a 95 % interval that includes zero, the likely
  outcome ([6, 7, 8, 13]); n09–n11 were idle while SDumont is full. The cost is lost if the
  gate picks MIm. Source: the Im seed PROD (job 4685,
  `runs/phase0b-seeds/hfsi-im-1-4/PROD-pos-1.xyz`, 414 atoms, 36 Im, 9 FSI, 9 excess H).
  - Protocol of the 300 K seeds above: split by PROD step (1–7,000 pool, 7,001–8,000 gap,
    8,001–10,000 test; fixed 2026-12-24, before any analysis read the Im frames; the prep
    reads them only for the physical filter), 50 fs grid (70 pool, 20 test), the same
    filter, `inputs/labels/label_hplus.inp` unchanged, chunks of ≤ 20 frames.
  - Transfer subset, Im definition: the excess proton changes identity at each relay step
    in Im, so the census takes every H bonded to an N in the first frame (36 N1–H + the 9
    excess H) and every Im N as a site; host = nearest heavy atom, partner = the nearest
    site hosting no H; the R_NN, |δ|, 10 fs grid and ≤ 50 limits of the DMIm subset
    (`src/prep_labels_im.py`, `census_frame` of `src/dimer_census.py`).
  - Prep (`src/prep_labels_im.py` at `d30fc51`, `runs/phase1-labels-im/`): bonds and N–H
    counts match the formula (72 Im N sites, 45 N–H); 80 transfer candidates, 50 kept;
    none dropped by the filter; 140 frames in 7 chunks; layouts n09 and n10 64 × 2, n11
    48 × 2 (the Phase 1 job scripts). Their use in training is fixed in the MLIP
    validation doc.
  - Cost [Inf]: ≤ ~10,700 core-h (140 × 76.6, the n09 median per DMIm H+ frame; the Im box
    is smaller, 414 vs 500–560 atoms); ≤ ~36 h of wall time on n09–n11 at that rate.
  - Residual risk: Im has 300 K seed frames only (no 400 K or biased runs); round 1
    (ADR-0105) adds MLMD frames if the gate picks Im.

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
- Phase 1 label prep (2026-12-19, `src/prep_labels.py` at `2fc5910`, `runs/phase1-labels/`):
  870 pool, 230 test, 191 transfer frames (candidates: 300 K 1:4 62, 1:8 24; 400 K 1:4 52,
  1:8 28; 1-4-A 18, 1-4-B 19, 1-8-A 2); none dropped by the filter; topology matched the
  formula in all 13 sources; 6 reused (F1–F6). 1,285 frames in 68 chunks, jobs 4704–4771
  submitted 2026-12-19 (n12 43, n09 9, n10 9, n11 7). The transfer subset exceeds the
  expected ~100 because that estimate counted the 400 K census only. Upper-bound cost
  50,768 core-h (925 × 34.60 + 360 × 52.12).
- Phase 1 labels ended: jobs 4772–4839 (resubmission of 4704–4771 after `c62dda4`), all
  COMPLETED 0:0, the last on 2026-12-24 05:40. 1,278 of 1,285 frames ended; 7 NaFSI frames
  aborted at the outer SCF cap (200), all on n12: `na-1-1/` s014343, s019013, s028355,
  s035945 (pool), s065202, s065702 (test); `na-1-8/s023590` (pool). Outer SCF iterations of
  the converged frames: at most 32 (H+) and 196 (Na); 3 Na frames above 60 (80, 101, 196).
- Extraction (2026-12-24, `src/extract_labels.py` at `daf93ea`, `data/phase1-labels/`):
  1,284 frames (1,278 + 6 reused): pool 865, transfer 191, test 228 (the 7 failed: 5 pool,
  2 test). 29 files, read back by ASE 3.28 with the manifest checksums matching; on
  `seed-1-4/s000100` and `na-1-4/s005010`, −tr(`REF_stress`)/3 equals CP2K's `1/3 Trace`.
- CG retest, second frame (job 4842, COMPLETED 2026-12-24): `na-1-1/s019013` converged in 14
  outer iterations (65.5 core-h).
- CG relabel (job 4865, n12 112 × 2, COMPLETED 0:0 2026-12-30, 4 h 17 min; run dir at
  `998f75c`; 13 frames run, 2 reused from 4842). Method check passes: `na-1-1/s054628` and
  `na-1-8/s016628` reproduce their DIIS labels (force RMSE 0.011 and 0.013 meV/Å, |ΔE| <
  0.0001 meV/atom). All 13 relabelled frames converged (11–15 outer iterations) and are
  accepted, none dropped: the 7 stalled within 0.6 MAD of their source medians; 5 of the 6
  flagged 7.3–8.1 eV below their DIIS labels (force RMSE 121–188 meV/Å), now within 2.9 MAD:
  their DIIS labels were on a wrong SCF state. `na-1-4/s005010` reproduces its DIIS label
  (0.006 meV/Å) at +4.8 MAD: a true high-energy frame, accepted by the second clause.
  Residual risk: a wrong state less than 4 MAD from the median passes the screen.
- HFSI:Im 1:4 labels (jobs 4843–4849, COMPLETED 0:0, the last on 2026-12-25): 140 of 140
  frames ended, none failed. Extracted 2026-12-30 at `998f75c` to `data/phase1-labels-im/`:
  pool 70, transfer 50, test 20; largest energy deviation 2.4 MAD.
- Extraction v2 (2026-12-30, `src/extract_labels.py --relabel` at `36dc319`,
  `data/phase1-labels-v2/`): 1,291 frames, none failed: pool 870, transfer 191, test 230.
  Against `data/phase1-labels/`: 7 new and 6 replaced frames (the 13), the other 1,278
  identical. The Na test sets changed too (2 new, 2 replaced): tests read v2.
