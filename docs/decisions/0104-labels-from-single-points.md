# 0104. Labels from single points with stress, dipole and charges
- Status: Accepted
- Date: 2026-12-14. Decided by: owner (Eudes Fileti), on the agent's proposal. Process:
  protocol (ADR-0017). Supersedes the last decision bullet of
  [0103](0103-targeted-dataset-no-iterative-al.md) (AIMD forces as labels); the rest of
  0103 stands.

## Context
ADR-0103 let AIMD frames with printed forces serve as labels if Phase 0a (i) accepted the
AIMD settings. The dataset principles (BRAINSTORM §7) ask for the stress tensor and for
dipoles and charges with every label: stress because the MLMD validation compares the
density with experiment (BRAINSTORM §8), which needs NPT; dipoles and charges because the
ZnCl2 MACE-LES over-structuring was traced to missing dipole data [scout]. No AIMD of this
project prints stress, dipole or charges (`inputs/phase0b-seeds/force_eval.inc`), and the
300 K seed PROD does not print forces either (`inputs/phase0b-seeds/PROD.inp`). The
AIMD-forces route would therefore cover only the 400 K and biased frames, without stress
or dipoles, and the remaining frames would need single points anyway.

## Decision
- Every label is a CP2K single point at BLYP-D3 (ADR-0102) with the label input fixed by
  Phase 0a (i), printing energy, forces, stress tensor, dipole moment and atomic charges
  (print keys and charge scheme fixed in the Phase 0a doc). AIMD trajectories supply
  geometries only; forces printed during AIMD are never labels.
- Phase 0a (i) fixes the label input (basis, cutoff, print keys) and measures its cost per
  frame; it no longer decides whether AIMD forces serve as labels.
- The biased runs keep the designed output (positions every step, forces every 10 steps;
  `docs/phase1-dataset.md`). The toy check drops its item on the restraint force in
  `MOTION/PRINT/FORCES`.

## Owner's approval and agent's check
Owner, 2026-12-14: "sim, concordo com a mudança", answering the agent's proposal (labels
always by single point with stress and dipoles; Phase 0a (i) fixes only the label input;
biased runs keep printing forces). Agent's check (2026-12-14): `force_eval.inc` has no
`STRESS_TENSOR`, `MOMENTS` or charge print (grep); the seed `PROD.inp` prints no forces;
the 400 K `PROD.inp` differs from it only in temperature and the forces print (diff).
Agent's correction in the same exchange: the δ test reads positions, so the forces print
of the biased runs serves no step of the plan; it is kept as approved (disk only).

## Consequences
- One single point per label frame. Cost [Inf, legacy REFTRAJ rates, PBE-D3 650/65 Ry,
  4.0–7.2 core-h/frame, BRAINSTORM §7]: 2,000–3,000 labels ≈ 8,000–22,000 core-h; the
  BLYP-D3 rate at the chosen input is measured in Phase 0a (i).
- `PROD-frc-1.xyz` of the 400 K runs (job 4622 on) is not used as labels.
- `docs/phase1-dataset.md` (Sources note, toy check, residual risks) and the status block
  follow this ADR.
