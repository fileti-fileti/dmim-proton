# Journal

Append-only. Newest entry first, directly below the marker line.
Title: `## YYYY-MM-DD — <machine> — <short title>`.

```
## YYYY-MM-DD — <machine> — <short title>
- Goal: ...
- Done: ... (each item with its commit hash and job ID)
- Results: the conclusion and the few numbers that carry it, linked to the doc
- Decisions: proposals with the owner's ok; ADRs added or changed (ADR-0017)
- Problems: what failed, with job IDs and error lines (root cause)
- Next: concrete steps
```

<!-- NEW ENTRIES BELOW -->

## 2027-01-01 — sdumont — Test sets arrived; test-error job queued behind the 50 % training
- Goal: test sets on SDumont; job for the test errors of G1 and ID-1.
- Done:
  - Test sets copied by the owner (neumann → laptop → SDumont): 11 files, 250 frames. Every
    sha256 is the one in its `MANIFEST.json`; those of the two manifests are the ones in
    `data/model0-train/MANIFEST.json`.
  - `runs/test-errors-m0` prepared at `9977b97`: the 100, 50 and 25 % models on all test frames in
    one file, options of `results/g3-m0/job.sbatch`. The job refuses to compute unless the three
    trainings have `DONE`, and writes the sha256 of the models.
  - Job 11804735 (`sequana_gpu_dev`, 1 GPU, 20 min) submitted with `afterok:11804707`; pending.
  - 11804707 running: first epoch done in ~5.9 min, valid force RMSE 20.65 meV/Å, GPU memory
    30,408 MiB. End expected ~06:45 on 2027-01-02 [Inf].
  - Ledger sdumont: 0 rows added; 4 ended jobs outside the project skipped.
- Results: none (no test error computed). In the test set, 170 frames are in G1's pool, 17 of
  them near the transfer.
