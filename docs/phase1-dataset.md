# Phase 1 — targeted dataset (300 K, 400 K, dimer bias)

## Purpose
The H+ training set built in one pass, without iterative active learning (ADR-0103).
Dataset generation: exempt from the reading rule (ADR-0017); the train/test split below is
still fixed before any of these runs produce output.

## Sources
| Source | Systems | Status |
|---|---|---|
| 300 K seed PROD (`docs/phase0b-seeds.md`) | HFSI:DMIm 1:1, 1:4, 1:8 | running (4618–4620) |
| 400 K AIMD (this doc) | 1:1, 1:4, 1:8 | inputs ready; not submitted |
| AIMD with a bias on DMImH+···DMIm dimer formation | 1:4, 1:8 | design below; inputs not written |
| Legacy Na frames relabelled at BLYP-D3 (ADR-0102) | NaFSI:DMIm | Phase 1 label plan |
| Clusters and conformers (BRAINSTORM §7, Phase 1) | dimers, HFSI | Phase 1 label plan |

All AIMD at the seed FORCE_EVAL (`inputs/phase0b-seeds/force_eval.inc`: CP2K 2024.1,
BLYP-D3, DZVP-MOLOPT-SR-GTH, GTH-BLYP, 350/40 Ry, EPS_SCF 1e-6). If Phase 0a (i) accepts
these settings as the label settings, AIMD frames with printed forces are labels as they
are; otherwise their frames are relabelled.

## Train/test split (agent's choice, 2026-12-11, fixed before any 400 K or biased output)
- 400 K, each composition, by PROD step index: steps 1–7,000 (3.5 ps) → training and
  validation pool; 7,001–8,000 (0.5 ps) → unused gap; 8,001–10,000 (last 1 ps) → test.
- Biased runs: one run, named in the bias design before it is submitted, stays out of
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

## Dimer bias (design pending)
- CV: distance from the transferable H of a DMImH+ to the N3 of a neutral DMIm (dimer
  formation, the bottleneck in [7]); harmonic restraints (CP2K `COLLECTIVE`/`RESTRAINT`);
  several pairs per box, far apart, each in its own window; 1:4 and 1:8 (1:1 has no neutral
  DMIm). δ is left free and sampled thermally in the held dimer.
- Short test first: one held dimer at 400 K, count δ sign changes in ~1 ps; δ windows are
  added only if the count is below a threshold. TODO(agent): write the threshold, windows,
  temperature and run length here, with the owner's ok, before the test runs.
- Check on a toy run that `MOTION/PRINT/FORCES` holds the DFT forces without the restraint
  force before biased frames are used as labels.

## Not planned
- Iterative active learning (ADR-0103).
- 450 K: by [7] (448 K, ~20 % of H change site once in 1.3 ns; `docs/background/papers.md`)
  an unbiased 5 ps run is expected to show no productive transfer at 400–450 K, so 450 K
  adds no transfer coverage; the dimer bias provides it. Agent's proposal, owner's ok
  2026-12-11 ("ok sem 450 K").

## Residual risks
- 400 K at the 300 K cell: higher pressure than the liquid at 400 K; the frames serve
  coverage, not properties. MLMD at 350/400 K needs its own density choice (open).
- No stress in the AIMD frames (NVT, no stress tensor); if Phase 0a requires stress labels,
  the frames are relabelled.
- The 400 K and 300 K runs share the starting geometry; the slow memory of the Na
  arrangement is shared too.

## How to run
1. Clean tree, then: `python3 src/prep_400k_runs.py <c> --partition <p> --node <n>
   --ntasks <N> --cpt <M>` (writes `runs/phase1-400k/hfsi-dmim-<c>/` with `RUN_INFO.json`:
   commit, seed run and commit, `GEO-pos-1.xyz` checksum, input checksums).
2. Owner's ok, then in the run dir: `sbatch job.sh`. A killed job is resubmitted
   unchanged.

## Results
- none yet.
