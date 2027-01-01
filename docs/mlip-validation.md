# MLIP training and validation (model 0, model 1)

**Status:** M1–M8 and the reading rules fixed 2026-12-24 (owner: "ok, aprovado M1–M8"),
before any model was trained; M9 settled the same day (SDumont only); M10 open. Claims
ID-1 and ID-2 (pending) in `docs/claims.md`. Round-1 rules (ADR-0105, ADR-0111)
fixed 2026-12-31, at the end.

## Question
1. Does a MACE model trained on the Phase 1 labels reproduce the label level (BLYP-D3,
   setting R; ADR-0102, `docs/phase0a-label-settings.md`) well enough, on held-out AIMD
   geometries, on its own MLMD geometries and along the proton-transfer coordinate, to run
   the P1 production MLMD? (Gate for model 1, ADR-0105; the same quantities are reported
   for model 0.)
2. Is the Phase 1 pool large enough, or does the error still fall at 100 % of it
   (`docs/phase1-dataset.md`, "Is it enough?")?

## Decisions (agent's proposals 2026-12-24; M1–M8 owner's ok 2026-12-24)
- **M1. Architecture (D6; ADR-0109).** Model 0 = the group's established recipe, pb-mace A3
  (`~/pb-mace/configs/mace/pb_mace_a3.yaml`; production model of pb-mace, ADR-0020 there):
  short-range MACE fine-tuned from MACE-MP-0b3 medium, no multihead replay, MSE loss. LES
  is not in model 0: it would add a pipeline not yet built or tested here (SDumont stack
  test pending), and model 0 only picks round-1 frames. Whether model 1 needs LES is
  decided from model 0's results (M10), with its own rule.
- **M2. Training data.** All training-side frames of `data/phase1-labels/` (pool and
  transfer subsets of the 13 sources) and, if extracted before training, the Im 1:4 pool
  and transfer frames (`data/phase1-labels-im/`), so that DMIm and Im share one model; the
  frames recovered by the CG retest only if the retest ends before training.
  Outcome (2026-12-30): both ended before training, so the data are
  `data/phase1-labels-v2/` (13 CG relabels in; `docs/phase1-dataset.md`, Results) and
  `data/phase1-labels-im/`. `data/phase1-labels/` is kept only as the relabel's reference.
- **M3. Validation split (training side).** Per source, the last 10 % of its pool frames
  by step (contiguous block; at least 2 frames) and every transfer frame whose step falls
  in that block's step range. A block, not random frames (BRAINSTORM §7: splits by
  trajectory, never by frame). The same valid set for every model of this doc.