- Decisions (owner's ok, 2027-01-01): submit 11804735 now, with the dependency.
- Problems:
  - Suite: 307 run, 1 failure (1 skipped): `test_empty_ledger_uses_status_date`
    (`tests/test_session_facts.py:60`) expects `since 2026-`, but it reads the real `CLAUDE.md`, whose
    status date is in 2027 since `9977b97`. Error of the test, not of `session_facts.py`.
    Fixed in `c315da1` (owner's ok): any date accepted; suite 307 run, OK (1 skipped).
  - To watch: if 11804707 fails, 11804735 stays in the queue and needs a cancel; if 11804707 reaches
    the wall time and resubmits itself, 11804735 starts too early, writes `FAIL` without computing
    anything, and is submitted again.
- Next: as the status block (Now). Proposed, not answered yet: draft the gate rule (Im vs MIm).

## 2027-01-01 — sdumont — Model 0 trained, G3 passes; 50 % resumed; test-error script
- Goal: read the three trainings; G3 of model 0; script for the test errors of G1 and ID-1.
- Done:
  - Trainings ended: 11804050 (`dmim_m0-r2`, 100 %) COMPLETED, 150 epochs, 100,380 s; 11804041
    (`dmim_m0_f025`) COMPLETED, 587 epochs, 108,691 s; 11804040 (`dmim_m0_f050`) FAILED (below).
  - Job 11804707 (`runs/dmim_m0_f050-r2`, `sequana_gpu`, 24 h, at `f83f26c`) submitted: the 50 %
    run continued from its epoch-169 checkpoint (`--init-checkpoint`), with the memory fix.
    Checkpoint loaded, initial valid force RMSE 20.65 meV/Å, that of epoch 169. Running.
  - Job 11804708 (`runs/g3-m0-eval`, `sequana_gpu_dev`, at `f83f26c`) COMPLETED, 149 s: model 0
    on the 22 G3 points; registered as `results/g3-m0/` (the 2.3 MB extended XYZ stays in the
    run dir, its sha256 in the registration).
  - `76fccdc`: `src/mlip_errors.py` (+ 12 tests, Python 3.6 and 3.10). Definitions checked on the
    real valid set: its 17 HFSI:DMIm transfer frames all come out near the transfer, and the H+
    count equals the FSI count in every HFSI:DMIm frame. Suite 307 run, OK (1 skipped).
  - Ledger sdumont: 4 rows (11804040, 11804041, 11804050, 11804708; cost unit unknown); 5 ended
    jobs outside the project skipped.
- Results:
  - G3, model 0: yes. 2.65 Å frame (no barrier in R): 10.809 vs 11.279 kcal/mol, −0.470; 2.85 Å
    frame: barrier 6.675 vs 6.371 kcal/mol, +0.305 (limit 0.6). At 2.65 Å the difference comes
    from the repulsive wall (δ ≥ +0.60 Å).
  - Final errors on the valid set (not the test; no claim): force RMSE 18.2 meV/Å (100 %) and
    19.6 (25 %), energy RMSE 2.4 and 2.5 meV/atom; train 16.5 and 15.2 meV/Å.
  - On the 22 G3 points the energy error is a constant offset (RMSE and |mean| equal: 2.65 and
    2.73 meV/atom in the two frames); two frames of one composition only.
- Decisions (owner's ok, 2027-01-01): resume the 50 % run from epoch 169 instead of from zero
  (~12 h instead of ~28 h [Inf]; the job's own wall-time restart does the same); both jobs.
- Problems:
  - 11804040: `torch.cuda.OutOfMemoryError: Tried to allocate 3.56 GiB`, after epoch 169 of 298;
    21.57 GiB allocated, 6.67 GiB reserved but unallocated: fragmentation, as in 11804039. It ran
    without `expandable_segments`; 11804050, with it, ended at a peak of 30,354 MiB.
  - ASE writes `MACE_stress` as `_JSON [[...]]`; the first version of the script could not read
    it. Found on the real G3 output, fixed before the commit.
  - Five test files fail when run alone under `python3 -I` (they need `scripts/` in the path,
    which another test file adds); they pass with it. Not changed.
  - The test sets have not arrived on SDumont (rsync commands in `docs/mlip-validation.md`).
- Next: as the status block (Now): test sets, then the test errors once 11804707 ends.

## 2026-12-31 — sdumont — Memory fix; model 0 resubmitted
- Goal: run model 0 again after the out-of-memory failure of 11804039 (entry below).
- Done: `51541f9`: the job template of `scripts/prep_mace_train.py` exports
  `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True` (+ 1 test; `test_prep_mace_train` 18 OK).
  Job 11804050 (`runs/dmim_m0-r2`, `sequana_gpu_long`, 48 h, at `51541f9`) submitted, pending;
  its config equals that of the failed run.
- Results: none (11804040 and 11804041 past epoch 1, no error at 07:48).
- Decisions (owner's ok, 2026-12-31): the fix; model 0 on `sequana_gpu_long`, whose job limit
  is separate from the 4 of `sequana_gpu` (all in use); 11804040 and 11804041 keep running.
- Problems: none new. Whether the setting is enough shows in the first epochs of 11804050.
- Next: as the status block (Now).

## 2026-12-31 — sdumont — Trainings started (model 0 out of memory); ADR-0110, ADR-0111
- Goal: data check, smoke and submission of model 0 and the learning curve; adopt "empirical
  first"; fix the round-1 rules.
- Done:
  - `git pull --ff-only`: 54 commits, `09662c5` → `328e28d`. `data/model0-train/` (5 files) and
    `data/g3-delta-scan/` (1 file) copied by the owner through the laptop, checksums OK.
    Foundation copied from pb-mace, sha256 as in the doc.
  - Smoke, job 11804032 (`dmim_m0-smoke`, `sequana_gpu_dev`, at `328e28d`): COMPLETED, 595 s,
    `DONE`.
  - Trainings at `dd140b4`, `sequana_gpu`, 48 h: 11804039 (`dmim_m0`) FAILED after 390 s (below);
    11804040 (`dmim_m0_f050`) and 11804041 (`dmim_m0_f025`) running at the end of the session.
  - `8cac138`: empirical-first sources in `docs/background/`. `5041f9d`: ADR-0110. `dd140b4`:
    `docs/new-project.md` follows it. `382fcd2`: ADR-0111 and the round-1 rules in
    `docs/mlip-validation.md`; S of ID-2 amended.
  - Ledger sdumont: file created, 2 rows (11804032, 11804039; cost unit unknown). Skipped
    outside the project: 109 since 2026-12-10. Suite 294 OK (1 skipped), run by file in
    parallel. Glossary: 3 terms, 1 updated.
- Results (tests; no claim touched):
  - Smoke, 1 epoch of the 25 % set: one head, 7 elements, `REF_stress` (Voigt) read in 272/272
    and 114/114 frames; valid force RMSE 258.59 → 86.00 meV/Å, energy RMSE 3.24 → 11.73
    meV/atom (force weight 100; to watch in the full runs); 197 s per epoch with validation,
    ~1.21 s per batch; 30,888 of 32,768 MiB at most (read every 60 s). Expected at the epoch
    cap: ~28, ~30 and ~32 h for 100, 50 and 25 % [Inf].
  - E0s `estimated` are not physical (H +121.6 eV): the compositions do not separate the 7
    elements. No effect on forces or on energies at fixed composition; the model cannot give
    isolated-atom energies.
  - The 1:1 AIMD box is ~20 % too large in volume (HFSI:DMIm at 1.25 g/cm3 against ~1.50 for
    [DMImH][FSI], [4], read from a figure); Na 1:1 ~19 % by additive volumes [Inf] (ADR-0111).
- Decisions (owner's ok, 2026-12-31):
  - ADR-0110, empirical first: supersedes research rule 1 (item 3) of ADR-0017; ID-1 and ID-2
    keep their rules.
  - ADR-0111, round 1: NVT, V0 and 1.05 V0, 8 states (no 1:4 at 350 K), 2 × 100 ps, U 20 and T
    ≤ 20 per state; S of ID-2 read on 2 × 100 ps, before any test error or MLMD was read.
  - Smoke and the three trainings submitted.
- Problems:
  - 11804039: `torch.cuda.OutOfMemoryError: Tried to allocate 3.55 GiB`, in the backward pass
    of epoch 0, before any checkpoint; 21.49 GiB allocated, 6.68 GiB reserved but unallocated.
    Root cause: fragmentation of the PyTorch allocator, not a larger batch (largest pair of
    frames, edges within 6 Å: 93,692 in the 100 % set, 93,564 in the smoke's). Fix proposed,
    not applied: `export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True` in the job template
    of `scripts/prep_mace_train.py`; M4 unchanged.
  - 11804040 and 11804041 run without that setting, with the same risk (11804040 at 31,814
    MiB). An out-of-memory job writes `FAIL` and does not resubmit itself.
  - The agent had said, from the smoke, that batch 2 fits; one epoch of the 25 % set did not
    show the fragmentation.
  - The test sets are not on SDumont (`data/model0-train/` has train and valid only), and no
    script computes the test errors of G1 and ID-1 yet.
- Next: as the status block (Now): the fix and model 0 again.

## 2026-12-31 — neumann — SDumont training steps documented; job path fix; smoke at 1 epoch
- Goal: check that everything the training needs can be read from the repo on SDumont.
- Done:
  - `a22aabf`: "How to run" of `docs/mlip-validation.md` holds the four training steps with their
    commands (data check, foundation, smoke, full runs), what to read from the smoke, the
    expected times and the MACE version; `scripts/prep_mace_train.py` writes the store path
    of `runs/` into the job (new test; no longer a verbatim copy of pb-mace's).
  - Suite 294 OK, run by file in parallel. In a scratch clone, the prep of the smoke and of
    the three full runs worked with the real data and a stand-in foundation file; nothing was
    tested on SDumont.
  - Ledger: 0 rows added; 11 ended jobs outside the project skipped.
- Results: none.
- Decisions (owner's ok, 2026-12-31): smoke at 1 epoch, replacing the 2 epochs of the entry
  below: the job keeps 5 of the 20 min of `sequana_gpu_dev`, setup took ~7.5 min in pb-mace,
  so 2 epochs of the 25 % set would need ~14.8 of 15 min [Inf].
- Problems:
  - The job script used the clone path; `sdumont.yaml` puts the clone in `/prj`, which SDumont
    compute nodes may not mount (pb-mace ADR-0014, not verified). Fixed by the store path.
  - Open risk: batches of up to 1,120 atoms, against ~385 on average in pb-mace A3 on the
    same V100 32 GB; the smoke shows whether memory suffices.
- Next: as the status block (Now); next task on the laptop (data copy).

## 2026-12-31 — neumann — G3 R profiles read and registered; what model 0 training still needs
- Goal: session recap; close the DFT side of G3; list what is missing before the training.
- Done:
  - Job 4866 (`g3-scan`, n12, 112 × 2): COMPLETED 0:0, 2026-12-30 18:34–22:10, 22 of 22
    points, 807.1467 core-h.
  - `data/g3-delta-scan/g3_points.extxyz` (22 points with the R labels, 1.1 MB,
    `SHA256SUMS`), for the model energies on SDumont.
  - `ce5c529`: `results/g3-delta-scan/` (94 files, `--check` OK), with inputs, coordinates
    and `label.out`, so that `src/g3_report.py --run results/g3-delta-scan --model FILE`
    runs on a clone without `runs/`. The report from the registered copy is identical.
  - `4b08746`: `python.conda_sh` in `configs/machines/sdumont.yaml` (value of pb-mace's
    YAML); one line in the Limits of ID-2.
  - Ledger: 1 row (4866); 11 ended jobs outside the project skipped.
- Results (`results/g3-delta-scan/g3-report.txt`; R side of G3 only, ID-2 stays pending):
  - 2.65 Å frame: no barrier in R; quantity E(+0.75) − E(−0.75) = 11.279 kcal/mol.
  - 2.85 Å frame: barrier 6.371 kcal/mol.
  - Outer SCF converged in every point; energy–force mismatch ≤ 0.278 kcal/mol per step
    (warning at 2.0), so no sign of a wrong SCF state.
- Decisions (owner's ok, 2026-12-31):
  - Smoke run with `dmim_m0_f025.yaml` instead of `dmim_m0.yaml`: 2 epochs of the 100 % set
    need ~22 min [Inf], above the 20 min of `sequana_gpu_dev`; the 25 % set needs ~7 min
    plus setup, with the same batch size and largest frame (560 atoms).
  - G3 limit in ID-2: at 2.65 Å the +0.75 Å point is on the repulsive wall (N–H ~0.95 Å).
    The rule is unchanged.
- Problems:
  - Training time is only an estimate [Inf]: pb-mace A3's 10.10 min per epoch scaled by the
    atom count (train + valid) gives ~28, ~31 and ~36 h for the 100, 50 and 25 % models at
    the epoch cap; the smoke run measures it.
  - n10 and n11 still DOWN; no project job is ready for the 224 idle CPUs of n12.
- Next: as the status block (Now).

## 2026-12-30 — neumann — G3 δ scan: rule amended, prep and report scripts, job 4866 submitted
- Goal: prepare and start the G3 single points (M8) while the training waits for SDumont.
- Done:
  - `df45d8a`: `src/prep_g3_scan.py` and its 6 tests; G3 amended in `docs/mlip-validation.md`
    and `docs/claims.md` (ID-2).
  - Job 4866 (`g3-scan`, n12 `EPYC_9734`, 112 × 2; run dir `runs/g3-delta-scan/` at
    `df45d8a`; owner's ok): started 18:34, running at the end of the session.
  - `05b75b2`: `src/g3_report.py` and its 9 tests: R profiles, G3 quantity, energy–force
    check of the SCF state, export for `mace_eval_configs`, verdict from `MACE_energy`.
  - Ledger: 0 rows added; 7 ended jobs outside the project skipped. Suite 293 OK on Python
    3.6 (1 skipped).
- Results: none yet. Frames picked by the M8 rule: `bias-1-4-T/s004700` (window 2.65 Å, R_NN
  2.6499 Å) and `s000500` (2.85 Å, 2.8483 Å). First point (`w2.65/dm075`) ended in 539 s,
  outer SCF converged; its energy was not read against anything.
- Decisions (owner's ok, 2026-12-30, before any G3 point was run): δ range ±0.75 Å instead of
  ±0.6 Å (22 points instead of 18), since ±0.6 Å stops at N–H 1.124 Å in the 2.85 Å frame,
  short of the minimum; when the R profile has no barrier, the quantity is E(+0.75) −
  E(−0.75). R decides which quantity is used, for R and for the model.
- Problems:
  - `src/g3_report.py` was not tested on a real `mace_eval_configs` output (none found under
    `~/pb-mace`); it refuses a file without `frame` or `REF_energy`.
  - Five older test files import `scripts/` through the path other tests set; run one by one
    they need `PYTHONPATH=scripts:src:tests` (the whole suite passes as documented).
- Next: read job 4866 with `python3 src/g3_report.py`; otherwise as the status block (Now).

## 2026-12-30 — neumann — CG relabel accepted; labels v2 and Im extracted; model 0 training data
- Goal: finish the labelling (CG relabel, Im extraction), then prepare the model 0 training.
- Done:
  - Job 4865 (`lab-na-cg`, n12, 112 × 2; run dir at `998f75c`; owner's ok): COMPLETED 0:0,
    07:02–11:19, 958.8444 core-h.
  - `data/phase1-labels-im/` extracted at `998f75c` (jobs 4843–4849, COMPLETED 0:0).
  - `36dc319`: `src/extract_labels.py --relabel` (6 new tests); `data/phase1-labels-v2/`
    written; checksums match.
  - `c305b54`: `src/prep_train_data.py` (M3 split, M5 subsets), `configs/mace/dmim_m0*.yaml`
    (A3 values), `scripts/prep_mace_train.py` and its test (verbatim from pb-mace);
    `data/model0-train/` written at `95c9dea` (85 MB, `SHA256SUMS` checked).
  - `95c9dea`: Phase 1 results and MLIP validation doc (data v2, M5 patience).
  - Ledger: 9 rows (4842–4849, 4865); 17 ended jobs outside the project skipped. Suite 278
    OK on Python 3.6 (1 skipped: ASE).
- Results (`docs/phase1-dataset.md`, Results):
  - CG relabel: method check passes (force RMSE 0.011 and 0.013 meV/Å); 13 of 13 frames
    accepted. 5 of the 6 flagged DIIS labels were on a wrong SCF state (7.3–8.1 eV too
    high, force RMSE 121–188 meV/Å); `na-1-4/s005010` reproduces its DIIS label (+4.8 MAD).
  - Labels: v2 1,291 frames (pool 870, transfer 191, test 230), none failed; Im 140 (70, 50,
    20), none failed. v2 differs from v1 in the 13 frames only.
  - Model 0 data: train 1,067 / 537 / 272 frames (100 / 50 / 25 %) at 150 / 298 / 587
    epochs; valid 114; no test frame.
- Decisions (owner's ok, 2026-12-30): `--relabel` and a new v2 dir (v1 kept, the relabel's
  reference); M5 amended before any training: patience/scheduler_patience 40/10, 80/20,
  160/40 at 100, 50, 25 %, since MACE counts them in epochs.
- Problems:
  - n10 and n11 DOWN in Slurm ("Not responding", 2026-12-26T11:42:34), also n01–n06 and
    n08; `scripts/idle_nodes.py` does not report down nodes. Cause unknown.
  - `prep_label_retry.py --compare` still prints "option B"; superseded by the CG relabel
    rule (2026-12-24).
- Next: as the status block (Now).

## 2026-12-24 — neumann — Phase 1 labels extracted; slow DIIS Na labels on a wrong SCF state; Im labels; MLIP validation doc
- Goal: recap; label extraction; the stalled Na frames; fill the idle nodes; the MLIP
  validation doc.
- Done:
  - `daf93ea`: `src/extract_labels.py` (+ 18 tests); `data/phase1-labels/` written: 29
    extxyz files + `MANIFEST.json`, 1,284 frames, ASE 3.28 reads all, checksums match.
    `1a2474c`: Phase 1 doc, labels ended and extraction.
  - `04b34f0`, `bcd78ac`: CG retest (`inputs/labels/label_na_cg.inp`,
    `src/prep_label_retry.py`, 14 tests) and its rule; job 4842 (n12, 112 × 2) submitted
    08:21 (owner's ok).
  - `e6f6f33`, `d30fc51`, `ed3b73e`: Im 1:4 label prep (`src/prep_labels_im.py`, 7 tests),
    ADR-0108, Phase 1 doc; jobs 4843–4849 (n09: 4843, 4846, 4849; n10: 4844, 4847; n11:
    4845, 4848) submitted 08:37 (owner's ok).
  - `b270321`: `docs/mlip-validation.md` (M1–M8 fixed), ADR-0109, claims ID-1 and ID-2
    (pending).
  - `c465ee7`, `2b88986`: CG relabel (`src/prep_label_cg.py`, 10 tests) and its rule; not
    prepared yet (it reuses job 4842's frames).
  - Ledger: 32 rows (4797–4814, 4824, 4827–4839, all COMPLETED 0:0); 1 ended job outside
    the project skipped. Phase 1 labels (4704–4839): 79,769.4751 core-h over 136 jobs; Na
    chunks 4797–4814: 29,595.0043. Suite 245 OK on Python 3.6 (1 skipped: ASE).
  - Glossary: 3 terms (energy screen, method check, wrong SCF state).
- Results:
  - Phase 1 labels: 1,278 of 1,285 frames ended; 7 NaFSI frames aborted at OUTER_SCF
    MAX_SCF 200, all on n12 (`na-1-1/` s014343, s019013, s028355, s035945, s065202,
    s065702; `na-1-8/s023590`). Extracted: pool 865, transfer 191, test 228.
  - The 7 spent 1,915–2,175 inner steps in the steepest-descent fallback of OT DIIS; the
    slow converged Na frames 665–2,071 (80–196 outer iterations); a normal frame 0.
  - CG retest, consistency frame: `na-1-4/s019410` converged in 13 outer iterations (80.4
    core-h) 7.547 eV (0.2773 Ha) below its DIIS label, force RMSE 149.3 meV/Å; the DIIS
    label lies +9.88 eV from the na-1-4 median (neighbours −0.17 to +1.84 eV), the CG
    energy +2.33 eV. By the fixed rule option A fails on this frame; its premise (a
    converged DIIS label is the right state) is refuted.
  - Energy screen (> 4 robust MAD; threshold chosen after these numbers): no H+ frame;
    6 NaFSI frames (`na-1-1/s010256`, `na-1-4/s005010`, `na-1-4/s019410`,
    `na-1-4/s064834`, `na-1-8/s005604`, `na-1-8/s063081`); they stay out of training.
  - Im 1:4 prep: 36 Im, 72 N sites, 45 N–H; 80 transfer candidates, 50 kept; 140 frames,
    none dropped by the filter.
  - n09: job 4818 ran 16:06:08 there and completed.
- Decisions (owner's ok, 2026-12-24): extraction format (REF_ keys, ASE units and stress
  sign); CG retest option A and its stop rule; D7 = ORCA DLPNO-CCSD(T)/def2-TZVPP
  (ADR-0108); Im 1:4 labels now, Phase 1 protocol, census with every N–H and every Im N;
  MLIP validation M1–M8, D6 for model 0 (ADR-0109); CG relabel rule (method check on 2
  normal frames, 13 frames, 4 MAD or DIIS reproduced); M9: SDumont only (RTX PRO 4500
  not available). Li/K stay in P3 (agent's assessment; D1 unchanged).
- Problems:
  - Slow OT DIIS NaFSI frames reach a higher SCF state; root cause unknown. The agent's
    earlier proposal (outer cap 60 on Na) would have dropped 3 converged frames, whose
    labels are now suspect anyway.
  - A Bash call with `rm -rf` was denied by the permission rules (not needed; rerun
    without it).
  - The session's waiter for 4842 was stopped at the end; the lab-na-cg submission moves
    to Now.
- Next: as the status block (Now).

## 2026-12-21 — neumann — Phase 1 labels: 700/1,285 frames ended; Na frames stall in the outer SCF
- Goal: recap and assessment of the Phase 1 label jobs 4772–4839 (owner: assessment only).
- Done: no commit before this one; no job submitted or cancelled. Ledger: 38 rows (4747, 4748
  and 36 of 4772–4839, all COMPLETED 0:0, 31,018.27 core-h); 0 ended jobs outside the project
  skipped. Glossary: 1 term (stalled frame).
- Results (2026-12-21 16:07 -03):
  - Frames ended: H+ 680/925, Na 20/360 (plus the 6 reused); 0 H+ frames failed, 1 Na frame
    failed. Ended frames: median 5 outer SCF iterations (max 32 for H+, `seed-1-8/s000980`;
    47 for Na, `na-1-1/s010256`).
  - Core-h per H+ frame (ledger cost / chunk frames, completed jobs): n12 median 38.3 (25 jobs),
    n11 53.0 (4), n10 74.9 (4), n09 76.6 (3). Ledger total of the Phase 1 labels (4704–4839):
    31,187.95 core-h.
  - Projection [Inf]: ~61,000 core-h in all, above the 50,768 upper bound (which priced every
    frame at the n12 rate), plus ~1,260 per stalled Na frame; H+ on n09–n11 ~44 h more, Na on
    n12 ~30 h if none stalls. n09–n12 fully allocated, no drain or reservation (`sinfo`).
- Decisions: none.
- Problems:
  - Stalled Na frames: `na-1-1/s019013` (job 4798) ran 201 outer SCF iterations, RMS gradient
    ~1e-6 against EPS_SCF 1e-7, and CP2K aborted ("SCF run NOT converged. To continue the
    calculation regardless, please set the keyword IGNORE_CONVERGENCE_FAILURE", qs_scf.F:605)
    after 20,226 s (~1,258 core-h at 224 CPUs); the job logged `FAILED (exit 1)` and went on
    to `s019597`. `na-1-1/s014343` (job 4797) was at outer iteration 107 after 3.0 h, same
    pattern. 2 of 22 Na frames vs 0 of 680 H+. Root cause unknown [Inf: gradient floor just
    above EPS_SCF].
  - A failed frame has no `PROGRAM ENDED AT`, so a resubmitted chunk reruns it from the ATOMIC
    guess. The abort box overwrote the first lines (CP2K header) of its `label.out`.
  - The status-block bound "<= 50,768 core-h" priced all frames at the n12 rate; replaced in
    the status block by the measured total and the projection.
- Next: owner's decision on the Na outer SCF cap and on the stalled frames; label extraction
  script + tests (converged check, list of FAILED frames); watch 4797–4839.

## 2026-12-19 — neumann — Phase 1 label prep; 68 label jobs running (stdin fix)
- Goal: `src/prep_labels.py` + tests, run form and node layouts, then the Phase 1 label jobs.
- Done: `2fc5910`: `src/prep_labels.py`, `inputs/phase1-labels/job.sh`, 21 tests. `--check`
  (`logs/prep_labels_check_20261219_192431.log`, ~3.3 min), then the prep at `2fc5910`
  (`logs/prep_labels_20261219_192811.log`) wrote `runs/phase1-labels/`; all 1,291
  `label.inp` byte-equal to `inputs/labels/`; `cp2k.psmp --check` SUCCESS on one input per
  source (13). Jobs 4704–4771 submitted (68 chunks, `submitted.tsv`); 4704 and 4705 ended
  after one frame each (Problems); 61 pending jobs cancelled (owner's ok). `c62dda4`: fix +
  regression test (fails on the old template; suite 196 OK). Job scripts regenerated from
  the fixed template (`RUN_INFO.json` `jobs_regenerated`); the 68 chunks resubmitted as
  4772–4839 (`submitted-2.tsv`; 4774, 4775, 4815, 4816, 4817 with `afterany` on 4706, 4707,
  4747, 4748, 4749, still running their first frame). Checked on the cluster: 4772 skipped
  `s001900`, ran `s002000` (start 1797720746, end 1797721369) and started `s002100`.
  `docs/phase1-dataset.md`: filter thresholds, run form, prep results (diff shown). Ledger:
  66 rows (4704, 4705, 4706, 4707, 4749 COMPLETED, 169.68 core-h; 61 CANCELLED, 0); 0 ended
  jobs outside the project skipped. Glossary: 2 terms.
- Results:
  - Selection: 870 pool, 230 test, 191 transfer frames (candidates: 300 K 1:4 62, 1:8 24;
    400 K 1:4 52, 1:8 28; 1-4-A 18, 1-4-B 19, 1-8-A 2); none dropped by the physical filter;
    topology matched the formula in all 13 sources; no duplicate step in any source; 6 frames
    reused (F1–F6, `label.out` byte-equal to `R.out`). 1,285 frames in 68 chunks
    (n12 43, n09 9, n10 9, n11 7; NaFSI on n12 only). Upper bound 50,768 core-h
    (925 × 34.60 + 360 × 52.12); estimated wall ~3.2 days [Inf: old-node rate taken as
    1.59× slower per core, from the 400 K 1:1 AIMD].
  - First frames (one per job, ledger): n12 112 × 2 29.56–36.71 core-h; n11 48 × 2
    `seed-1-1/s000100` 1,442 s, 38.45 core-h.
- Decisions (owner, 2026-12-19): physical filter thresholds (S–F 2.0, S–N 2.0, S–O 1.8,
  C–N 1.8, C–C 1.8, C–H 1.4 Å; H within 1.6 Å of a heavy atom; no pair < 0.8 Å), before any
  selection; run form: chunks of ≤ 20 frames, ATOMIC guess, ended frames skipped
  (wavefunction reuse not adopted); layouts n12 112 × 2 (two jobs), n09 and n10 64 × 2,
  n11 48 × 2 ("aprovo"); submission ("sim, ocupe todos os nós"); doc diff ("aplica o diff");
  fix, cancel of the pending jobs and resubmission ("aplica o diff e resubmete").
- Problems:
  - 4704 and 4705 COMPLETED after the first frame of their 18-frame chunks
    (`slurm-lab-seed-1-1-02-4704.out`: `seed-1-1/s001900 end`, then `Finished`). Root cause:
    OpenMPI `mpirun` forwards stdin to rank 0 and swallowed the chunk list the `while read`
    loop read on stdin (the Phase 0a template used a `for` loop). Fixed by reading the chunk
    on fd 3 (`c62dda4`). The pending jobs held the old script (Slurm copies it at submission).
  - Transfer subset 191 against the ~100 expected: the estimate counted the 400 K census
    only; within the 350 cap.
  - The agent's first `cp2k.psmp --check` loop printed no SUCCESS line because of `module
    purge` in its shell; rerun without it: SUCCESS on all 13.
- Next: [neumann] watch 4772–4839; resubmit a chunk whose job dies; label extraction script
  + tests (energy, forces, stress, dipole, charges; converged check) before the jobs end.

## 2026-12-19 — neumann — Phase 0a closed (label input R); frame selection; label inputs
- Goal: R′ report and label input; Phase 1 frame selection; close the 2026-12-17 leftovers.
- Done: the 2026-12-17 end-of-session edits were found uncommitted and committed as
  `7b46b1b` (owner's ok), then pushed. R′ report (`src/label_test_report.py --ref Rp`, at
  `7b46b1b`) registered as `results/phase0a-label-settings-rp/` (`--check` OK), Phase 0a doc
  Results (`c5142a4`). `9babf67`: frame selection in `docs/phase1-dataset.md` (50 fs grid;
  300 K and legacy-Na splits; transfer subset; learning curve) and the Later line of the
  MLIP validation doc. `96946d2`: `src/write_label_input.py`, `inputs/labels/label_hplus.inp`
  and `label_na.inp`, 6 tests; their FORCE_EVAL equals that of `runs/phase0a-labels/F1/R.inp`
  and `F8/R.inp`; `cp2k.psmp --check` SUCCESS on both with the F1 and F8 geometries. Suite
  174 OK. Job 4685 (Im 1:4 seed) COMPLETED 2026-12-19 12:50:35, exit 0:0 (EQUIL 5,000 and
  PROD 10,000 steps, `PROGRAM ENDED` in both, mean T 300.1 and 299.4 K, no "not converged",
  no duplicate PROD step); `docs/phase0b-seeds.md` updated. Ledger: 1 row (4685, 6,844.3733
  core-h); 19 ended jobs outside the project skipped (pb-mace, zn-proton). Glossary: 4 terms.
- Results:
  - R′ report (ADR-0107 rule): only R passes, so the label input is R = TZV2P-MOLOPT-GTH
    600/60 Ry. Force RMSE against R′, all atoms: S0–S2 75.12–167.60, S3–S4 28.34–60.10,
    R 5.93–11.67 meV/Å; R |ΔΔE| ≤ 0.024 meV/atom; reference check still fails on F8
    (20.407). Reported: ΔP of R vs R′ −0.114 to −0.369 GPa; Na force RMSE on F8, R 37.71,
    S0 1,152.35 meV/Å. Cost R 34.60 core-h per frame (F1–F7) and 52.12 (F8), 112 × 2,
    ATOMIC guess. Details in `docs/phase0a-label-settings.md`, Results.
  - Frame selection: 1,100 uniform frames (870 pool, 230 test) plus a transfer subset of at
    most 350 (expected ~100); upper-bound cost 56,477 core-h (~47,800 expected).
- Decisions (owner, 2026-12-19): commit and push of the 2026-12-17 files; frame selection
  (50 fs grid, 300 K split as the 400 K one, legacy Na 120 per box from the paper-1
  production, clusters and conformers after model 0's validations, reuse of the F1–F6 R
  outputs); transfer subset and learning curve ("ok, inclua essas mudanças", after the
  agent showed the 50 fs grid thins the |δ| < 0.1 Å census bins to ~6 frames in 1:4 and ~3
  in 1:8); label inputs as two variants of setting R.
- Problems:
  - The 2026-12-17 end-of-session commit and push were interrupted ("Tool permission stream
    closed before response received"); the edits stayed uncommitted until `7b46b1b`.
  - The R′ report first refused to run on that dirty tree ("refusing: uncommitted changes").
  - The owner asked for the "Research protocol: empirical first" section of
    `~/.claude/CLAUDE.md` and pb-mace ADR-0027: neither exists on neumann (global file of
    2026-12-10; pb-mace ADRs end at 0026, clone at `0a67965`, not fetched). They live on
    SDumont; the owner's SDumont session will copy them into this repo.
  - n09–n12 idle the whole session (hook alert); no job was ready to submit.
- Next: [neumann] `src/prep_labels.py` + tests, run form and layouts for the owner's ok,
  then the label jobs. Alignment ADR once the SDumont copy reaches `origin`.

## 2026-12-17 — neumann — R′ round ended; ledger
- Goal: recap after the R′ round; close the day.
- Done: `/start-session` (read-only; clone in sync with `origin`, no pull). No code
  commits. Ledger: 8 rows added (4677–4684, 953.2801 core-hours in all); 10 ended jobs
  outside the project skipped (work dirs under `zn-proton-store` and `pb-mace-store`).
  Nothing registered: the R′ report has not run.
- Results:
  - R′ jobs 4677–4684 (n09, 64 × 2): COMPLETED, exit 0:0, ended 07:37–14:27. The 8
    `Rp.out` hold `PROGRAM ENDED`, no "not converged" and no WARNING line; `.err` empty.
    CP2K timer 2,250.982 s (F1) to 4,854.098 s (F8). Only completion was checked; no R′
    number has been compared with the other settings.
  - Job 4685 (Im 1:4 seed, n10): EQUIL step 4,102 of 5,000 at 22:57 (T 312.7 K at that
    step); GEO ended 08:52.
- Decisions: none.
- Problems: none.
- Next: R′ report (`src/label_test_report.py --ref Rp --out runs/phase0a-labels/report`),
  register `results/phase0a-label-settings-rp/`, label input in `inputs/labels/` and its
  cost per frame to the owner; watch 4685 (EQUIL → PROD).

## 2026-12-17 — neumann — R′ running; ADR-0107; continuation cap; Im seed submitted
- Goal: Phase 0a R′ round, stress decision, continuation fix, Im 1:4 seed.
- Done: `2dfc713`: `src/prep_ref_prime.py` + 5 tests; R′ inputs in F1–F8 (`Rp.inp` differs
  from `R.inp` only in CUTOFF 800 and its header; `cp2k --check` SUCCESS × 8); jobs
  4677–4684 (n09, 64 × 2) submitted (owner's ok), 4677 running from 07:00, 4678–4684
  queued. `f94a358`: ADR-0107; `src/label_test_report.py` `--ref Rp` and
  `STRESS_IN_RULE = False`, written before any R′ output was read; Phase 0a doc (status,
  P sign, reading points, amendment, results); ADR index. `e541b22`: MAX_STEPS = STEPS + 1
  in the seed, 400 K and bias continuation templates + `tests/test_md_continuation.py`;
  `cp2k --check` SUCCESS on a filled 400 K PROD-cont and a BIAS-cont with real restarts.
  `516e160`: `src/swap_na_h.py` `--base Im`, `src/prep_seed_runs.py` `im-1-4`, tests;
  `data/legacy-inputs/paper1-final-frames/im-1-4.xyz` (+ `SOURCE.txt` and manifest lines,
  `sha256sum -c` OK); `runs/phase0b-seeds/hfsi-im-1-4` (GEO and EQUIL `cp2k --check`
  SUCCESS); job 4685 (n10, 64 × 2) submitted 07:22 (owner's ok), GEO_OPT at optimization
  step 1 after ~3 min, empty `.err`. Suite 168 OK. Ledger: 0 rows; 5 jobs outside the
  project skipped.
- Results:
  - CP2K 2024.1 toy check (27 Ar, FIST, headnode): continuation from step 4 with STEPS 10
    ran to step 14 (4661 reproduced); fresh STEPS 10 + MAX_STEPS 10 ended at step 9; with
    MAX_STEPS 11 the fresh run ended at 10 (same energy as the plain run, −0.025947568) and
    the continuation from step 4 ended at 10 with that same final energy.
  - Swap: the new code reproduces the three DMIm `seed.inc` byte for byte. Im 1:4: 9 Na → H,
    Na–N3 2.23–2.77 Å, closest new-H contact 1.71 Å (H).
- Decisions (owner, 2026-12-17): ADR-0107 (forces and ΔΔE decide the label setting; stress
  reported; production NVT at the experimental density, NPT only after a stress check;
  TZV2P cost accepted); R′ on n09 at 64 × 2; continuation cap MAX_STEPS = total + 1; Im 1:4
  seed on n10 at 64 × 2.
- Problems:
  - CP2K 2024.1 MAX_STEPS N stops at step N − 1, so the cap is total + 1 (tested above).
  - The legacy NaFSI:Im trajectory writes the element as NA; the swap now reads symbols
    case-insensitively.
  - In the first part of the session the agent called the n10/n11 layouts unknown; the
    seed table already had them (n10 64 × 2: 2910, 4618; n11 48 × 2: 2920, 4620).
  - A scratch cleanup with `rm -rf` was denied by the permission rules; the toy runs used
    separate project names instead (nothing deleted).
- Next: when 4677–4684 end, `src/label_test_report.py --ref Rp`, register
  `results/phase0a-label-settings-rp/`, label input in `inputs/labels/`, its cost to the
  owner; watch 4685.

## 2026-12-17 — neumann — Phase 0a report: no setting passes; 4661 overran PROD
- Goal: Phase 0a (i) report (`src/label_test_report.py`), run it on F1-F8, register it.
- Done: `/start-session`: in sync with origin; 4662-4669 COMPLETED (50/50 outputs ended, no
  SCF failure, empty `.err`); 4661 NODE_FAIL. `43156fb`: `src/label_test_report.py` + 28
  tests (suite 146 OK on Python 3.6); parse check of the 50 real outputs (block counts only)
  before the run. Report run at `43156fb` (clean tree) into `runs/phase0a-labels/report`;
  registered `results/phase0a-label-settings/` (2 files, checksums OK), `f6697ac`. Ledger:
  9 rows (4661-4669); 5 ended jobs outside the project skipped (zn-proton, pb-mace).
- Results (`results/phase0a-label-settings/phase0a-report.txt`; benchmark, no claim):
  - Rule against R: S0-S4 all FAIL. Reference check S3 vs S4 FAIL: |dP| 0.191-0.246 GPa on
    F1-F8, F8 force RMSE (all atoms) 20.407 meV/A. Verdict: no label input; per the doc,
    R' = TZV2P 800/60 Ry on every frame becomes the reference, R joins the candidates.
  - Force RMSE vs R, all atoms: S0-S2 74-166 meV/A, S3-S4 26-56; transferable H + N3:
    S0-S2 44-93, S3-S4 20-35. Cutoff barely moves forces; the basis dominates.
  - |ddE| <= 0.158 meV/atom for every setting and pair.
  - dP: 450 -> 600 Ry at fixed basis (S1 -> S2, S3 -> S4) moves P by +0.19 to +0.25 GPa;
    within a box dP is nearly the same on every frame [Inf: an offset per cell and setting].
  - Stress check PASS: numerical - analytical diagonal +0.0011/+0.0013/+0.0012 GPa.
  - F8 Na force RMSE vs R (not in the rule): S0 1,152.81, S1 152.89, S3 154.98, S2 10.26,
    S4 5.42 meV/A. D3 on Na: Na 16.35, O/N first shell 7.28, all 10.83 meV/A; dP -0.0760 GPa.
  - Cost, core-h per frame (mean F1-F7): S0 3.43, S1 4.70, S2 5.06, S3 22.05, S4 30.99,
    R 34.60. Phase 0a jobs 4662-4669: 881.3 core-h (ledger).
- Decisions (owner, 2026-12-17, before the report was run; docstring of
  `src/label_test_report.py`): dsigma_ij in the rule = off-diagonal elements; P = +tr/3 of
  the CP2K tensor (the doc's −tr/3 has the opposite sign; the rule uses |dP|); F8 subset =
  N3 atoms, Na RMSE not in the rule; cost = CP2K timer x 224 CPUs, mean F1-F7; reference
  check = the whole rule on S3 vs S4; cost tie within 10 % -> cheapest DZVP-MOLOPT-SR.
- Problems:
  - 4661 (400 K 1:1, n12) NODE_FAIL at 2026-12-16T22:08:55, PROD step 15,065. Root cause
    of the overrun: `PROD-cont.inp` restarts the counters (EXT_RESTART default) with STEPS
    10000, and CP2K ran 10,000 steps from STEP_START_VAL 5,503 (`MD_PAR| Number of time
    steps 10000`, first step 5,504): target 15,503, not 10,000. Steps 0-10,000 complete;
    5,065 steps beyond the protocol, 27,417 s of step time x 224 CPUs = ~1,706 core-h
    (4661 total 3,268.97). Same pattern in `src/prep_400k_runs.py`, `src/prep_seed_runs.py`.
    Not resubmitted (`job.sh` would continue); steps > 10,000 out of the pool.
  - Na at 350/40 Ry (S0 = the paper-1 AIMD setting, BLYP-D3 with D3 on Na there;
    `docs/legacy-data.md`): 1,152.81 meV/A Na force RMSE vs R on one frame [Inf: semicore q9
    needs a high cutoff]; open for the owner.
- Next: owner's call on R' (node, layout); R' inputs + tests; fix the continuation inputs;
  doc update (P sign, reading points, results).

## 2026-12-16 — neumann — 4648 moved to n12; Phase 0a doc, ADR-0106; label test submitted
- Goal: close the 2026-12-15 session; Phase 0a (i) doc, inputs and runs.
- Done: `/start-session` found 2026-12-15 not closed: push of 9 commits
  (`b132ec2..b00f9bf`); closing commit `7334e91` (ledger 4648-4654, toy result), pushed.
  Job 4648 (400 K 1:1, n09, 64 x 2) cancelled at PROD step 5,503 after 1-22:01:45 (owner's
  ok) and continued from `PROD-1.restart` as 4661 (n12, 112 x 2, same `job.sh` with sbatch
  flags): restart, `.ener` and positions aligned at 5,503; resumed at 5,504 with no
  duplicate frame; 5.4 s/step vs 15.0 on n09. `4372162`: `docs/phase0a-label-settings.md`
  (approved), ADR-0106, ref [36] (Crossref-checked; PDF in `data/background/papers/`).
  `62b3afe`: `src/prep_label_test.py` + 14 tests, `inputs/phase0a-labels/`; run dirs
  `runs/phase0a-labels/F1`-`F8` at `62b3afe`, 50 inputs pass `cp2k.psmp --check`. Jobs
  4662-4669 (F1-F8, n12, 112 x 2) submitted 08:17 (owner's ok): 4662 running, its S0
  ended in 50 s with energy, forces, stress, dipole and both charge sets printed;
  4663-4669 pending (n12 full).
- Results: none (Phase 0a output not read; its rule was fixed first).
- Decisions (owner, 2026-12-16): move 4648 to n12 at 112 x 2; Phase 0a doc approved
  (settings S0-S4 and R, TZVP 450/600 added to the BRAINSTORM grid; frames F1-F8; rule;
  stress check; print keys; EPS_SCF 1e-7); ADR-0106 (D3 off for every pair with a metal
  cation, after ref [36]).
- Problems: the 2026 NaFSI reruns at the AIMD settings average −27.3/−16.3/−16.8 kbar
  (1:1/1:4/1:8; `~/aveiro/DMim/{11,14,18}/PRODUCTION.out`) [Inf: Pulay stress], so stress
  labels depend on Phase 0a. `BASIS_MOLOPT` has no TZVP/TZV2P for Na: Na stays at
  DZVP-MOLOPT-SR (residual risk in the doc). n09 and n11 idle: nothing ready for them.
- Next: `src/label_test_report.py` + tests; read Phase 0a when 4662-4669 end; watch 4661.

## 2026-12-15 — neumann — Toy check passed; dimer census; four biased runs done
- Goal: toy check of the R_NN restraint, `prep_bias_runs.py`, then the biased runs.
- Done: `b4e588f` toy check (inputs, prep, R_NN reader, tests), job 4650 (n12, 112 x 2,
  27 min); `665fc7e` ADR-0105; `4fbe6aa` dimer census rule + script, `9626ace`/`ece23e8`
  census registered (0.1 A scan); `5346c9a` training windows after the census; `4a0d393`
  census outcome; `0237187` `src/prep_bias_runs.py` + tests; `b00f9bf` pair-selection
  decisions. Biased runs submitted at `b00f9bf` (n12, 112 x 2, two at a time): 4651 1-4-A,
  4652 1-4-T, 4653 1-4-B, 4654 1-8-A, all COMPLETED 0:0 by 2026-12-16 03:17, 5,000 steps,
  PROGRAM ENDED, empty .err. 4649 (400 K 1:8) COMPLETED 0:0 2026-12-15 09:37.
  Session closed on 2026-12-16 (push of the 9 commits, ledger, `results/phase1-toy-rnn/`).
- Results: toy check passed; census: no run dropped, δ covered in 1:4 and 1:8
  (`docs/phase1-dataset.md`, Results). Biased-run output not analysed.
- Decisions (owner, 2026-12-15): ADR-0105; census rule; toy readout changed before the
  run; training windows on a 0.2 A grid from the first uncovered R_NN; 1-8-A 4.3 and
  1-4-B 4.6 dropped; 1-4-B excludes the 1-4-A pair atoms; δ test and δ run dropped.
- Problems: biased runs took 30,592-32,964 s each vs [Inf] 6-7 h in the doc (two
  112 x 2 jobs sharing n12). Session not closed on 2026-12-15.
- Next: Phase 0a (i); watch 4648.

## 2026-12-14 — neumann — Recap; 4648 and 4649 progress
- Goal: session recap after the SDumont session; check the 400 K jobs.
- Done: `/start-session`: fast-forward pull `072f6b8..09662c5` (SDumont end-of-session:
  machine tags, skills). Jobs read from their run dirs at ~1 h elapsed, no ABORT/ERROR
  lines, empty `slurm-*.err`: 4648 (1:1, n09, 64 x 2) EQUIL step 251/5000, mean 16.04
  s/step over the last 100 steps, T 390-396 K; 4649 (1:8, n12, 112 x 2) EQUIL step
  567/5000, 5.72 s/step. EQUIL 5,000 + PROD 10,000 steps: [Inf] ~67 h for 4648, ~24 h for
  4649 (the 2026-12-14 entry expected [Inf] ~34 h). Ledger: 0 rows added, 8 ended jobs
  outside the project skipped. No commit besides this entry.
- Results: none.
- Decisions: none.
- Problems: the toy-check task says "free half of n12", but n12 is full (4649 + hvr-c
  4643/4644, outside the project); no CPU free on n09-n12 (`idle_nodes.py`).
- Next: [neumann] toy-check inputs (no submit), `src/prep_bias_runs.py` + tests, Phase 0a
  (i); watch 4648 and 4649.

## 2026-12-14 — sdumont — Clone checked; machine tags on tasks
- Goal: check the SDumont clone; how labelling (neumann) and training/MLMD (SDumont)
  interact, and how the agent tells the owner when to switch machines.
- Done: clone check on sdumont17, read-only: `git fsck --full` clean (309 objects, 1
  pack); `main` = `origin/main` = GitHub `main` = `072f6b8` (`git ls-remote` through the
  `github-dmim-proton` alias); tree clean; `core.hooksPath=.githooks`, `pre-commit`
  executable; `data`, `runs`, `logs` resolve to
  `/scratch/acmes/eudes.fileti3/projects/dmim-proton-store/` (empty) and are ignored;
  `machine_config.py detect` -> sdumont, `validate` OK (both YAMLs); `session_facts.py`
  reads every section; git identity set. No `template` remote (lab-template only on
  neumann; ADR-0012 TODO). Explained the neumann <-> SDumont cycle: labels, dataset and
  every single point on neumann; training, MLMD and frame selection on SDumont; data
  through the laptop in packages with a sha256 manifest; text through GitHub; SDumont
  products copied back (purge unknown). Machine tags: rule in `CLAUDE.md` Workflow,
  status lines tagged, `/start-session` and `/end-session` skills. Ledger sdumont: first
  `add` (`--since 2026-12-10`), 0 rows added (no file written), 16 ended jobs outside the
  project skipped. Glossary: 1 term. Tests: 68 OK (`python3` 3.6.8). Commit: this entry.
- Results: none.
- Decisions (owner, 2026-12-14):
  - Machine tags: every Now/Later line starts with `[neumann]`, `[sdumont]`, `[laptop]`
    or `[any]`; `/start-session` says "Nada acionável aqui; próxima tarefa em <machine>:
    <task>" when nothing can be done on its machine; `/end-session` names where the next
    task runs ("Aprovo a etiqueta e o aviso"; diff: "aplica e /end-session"). Why: each
    agent session sees only its machine and the agent's memory is per machine; the repo
    through GitHub is the only shared state. `[any]` (docs only) was added by the agent
    in the diff and flagged before the ok. Candidate for lab-template.
  - Owner agreed that no labels exist yet (AIMD geometries only): the first model needs
    Phase 0a (i) and the Phase 1 labels (ADR-0104).
  - Owner's clarification: after V1, the model is tested for holes and frames from a
    preliminary MLMD are labelled to fill them. That is the validation-driven correction
    of ADR-0103 (at most two; BRAINSTORM §8), not active learning; the agent had called
    it AL and withdrew it. More than one model to explore in that MLMD (owner recalls it
    from a neumann chat; not in the repo) does not conflict with ADR-0103, which excludes
    committee uncertainty in production MLMD only; the frame choice (spaced frames or more
    than one model) is fixed in the MLIP validation doc before the run.
- Problems: `cp` on SDumont is aliased to `cp -i`; the first copy of the tagged files
  overwrote nothing (no tty), seen in an empty `git diff --stat`; redone with
  `command cp -f`.
- Next: [sdumont] `sdumont.yaml` `unknown` fields (owner's setup outputs); [neumann] watch
  4648 and 4649, toy check, `src/prep_bias_runs.py`, Phase 0a (i).

## 2026-12-14 — neumann — Seeds and 400 K 1:4 done; ADR-0104; 400 K 1:1 and 1:8 running
- Goal: session recap; fill the idle nodes; recap of the plan and the dataset; label route;
  how to sync with SDumont.
- Done: `/start-session`: jobs 4618-4620 (seeds 1:1, 1:4, 1:8) and 4622 (400 K 1:4)
  COMPLETED, exit 0:0, `PROGRAM ENDED`, PROD 10,000 steps (5 ps) each, no ABORT/ERROR
  lines; 4622 ran 62,166 s and wrote `PROD-frc-1.xyz`; 4619 ran 269,571 s on n09 unkilled.
  ADR-0104, `docs/phase1-dataset.md` (Sources, label note, toy check, residual risks),
  ADR-0103 status line, ADR index, status lines (`f96d9f4`). Run dir
  `runs/phase1-400k/hfsi-dmim-1-1` at `f96d9f4` (batch, n09, 64 MPI x 2): `start.inc`
  byte-identical to the seed 1:1 `coords.inc`, `force_eval.inc` to the seed's, EQUIL/PROD
  inputs to the 400 K 1:4 run; job 4648 submitted 2026-12-14 09:31, running. Run dir
  `runs/phase1-400k/hfsi-dmim-1-8` at `f96d9f4` (EPYC_9734, n12, 112 MPI x 2, the layout
  of the owner's `~/prussian-blue/cubo/dataset/cubo222/submit_FM_test.sh`), same checks;
  job 4649 submitted 2026-12-14 09:42, running beside hvr-c 4643/4644 (outside the
  project; Slurm `CR_CORE`, so `--mem=0` does not block it). BRAINSTORM §8: MLMD-frame
  force test. Glossary: 2 terms. Ledger: file created, 4 rows added (4618, 4619, 4620, 4622),
  199 ended jobs outside the project skipped. Tests: 68 OK (`/usr/bin/python3` 3.6.8).
  SDumont clone: steps given to the owner (deploy key, ssh alias, clone, store symlinks,
  checks), not run yet.
- Results: none registered (dataset runs; no output analysed).
- Decisions (owner's ok, 2026-12-14):
  - ADR-0104: every label is a CP2K single point with forces, stress, dipole and charges;
    AIMD supplies geometries only ("sim, concordo com a mudança"; diff: "sim, aplica").
    Agent's correction: the δ test reads positions, so the forces print of the biased runs
    serves no step of the plan; kept as approved (disk only).
  - 400 K 1:1 on n09 with 64 x 2 ("sim, commita e submete o 1:1 no n09"); 400 K 1:8 on n12
    with 112 x 2 now instead of 224 x 2 after the hvr-c jobs end ("sim, submete agora o 1:8
    no n12 com 112×2"); expected [Inf] ~34 h vs ~17 h, but half of n12 would sit idle ~7 h.
  - MLMD-frame force test in the P1 validations: single points on well-separated frames
    after ~1 ns of MLMD at DMIm H+ 1:2, 1:4, 1:8 and Na 1:4, 300 K, error vs the held-out
    AIMD test; if it rises, those frames are a correction (ADR-0103) and the next model is
    tested on new frames ("sim, aprovado; inclui o teste nas validações"; "sim, aplica o
    diff com esses 4 estados"). Context: the owner asked whether 5 ps seeds capture the
    relevant structure. Agent: the MLIP needs coverage of local environments; the risks are
    few protons (20, 8, 4 H+ per box), slow relaxation from the Na arrangement and NVT at
    the Na cell; 5 ps more AIMD does not reach ns. 1:2 has no AIMD; 1:8 has the fewest H+;
    Li/K stay in P3 (D1).
  - Sync with SDumont: code and docs through GitHub (ADR-0012), clone on SDumont; data in
    few packages with a sha256 manifest, two hops through the laptop, which holds one VPN
    at a time (owner, 2026-12-14); no clone on the laptop, no mirroring of `runs/`.
- Problems: the first `sbatch` of the 1:8 was lost when the session restarted (tool
  permission stream closed); checked not submitted (no `slurm-*.out`, not in the queue)
  before submitting 4649. The 2026-12-11 status block still said the seeds were running.
- Next: SDumont clone (owner), then `sdumont.yaml`; toy-check inputs; `src/prep_bias_runs.py`
  + tests; Phase 0a (i) doc; watch 4648 and 4649; 1-4-A on the free half of n12.

## 2026-12-11 — neumann — Targeted dataset (ADR-0103), 400 K run 4622, dimer-bias design
- Goal: session recap; then, at the owner's request, revisit the active-learning plan
  (the owner reported that active learning on SDumont costs as much as brute-force
  labelling) and prepare its replacement.
- Done: `/start-session`: seeds 4618–4620 ended GEO_OPT at the 200-iteration cap (max
  gradient 7.5e-3, 3.5e-3, 1.6e-3 vs the 4.5e-4 limit; by design) and run EQUIL (at
  06:38: steps 1186, 902, 1200 of 5000; 15.0, 18.7, 15.3 s/step, mean of the last 200).
  ADR-0103, `docs/phase1-dataset.md`, `inputs/phase1-400k/` (seed stage inputs at 400 K,
  forces every 10 steps in PROD), `src/prep_400k_runs.py` + `tests/test_prep_400k_runs.py`
  (8 tests), BRAINSTORM §7 Phase 1/2 and the ADR index (`d7e476d`). Checks: the start
  frame is byte-identical to the seed `coords.inc` (the 300 K EQUIL start) for 1:1, 1:4,
  1:8; the inputs differ from the seeds only in temperature and the forces print (test).
  Run dir `runs/phase1-400k/hfsi-dmim-1-4` at `d7e476d`; job 4622 submitted 2026-12-11
  07:54 on n12 (`EPYC_9734`, 224 MPI × 2), running EQUIL. Dimer-bias design added to
  `docs/phase1-dataset.md`. CP2K 2024.1 input reference (`cp2k.psmp --xml`): restraint
  form K*(X-TARGET)^2, `TARGET_GROWTH` in internal units, `INTERMOLECULAR` exists. Tests:
  68 OK (also `/usr/bin/python3` 3.6.8). Ledger: 0 rows added (no project job ended), 29
  ended jobs outside the project skipped. Commit: `d7e476d` + this entry.
- Results: none (no ended runs).
- Decisions (owner's ok, 2026-12-11):
  - ADR-0103: targeted dataset instead of iterative active learning ("sim, aprovado;
    prepara o doc e os inputs do 400 K"). Context: Davi's tests found active learning not
    cheaper than brute force in the group's case (owner-reported, not seen by the agent);
    relay is rare and dimer-limited ([7]), so the training set needs transfer-path frames
    for a "no relay" result to be credible.
  - 400 K branch from the seeds' GEO_OPT geometry, 1:1, 1:4, 1:8; 1:4 first on n12 with
    224 × 2 ("224×2 no n12"); job 4622 ("sim, submete no n12").
  - 450 K dropped ("ok sem 450 K"): by [7] no productive transfer is expected in 5 ps
    without bias; the dimer bias gives the transfer configurations.
  - Train/test split fixed before any output (agent's choice, in the doc): 400 K PROD
    steps 1–7,000 training pool, 7,001–8,000 gap, 8,001–10,000 test; biased run 1-4-T is
    test only.
  - Dimer bias on R_NN (donor N3···acceptor N3), not on H···N(acceptor), which would force
    the transfer and bias δ; windows, K = 40 kcal/mol/Å², pull 0.5 ps + hold 2 ps at
    400 K, δ-test rule, runs 1-4-A, 1-4-B, 1-8-A, 1-4-T ("sim, aprovado"). The toy check
    waits for the first free node ("espera o primeiro nó livre").
  - xTB/DFTB stays out (the 2026-12-10 decision stands). Agent's correction: "xTB needs
    its own validation" overstated the cost for sampling-only use; no change.
- Problems: the agent first described the bias as H···N(acceptor) and corrected it to
  R_NN in the design, before the owner approved the design. `/end-session` cannot be
  started by the agent (reserved for the owner). At 6:36 of job 4622 the first MD step was
  not out yet (first SCF from an atomic guess); no error lines.
- Next: watch 4618–4620 and 4622; toy check on the first free node (forces print with a
  restraint, `TARGET_GROWTH` units); `src/prep_bias_runs.py` (pair selection, inputs) +
  tests; 1-4-A from the end of the 4622 EQUIL when a node is free; 1:1 and 1:8 at 400 K
  after the seeds or on n12; Im 1:4 seed; Phase 0a (i) doc.

## 2026-12-10 — neumann — Full texts read, plan revised (ADR-0102), seeds submitted
- Goal: read every key paper in full (the owner added [4], re-copied [6] and split the
  [8] SI) and revise the plan where the new information requires it.
- Done: read in full [4], [6], [8] (main text, SI pp. 1–13 and 27–47), [9] + SI,
  [12] + SI, [13] + SI, paper 1 [22]; re-read the [7] main text. Notes and a 7-point
  synthesis in `docs/background/papers.md`. `SOURCE.txt` updated and `MANIFEST.sha256`
  regenerated for 14 PDFs (`sha256sum -c` OK; outside git). BRAINSTORM revised (§1–§13,
  references), ADR-0102 added, `docs/phase0b-seeds.md` and the status block updated
  (`4d112bc`). Seeds submitted from `runs/phase0b-seeds/` (run dirs at `900eb6e`, input
  checksums verified, clean tree): jobs 4618 (1:1, n10), 4619 (1:4, n09), 4620 (1:8, n11),
  all running GEO_OPT. Tests: 60 OK. Ledger: 0 rows added (no project job ended), 178
  ended jobs outside the project skipped. Commit: `4d112bc` + this entry.
- Results: none (no ended runs). Literature findings that changed the plan, with sources
  in `docs/background/papers.md`: relay between N-alkyl bases is rare ([6], [7], [8],
  [13]); BLYP-D3 labels pass a published transport test where B3LYP fails ([8] SI
  Fig. S28); the δ barrier does not discriminate transport ([13]); NQE lower the
  N–H+···N barrier by ~1–1.5 kcal/mol ([8], [9], [12]); [DMImH][FSI] can be made without
  free HFSI ([4]); pKa(DMImH+) 8.21 ([8] SI Table S1).
- Decisions (owner's ok, 2026-12-10: "sim, submeter os seeds"; "sim, mostre os diffs";
  "aplica, commita, pusha e fecha a sessao"):
  - ADR-0102: labels at BLYP-D3 (GTH-BLYP); legacy REFTRAJ labels stay out; Na frames
    relabelled at BLYP-D3. Phase 0a becomes a label-settings convergence test (basis,
    cutoff; forces and stress) plus an optional BLYP-D3 error bar (D7); the old stop rule
    is dropped.
  - HFSI:Im 1:4 seed now (Na → H swap of the paper-1 NaFSI:Im box) as positive control;
    gate criterion fixed before any MLMD (BRAINSTORM §7): Im enters the P1 MLMD if the
    structural part of the proton MSD in DMIm 1:4 at 300 K has a 95 % interval over
    replicas that includes zero, otherwise MIm is the second base.
  - One PIMD/TRPMD check at one DMIm 1:4 state point in P1 (Q4); a 400 K AIMD segment of
    the 1:4 seed after its PROD (length pending).
  - Seeds keep EQUIL 2.5 ps: paper 1 states 5 + 30 ps (Section 2.4, Table 1), the legacy
    step counters 2.5 ps; neither erases the slow memory of the Na arrangement.
  - Experiment: propose the [4] metathesis route to Coutinho (no free HFSI).
- Problems: the PDF reader drops earlier documents when a request fills up; the first
  reads of [6], [4], [8] were lost before notes were taken and were read again (notes are
  now written after each PDF). `munoz2026-pnas-si_Parte2.pdf` (12 MB) did not fit twice and
  is unread. No poppler or Python PDF library on neumann (no page rendering). Mismatches
  found: paper-1 equilibration (5 ps in the text, 2.5 ps in the files) and the Im box
  (17.32 Å in Table 1, 17.21 Å in `docs/legacy-data.md`). `src/swap_na_h.py` recognises N3
  by its C neighbours only and would take the N1–H of Im for N3. `CLAUDE.md` is 200 lines
  (target ~160).
- Next: watch 4618–4620; Im 1:4 seed (copy the paper-1 Im final frame with a manifest, fix
  the swap with a test, prep, owner's ok for n12); Phase 0a (i) doc and inputs with the
  criterion fixed first; trim `CLAUDE.md`.

## 2026-12-10 — neumann — Key papers [6]-[9] in; reading notes for [6], [7], [13]
- Goal: register the key-paper PDFs the owner copied and read [6] and [7] before the
  Phase 0a candidates and stop rule are fixed.
- Done: title and DOI of [9] found and Crossref-checked (Hansen et al., Adv. Sci. e77781
  (2026), doi:10.1002/advs.77781, 16 authors incl. Muñoz and Tuckerman); the owner copied
  [6], [7] + SI, [8] + SI, [9] + SI to `data/background/papers/`. Identity of each main PDF
  checked from its embedded DOI/title; `SOURCE.txt` extended; `MANIFEST.sha256` regenerated
  for the 8 complete PDFs (`sha256sum -c` OK). [7] read in full; [6] read up to Section 3.3
  from a stdlib text extraction (scratch script, not kept). Notes:
  `docs/background/papers.md` (new). Glossary: dimer-formation barrier, CACF. Ledger:
  0 rows added, 21 ended jobs outside the project skipped. Commit: this entry.
- Results: none (no runs). Reading notes in `docs/background/papers.md`: [6] uses CP2K
  BLYP-D3/TZV2P (supports the paper-1 level); [7] (EIM, an N-alkyl base like DMIm) finds
  the dimer-formation barrier, not the transfer barrier, limits proton hopping, and sees
  no proton diffusion at 300 K within 500 ps (jumps only at 448 K); revPBE-D3 appears
  only in [13], so by the criterion proposed in the previous entry it is not added to
  Phase 0a.
- Decisions: none. Proposed, pending the owner: add the H-bond (dimer) energy of
  [DMIm-H···DMIm]+ per functional to the Phase 0a stop rule, since [7] puts the
  bottleneck there.
- Problems: `moses2023-pccp.pdf` ([6]) is truncated (no `startxref`, no `%%EOF`); the
  Read tool returns it empty and the text stops at p. 2149; kept out of the manifest,
  owner to re-download. A first stdlib PDF peek hung on `hanssen.pdf` (regex over large
  decompressed streams) and was stopped (task b201a8o72).
- Next: owner re-copies [6] and answers the dimer-energy proposal; agent finishes [6],
  then Phase 0a doc and δ-scan inputs; read [12], [8], [9] (Later).

## 2026-12-10 — neumann — Key-paper full texts: arXiv [12], [13] in; [6]-[9] requested
- Goal: session recap; full texts of the key papers (BRAINSTORM refs [6]-[9], [12], [13]),
  for the objectives, the analyses and the paper.
- Done: `/start-session`: n09-n12 fully allocated by the owner's zn-proton label jobs
  (`umbrella-v1`, jobs 4602-4617, submitted 2026-12-10 20:19, singleton chains per node,
  7-day limit); the seeds were not submitted. `data/background/papers/` created (outside
  git, copyright); arXiv:2110.13357v1 ([12]) and arXiv:2110.13915v1 ([13]) downloaded,
  with `SOURCE.txt` (URL, version, published reference from the arXiv API) and
  `MANIFEST.sha256` (`sha256sum -c` OK). [13] read in full (main text + SI); [12] not
  opened yet. Glossary: rattling/productive hop, CEC. Ledger: first `add` (`--since
  2026-12-10`), 0 rows added, 16 ended jobs outside the project skipped. Commit: this entry.
- Results: none (no runs). Reading of [13] [Full], to carry into `docs/background/papers.md`:
  CP2K revPBE-D3/TZV2P/400 Ry with multiple time-stepping (DFTB3 reference, i-PI), 64
  molecules + 1 excess proton, ~1 ns per system; δ = r(Na–H*) − r(N*–H*); most hops are
  rattling, so raw hop counts overstate transport; proton MSD split into vehicular and
  structural parts (SI Table S2); protonation population correlation functions (Chandra
  et al.) with triexponential fits.
- Decisions: none. Proposed, pending the owner: hold the Phase 0a stop rule until [6] and
  [7] are read; revPBE-D3 as a fourth δ-scan candidate if [6]/[7] also use it.
- Problems: PDF page rendering fails on neumann (`pdftoppm is not installed`); reading a
  whole PDF works and was used for [13]. The status block's "n09-n12 idle" was stale at
  session start (zn-proton labels submitted after the previous end of session).
- Next: owner copies [6]-[9] + SI to `data/background/papers/` (scp command given, DOI of
  [9]); agent: checksums and `SOURCE.txt`, read [6] and [7], notes in
  `docs/background/papers.md`; then Phase 0a candidates and stop rule with the owner;
  seeds after the owner sets their priority against the zn-proton label chains.

## 2026-12-10 — neumann — Lean P1 plan, objectivity rule, Phase 0b seeds
- Goal: size the project realistically (systems, sampling, labels, compute) and prepare
  the first jobs.
- Done: cost survey from the legacy files: BLYP-D3 AIMD at 4.5 s/step for the 500-atom
  1:1 box on n12 with 224 MPI × 2 (job 2829), 3.6 s/step for NaFSI:Im (414 atoms, job
  2978, same layout), 24–31 s/step on the old nodes (`14/`, `18/`, paper-1 1:4); CP2K
  2024.1 build: GFN1-xTB available, no GFN2 (no tblite), bundled DFTB `scc` set has no F
  pairs. Objectivity rule added to the hard rules (`f87ef65`). Phase 0b: last frames of the
  paper-1 productions copied to `data/legacy-inputs/paper1-final-frames/` (sha256 manifest,
  `SOURCE.txt`); `src/swap_na_h.py` + tests, CP2K stage inputs `inputs/phase0b-seeds/`,
  `src/prep_seed_runs.py`, `docs/phase0b-seeds.md` (`1ef54ef`, fix `900eb6e`); run dirs
  `runs/phase0b-seeds/hfsi-dmim-{1-1,1-4,1-8}` created at `900eb6e`, not submitted.
  Ledger: 0 rows added, 12 ended jobs outside the project skipped. Commit: this entry.
- Results: none (no runs). Swap checks in `docs/phase0b-seeds.md`.
- Decisions (owner's ok, 2026-12-10):
  - Objectivity rule (CLAUDE.md, Hard rules), at the owner's request: only what changes a
    P1 decision; established choices first; stop rules written first.
  - Lean P1 plan. D1: H+ and Na+ in one model, Na only from relabelled legacy frames
    (no new sampling), Li/K deferred to P3; reason: the ns H+ vs Na+ comparison needs both
    at one label level. D2: HFSI; reason: reuses the paper-1 FSI boxes and Na frames
    (Aveiro feasibility still open). D3: DMIm now; the second base is chosen at a gate after
    the first DMIm MLMD (MIm if transfers are measurable, Im as positive control if rare),
    criterion fixed before; reason: each base costs a full sampling + AL cycle.
  - Dropped: xTB/DFTB sampling (DFTB set lacks F; xTB needs its own validation; short DFT
    seeds suffice for generation 0), the multi-functional Phase 0a (now one δ scan), Li/K
    binding scans, CMD topologies for MIm/Im and 1:2 boxes (1:2 is an MLMD state only).
    Deferred: 30 ps H+ AIMD (extend the 1:4 seed only if P1 needs it).
  - Agent's choices for the seeds (in `docs/phase0b-seeds.md`): N–H 1.01 Å, GEO_OPT LBFGS
    ≤ 200 iterations, EQUIL 5,000 + PROD 10,000 steps, layouts of the REFTRAJ jobs.
- Problems: the first seed estimate (~3 days for 5 ps) was low: the seed is 15,000 steps
  (2.5 + 5 ps), ~4–5.5 days per box on the old nodes [Inf]. Legacy step counters show
  ~2.5 ps of equilibration, BRAINSTORM says 5 ps (TODO(owner)). `prep_seed_runs.py`
  rejected its own default on Python 3.6 (argparse `nargs="*"` with `choices`), fixed in
  `900eb6e`. The first swap check counted removed Na and the own ring C as contacts; fixed
  before commit. A scratch command with `rm -rf` was denied by the settings; a new scratch
  dir was used.
- Next: owner's ok to submit the seeds (1:1 n10, 1:4 n09, 1:8 n11) and on the Phase 0a stop
  rule; then the δ-scan inputs; then the Phase 1 label plan.

## 2026-12-10 — neumann — GitHub origin and first push
- Goal: close the project start: GitHub origin, first push, end of session.
- Done: owner created the private repo `fileti-fileti/dmim-proton`, the deploy key
  `~/.ssh/github_dmim-proton` (SHA256:P06Oc9deXLYeHRoFzqMASsM0qKqksTiPqBp42GXGLKY) and the
  ssh alias `github-dmim-proton`; `ssh -T` greets the repo; first push `git push -u origin
  main` of `b24a199` and `5ba9967`. Cost ledger: 0 project jobs since 2026-12-10 (11 ended
  jobs of other projects skipped). Commit: this end-of-session log.
- Results: none.
- Decisions: none new (D1-D7 still open, BRAINSTORM §11).
- Problems: first `ssh -T` refused (`Permission denied (publickey)`): the deploy key was
  not yet on GitHub; fixed by the owner.
- Next: owner answers D1-D3; then Phase 0a inputs (cluster scans) and Phase 0b seeds
  (Na -> H swap), and the first jobs on idle n09-n12 after the owner's ok.

## 2026-12-10 — neumann — Template merge: idle-node alert at user level
- Goal: carry the idle-node alert to every project (owner's ok, 2026-12-10).
- Done: `git pull template main` (lab-template `2c99a11`, ADR-0018); conflicts resolved in
  favour of the template's script and skills; project SessionStart hook removed from
  `.claude/settings.json` (the user-level hook `~/.claude/hooks/idle-nodes.sh` covers it);
  ADR-0101 marked superseded by ADR-0018. Commit: this merge.
- Results: none.
- Decisions: ADR-0018 (template), owner's ok verbatim there.
- Problems: none.
- Next: as in the project-start entry.

## 2026-12-10 — neumann — Idle-node alert (ADR-0018)
- Goal: the owner's rule that n09-n12 never sit idle, in every project.
- Done: `scripts/idle_nodes.py` + `tests/test_idle_nodes.py` (first written in dmim-proton
  as its ADR-0101, now superseded by this ADR); `/start-session` and `/end-session` run it;
  CLAUDE.md hard rule; glossary; ADR-0018. Outside this repo, with the owner's ok: hook
  `~/.claude/hooks/idle-nodes.sh` registered as SessionStart in `~/.claude/settings.json`.
- Results: live check at 2026-12-10 ~19:20: n09, n10, n11 idle; n12 336/448 CPUs idle.
- Decisions: ADR-0018 (owner's ok, 2026-12-10, verbatim in the ADR).
- Problems: none.
- Next: each project runs `git pull template main` at its next session (ADR-0002 path).

## 2026-12-10 — neumann — Project start
- Goal: start the H+ arm of FAPESP Objective 2 as its own repo; literature sweep and a
  system-specific brainstorm before the dataset and MLMD plan.
- Interview summary (from the owner's request of 2026-12-10; **pending the owner's
  approval**):
  - Research question: proton transfer and Grotthuss vs vehicular conduction in protic
    N-heterocycle electrolytes, HFSI with DMIm (scout candidate E); dataset generation and
    MLFF training for MLMD.
  - Data: legacy AIMD and CMD in `~/aveiro/DMim` (paper 1), read-only, used as reference
    and templates.
  - Compute: neumann for CP2K (labels, AIMD); SDumont for training and MLMD. Ask before any
    job. Owner's rule: n09-n12 should never sit idle (ADR-0101).
  - Confidential: unpublished work; the FAPESP PDF holds the process number (kept in
    `data/`, outside git). Language: ADR-0006 defaults.
- Done: repo cloned from lab-template `24e4016`; `template` and `origin` remotes; hook path;
  store `~/dmim-proton-store/{data,runs,logs}` and symlinks; background PDFs (scout, paper 1,
  FAPESP) to `data/background/` with `MANIFEST.sha256`; 946 small legacy inputs (39 MB) to
  `data/legacy-inputs/aveiro-DMim/` with `MANIFEST-aveiro-DMim.sha256`;
  `docs/BRAINSTORM.md` (40 web queries), `docs/legacy-data.md`,
  `docs/background/fapesp-objective2.md`; `scripts/idle_nodes.py` + tests + SessionStart
  hook + session-skill lines (ADR-0101); glossary terms; CLAUDE.md project section and
  status. Commit: this entry's commit.
- Results: none (no runs). Literature reading in `docs/BRAINSTORM.md` §1 and §4: the
  closest prior work is the NNFF study of [HEIM][TFSI] with excess base (Mater. Today
  Energy 2025), so the novelty rests on the DMIm-specific constraints, the base series,
  FSI, the H+ vs alkali comparison and experiment.
- Decisions: ADR-0101 (owner's rule, verbatim in the ADR). Project name `dmim-proton`
  chosen by the agent; rename before the GitHub repo exists if the owner prefers another.
- Problems: full texts of refs 6-9 not readable (403, bot checks; no PDF text extractor on
  neumann); method details of those papers are from abstracts. The legacy REFTRAJ labels
  use PBE with GTH-BLYP pseudopotentials (`docs/legacy-data.md`).
- Next: owner creates the GitHub repo and deploy key, pushes; answers D1-D7; then Phase 0a
  inputs and Phase 0b seeds, and the first jobs on the idle nodes after the owner's ok.

## 2026-11-18 — neumann — ADR-0017 carried over from hidrotopia-co2
- Goal: drop the teach-back in the template before the aimd-xgnt project starts from it.
- Done: ADR-0017 (lighter decision process) added with the number it has in
  hidrotopia-co2; ADR-0001 accepted; CLAUDE.md hard rules and task loop, experiment
  template, glossary, ADR index and the new-project ADR numbering updated (this commit).
- Results: none.
- Decisions: ADR-0017 (owner's ok, 2026-11-18); project ADRs numbered from 0101 (owner's
  ok, 2026-11-18).
- Problems: none.
- Next: `git pull template main` in aimd-xgnt before its first push.
