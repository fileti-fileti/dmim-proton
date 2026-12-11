# Phase 0b — HFSI:DMIm seeds (Na → H swap)

## Purpose
Generation-0 configurations for the H+ dataset (lean P1 plan, owner's ok 2026-12-10).
Dataset generation: exempt from the reading rule (ADR-0017). The PROD stage uses the
paper-1 production settings, so it can be extended to the paper-1 length for a direct
H+ vs Na+ AIMD comparison if P1 needs it; that comparison would first get its own
experiment doc and pending claim.

## Design
- **Source:** last frame of each paper-1 production, `data/legacy-inputs/paper1-final-frames/`
  (`SOURCE.txt`; checksums in `MANIFEST-paper1-final-frames.sha256`).
- **Swap** (`src/swap_na_h.py`, tests in `tests/test_swap_na_h.py`): each Na paired with a
  distinct DMIm N3 (greedy, shortest Na–N3 first, minimum image); H put on N3 along the
  external C–N3–C bisector at 1.01 Å; Na removed; new H appended after the other atoms.
  At 1:1 every DMIm is protonated, so the pairing there only fixes the order.

  | Box | Atoms | Na → H | Na–N3 (Å) | Closest non-bonded contact of a new H |
  |---|---|---|---|---|
  | 1:1 | 500 | 20 | 2.38–12.97 (5 of 20 > 3) | 1.95 Å (H) |
  | 1:4 | 560 | 8 | 2.23–2.53 | 2.19 Å (H) |
  | 1:8 | 520 | 4 | 2.29–2.42 | 2.12 Å (H) |

- **CP2K** (`inputs/phase0b-seeds/`): the paper-1 FORCE_EVAL (CP2K 2024.1, BLYP-D3,
  DZVP-MOLOPT-SR-GTH, GTH-BLYP, 350/40 Ry, EPS_SCF 1e-6, OT/DIIS) without the Na kind and
  without the per-step charge and cube prints.
- **Stages** (300 K, 0.5 fs): GEO_OPT (LBFGS, at most 200 iterations) → EQUIL 5,000 steps
  (2.5 ps, massive Nosé 10 fs, as the legacy `EQUIL.inp`) → PROD 10,000 steps (5 ps, Nosé
  100 fs, as the legacy `PRODUCTION.inp`). The legacy step counters show ~5,000
  equilibration + 60,000 production steps (2.5 + 30 ps); paper 1 states 5 + 30 ps
  (Section 2.4, Table 1). Kept at 2.5 ps (owner's ok, 2026-12-10): neither length erases
  the slow memory of the Na arrangement, and EQUIL frames are not used.
- **Nodes and layout** (the owner's legacy REFTRAJ jobs, `docs/legacy-data.md`): 1:1 on n10
  and 1:4 on n09 with 64 MPI × 2; 1:8 on n11 with 48 MPI × 2.
- **Expected cost** [Inf]: 15,000 MD steps at the legacy old-node AIMD rate (24–31 s/step,
  96–128 MPI × 1) ≈ 4–5.5 days per box, plus GEO_OPT; the 64 × 2 layout was faster in the
  owner's benchmark on the paper-1 `EQUIL.inp` (825 s vs 1105 s for 128 × 1).
- **Restarts:** `job.sh` skips finished stages and continues a killed stage from its
  restart file, so a killed job is resubmitted unchanged (n09: owner-reported kills after
  ~11–13 h). Trajectory frames written twice around a restart are removed by step index
  at analysis.

## Residual risks
- The new N–H sits in the Na coordination shell; 2.5 ps of EQUIL may not erase that memory,
  so the first PROD frames are the least representative.
- 1:1: five H went on N3 sites more than 3 Å from their Na (no effect on composition).

## How to run
1. `python3 src/prep_seed_runs.py` (clean tree; writes `runs/phase0b-seeds/hfsi-dmim-<c>/`
   with `RUN_INFO.json`: commit, source checksum, input checksums).
2. Owner's ok, then in each run dir: `sbatch job.sh`.

## Results
- Jobs (submitted 2026-12-10 23:35, commit of the run dirs `900eb6e`): 4618 (1:1, n10),
  4619 (1:4, n09), 4620 (1:8, n11). Frames for labelling: from PROD, stride fixed in
  Phase 1.
- Planned (owner's ok, 2026-12-10): HFSI:Im 1:4 seed (swap fix first) and a 400 K
  segment of the 1:4 seed after its PROD (length TODO(owner)); BRAINSTORM §7.