- **M4. Hyperparameters.** A3's values: E0s `estimated`; loss `weighted`, energy weight
  1.0, forces 100.0, stress 0.0 (label stress outside the rule, ADR-0107; stress errors
  reported); lr 2e-4; batch 2; max epochs 150, patience 40, scheduler patience 10;
  r_max 6.0 Å (the foundation's); EMA 0.99; amsgrad; float64; seed 1. Dipoles and charges
  stay in the files, unused by model 0.
- **M5. Learning curve.** The M4 protocol on 25, 50 and 100 % of the training frames
  (nested: every 4th, every 2nd and every frame of each source by step, valid set
  excluded first), same valid set, same cap in optimizer steps (the 100 % run's
  150 epochs). Amended 2026-12-30, before any training (owner's ok): MACE counts patience in
  epochs, so `patience`/`scheduler_patience` are 40/10 at 100 %, 80/20 at 50 % and 160/40 at
  25 %, about the same number of steps; with 40/10 everywhere the small models could stop or
  lower the learning rate earlier, which would inflate the gain from more data.
- **M6. Gates at the label level, not against the AIMD.** Every AIMD trajectory was
  sampled at S0 (seeds, 400 K and biased runs at the seed FORCE_EVAL; the legacy Na at the
  paper-1 input), whose forces differ from R by 79–150 meV/Å (F1–F7, all atoms;
  `phase1-dataset.md`, Residual risk; Na 1,152 meV/Å on F8). An RDF or F(δ) difference between MLMD and AIMD then mixes the
  model error with the S0 − R difference. The gates are G1–G3 and S below; RDF, CN and
  F(δ) against AIMD are reported with that caveat.
- **M7. Thresholds** (proposals [Inf]; typical values of fine-tuned MACE on AIMD liquids,
  not measured here): G1 test force RMSE ≤ 60 meV/Å (all atoms) and ≤ 80 meV/Å
  (transferable H); G2 factor 1.5; G3 0.6 kcal/mol (k_BT at 300 K, the threshold proposed
  for the D7 error bar); learning-curve threshold 10 %.
- **M8. G3 frames.** The δ scan uses the two labelled 1-4-T test frames whose restrained
  R_NN is closest to the 2.65 and 2.85 Å windows (`docs/phase1-dataset.md`, Dimer bias):
  their DFT single points run on neumann (~760 core-h [Inf], 22 × 34.6; 18 points before
  the G3 amendment of 2026-12-30).
- **M9. Where to train.** SDumont (`sequana_gpu`, as pb-mace) when it frees; the RTX PRO
  4500 of BRAINSTORM §8 is not available (owner, 2026-12-24).
- **M10. After model 0** (open). Its G1–G3 and S results, with the learning curve, are
  reported before round 1; the LES question (M1) gets its own rule then.

## Design
- **Data:** `data/phase1-labels-v2/` (`MANIFEST.json`, commit `36dc319`): training side 1,061
  frames (pool 870, transfer 191), test 230; `data/phase1-labels-im/` (commit `998f75c`): 120
  training-side and 20 test frames. Split by `src/prep_train_data.py` (M3, M5): valid 114
  frames (pool 94, transfer 20); train 1,067 (100 %), 537 (50 %), 272 (25 %), at 150, 298
  and 587 epochs (79,950, 79,864 and 79,832 optimizer steps at batch 2). Elements H, C, N,
  O, F, S, Na. Keys `REF_energy`, `REF_forces`, `REF_stress`; `config_type` = source.
- **Test sets** (fixed in `docs/phase1-dataset.md`, never used for any choice): the test
  blocks of the 300 K and 400 K PROD (steps 8,100–10,000), run 1-4-T, the legacy Na test
  blocks, the Im test block.
- **Model and training:** M1, M4. The foundation file is copied into `data/foundation/`
  with its sha256. Env `mace_env` (path in
  `sdumont.yaml`), MACE `v0.3.15-46-g667eee4` as recorded by pb-mace.
- **Fair comparison:** the learning-curve models differ only in the training subset (M5);
  early stopping uses the valid set only; test errors are computed once, after training.

## Reading rule (fixed 2026-12-24, before any model was trained)
- **Errors:** RMSE of the force components (meV/Å) and of the energy per atom (meV/atom)
  against `REF_*`, per set; per element; transferable H (N-bonded H) separately; per
  `config_type`. Stress RMSE reported only.
- **ID-1, learning curve.** Quantity: G1's all-atom test force RMSE of the 25, 50 and
  100 % models. "Still improving at 100 %" if RMSE(50 %) − RMSE(100 %) > 0.10 ×
  RMSE(100 %). Then the round-1 U frames per state are doubled (ADR-0105 round); otherwise
  they stay at the count fixed with the round-1 rules. One seed per size: the verdict
  carries no seed error (limit).
- **ID-2, model acceptance** (gate for model 1; the same numbers reported for model 0):
  - **G1, test forces:** all-atom RMSE ≤ 60 meV/Å and transferable-H RMSE ≤ 80 meV/Å on
    the pooled DMIm H+ test frames; Na and Im test errors reported per source.
  - **G2, MLMD frames:** on the U frames of the model's own MLMD (ADR-0105) labelled at
    R, the all-atom force RMSE per state ≤ 1.5 × G1's all-atom RMSE.
  - **G3, transfer barrier at the label level:** in each M8 frame, the H of the
    restrained pair moved along the N···N line, δ = −0.75 to +0.75 Å in 0.15 Å steps (11
    points), every other atom fixed; R single points and model energies; quantity = the
    barrier, highest energy between the two end minima (the lowest points with δ < 0 and
    with δ > 0) minus the lower minimum. If the R profile has no barrier (no point between
    the two end minima above both), the quantity is E(+0.75) − E(−0.75) instead, for R and
    for the model. Yes if |Δ(model − R)| of the frame's quantity ≤ 0.6 kcal/mol in both
    frames; no if above in either.
    Amended 2026-12-30, before any G3 point was run (owner's ok): the range was ±0.6 Å,
    which ends at N–H 1.124 Å in the 2.85 Å frame, short of the minimum (~1.05–1.07 Å
    [Inf]); the no-barrier case was undefined.
  - **S, stability:** every round-1 state run (2 × 100 ps; ~1 ns until 2026-12-31, ADR-0111) passes the physical filter of
    `src/prep_labels.py` (Im: `src/prep_labels_im.py`) on every saved frame and has no lost atom or non-finite value.
    S-yes: 0 failing states; S-no: 1 or more.
  - **Verdict:** yes if G1, G2, G3 and S pass; otherwise no, and round 2 follows
    (ADR-0105; no round 3).
  - **Reported only:** RDF/CN vs AIMD with the pb-mace ID-3 rule and its ADR-0019 window
    (r1 within 0.05 Å, n1 within 5 %, σ = s·√(1 + 1/5) over 5 MLMD replicas of AIMD
    length), with the S0 caveat of M6; F(δ) per window of 1-4-T, MLMD under the same
    restraints vs AIMD; energy and stress errors; errors near the transfer (test frames
    with R_NN ≤ 2.8 Å and |δ| < 0.2 Å).
- Claims: ID-1 and ID-2 in `docs/claims.md` (pending).

## Round 1 (ADR-0105, ADR-0111; fixed 2026-12-31, before any test error or MLMD)
- **Runs:** model 0, NVT, 8 states × 2 replicas (V0 and 1.05 V0), one V100 each.

  | State | Atoms | L at V0 (Å) | V0 from |
  |---|---|---|---|
  | HFSI:DMIm 1:1, 300 K | 500 | 18.31 | 1.50 g/cm3 ([4], 30 °C, read from a figure) |
  | HFSI:DMIm 1:2, 300 K | 560 | 18.54 | additive volumes [Inf] |
  | HFSI:DMIm 1:4, 300 and 400 K | 560 | 18.20 | AIMD cell |
  | HFSI:DMIm 1:8, 300 K | 520 | 17.53 | AIMD cell |
  | NaFSI:DMIm 1:1, 300 K | 500 | 18.35 | additive volumes [Inf] |
  | NaFSI:DMIm 1:4, 300 K | 560 | 18.20 | AIMD cell |
  | NaFSI:DMIm 1:8, 300 K | 520 | 17.53 | AIMD cell |

  Additive volumes: ADR-0111, Context. A measured density that arrives before the runs
  replaces V0.
- **Start:** last pool frame of the 300 K source of the state (never a test frame); 1:2 has no
  AIMD: random packing of 14 HFSI + 28 DMIm (tool open: no Packmol on SDumont). The two
  replicas get different velocities.
- **Protocol:** 10 ps at 400 K with the volume taken linearly to the target, 10 ps at the
  target T, both discarded; then 100 ps, positions every 0.1 ps. 1 fs, H mass 2.014.
- **U:** 10 per replica, at 10, 20, …, 100 ps (20 per state; 40, every 5 ps, if ID-1 says
  "still improving").
- **T:** at most 5 + 5 per replica, ≥ 1 ps from each other and from the U frames:
  - transfer (HFSI:DMIm 1:2, 1:4, 1:8; 1:1 has no neutral DMIm): at least one H+ with R_NN
    ≤ 2.8 Å and |δ| < 0.2 Å (`src/dimer_census.py`), evenly spaced over the candidates;
  - coverage gaps (every state): first the frames with an H+ whose nearest heavy atom is not
    an N, then those where an intermolecular distance, by element pair, is below its minimum
    in `train_f100.extxyz`, largest relative exit first.
- **Filter:** `check_frame` of `src/prep_labels.py` on every saved frame. After the first
  failure of a replica its frames are dropped, not replaced, and S fails for the state.
- **Labels:** setting R; HFSI frames with `label_hplus.inp`, NaFSI frames with the CG input
  (`label_na_cg.inp`), since DIIS stalled or gave a wrong state in 13 of 360 NaFSI frames.
- **Before the first run:** the gate rule (Im vs MIm, BRAINSTORM §7; ADR-0105) and M10 (LES).
  Im 1:4 becomes a round-1 state only if the gate picks Im.

## How to run
- Training data (neumann, clean tree): `python3 src/prep_train_data.py --check` prints the
  split and checks the configs; `--out data/model0-train` writes the train and valid files
  with `SHA256SUMS`.
- Training (SDumont, from the repo root, clean tree). `scripts/prep_mace_train.py` checks the
  data and foundation checksums and writes `runs/<name>/` (config with absolute data paths,
  job script, commit); it submits nothing. Copy of pb-mace's (last changed there in
  `1cb32a6`) with one change: the job uses the store path of `runs/`, since compute nodes may
  not mount `/prj` (pb-mace ADR-0014; not verified). Every submission is ask-first.
  1. Data: `(cd data/model0-train && sha256sum -c SHA256SUMS)`, 5 lines OK.
  2. Foundation:
     ```
     mkdir -p data/foundation
     cp /scratch/acmes/eudes.fileti3/projects/pb-mace/data/foundation/v3/mace-mp-0b3-medium.model data/foundation/
     cd data/foundation
     echo "2f2be696351ac9e94fbe01cdfb6f017679acdbd2db7645209ef55fec9826b012  mace-mp-0b3-medium.model" > SHA256SUMS
     sha256sum -c SHA256SUMS
     cd ../..
     ```
  3. Smoke (toy job): `python3 scripts/prep_mace_train.py configs/mace/dmim_m0_f025.yaml
     --partition sequana_gpu_dev --exclude sdumont8042 --name dmim_m0-smoke --epochs 1
     --time 00:20:00 --max-chain 0`. One epoch: the job keeps 5 of the 20 min as margin, setup
     took ~7.5 min in pb-mace, and an epoch of this set needs ~3.6 min [Inf]. Read from it:
     - the job starts, one head (`Default`), E0s for the 7 elements, a sane initial error;
     - `REF_stress` (Voigt) is read without error;
     - peak memory (`gpu_usage.log`): a batch here has up to 1,120 atoms, against ~385 on
       average in pb-mace A3 on the same V100 32 GB. Out of memory: stop and ask; a change of
       batch size is an amendment of M4 and applies to the three configs;
     - time per batch, which sets `--time` below.
  4. Model 0 and the learning curve: `python3 scripts/prep_mace_train.py
     configs/mace/dmim_m0.yaml --partition sequana_gpu --exclude sdumont8042 --time <from the
     smoke>`, then `dmim_m0_f050.yaml` and `dmim_m0_f025.yaml`. Expected ~28, ~31 and ~36 h at
     the epoch cap [Inf: pb-mace A3's 10.10 min per epoch, scaled by the atom count]. They may
     run in parallel (`sequana_gpu`: at most 4 running jobs, pb-mace's included).
     A job cut by the wall time resubmits itself, at most twice (`--max-chain 2`).
- G3 single points (neumann): `python3 src/prep_g3_scan.py --check` prints the frames and
  points; `--layout NODE:PARTITION:NTASKS:CPT` (clean tree) writes `runs/g3-delta-scan/`
  with the label input and the frames of `runs/phase1-labels/`. Submitting is ask-first.
- G3 of a model (SDumont): `mace_eval_configs` on `data/g3-delta-scan/g3_points.extxyz` (job
  script of model 0: `results/g3-m0/job.sbatch`), then `python3 src/g3_report.py --run
  results/g3-delta-scan --model FILE`.
- Test errors, G1 and ID-1 (once, after the three trainings):
  1. Test sets, on the laptop, one VPN at a time (`neumann`, `sdumont`: ssh aliases, adapt):
     ```
     rsync -av --include='phase1-labels-v2/' --include='phase1-labels-im/' \
       --include='*.test.extxyz' --include='MANIFEST.json' --exclude='*' \
       neumann:/home/eudes/dmim-proton-store/data/ ~/dmim-test-sets/
     rsync -av ~/dmim-test-sets/phase1-labels-v2 ~/dmim-test-sets/phase1-labels-im \
       sdumont:/scratch/acmes/eudes.fileti3/projects/dmim-proton-store/data/
     ```
     The sha256 of the two `MANIFEST.json` must be those in `data/model0-train/MANIFEST.json`
     (`datasets`); `src/mlip_errors.py` checks the test files against them.
  2. One `sequana_gpu_dev` job (ask first): all `*.test.extxyz` in one file, evaluated by each of
     the three models with the options of `results/g3-m0/job.sbatch`.
  3. `python3 src/mlip_errors.py --ref data/phase1-labels-v2 data/phase1-labels-im
     --model f100=FILE --model f050=FILE --model f025=FILE` prints the errors, G1 and ID-1.

## Results
- G3, model 0 (job 11804708, 2027-01-01): yes; −0.470 and +0.305 kcal/mol in the 2.65 and
  2.85 Å frames (limit 0.6; `results/g3-m0/`).
- G1, G2, S and ID-1: pending.
