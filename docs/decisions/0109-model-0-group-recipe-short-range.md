# 0109. Model 0: the group's MACE recipe, short-range, fine-tuned (D6)
- Status: Accepted
- Date: 2026-12-24. Decided by: owner (Eudes Fileti), on the agent's proposal. Process:
  protocol (ADR-0017). Settles D6 (`docs/BRAINSTORM.md` §11) for model 0; the long-range
  (LES) question for model 1 stays open (`docs/mlip-validation.md`, M10).

## Context
- BRAINSTORM §8 planned MACE with LES long-range, fine-tuned from a foundation checkpoint
  and compared with training from scratch (D6 open).
- The group's production recipe is pb-mace A3 (`~/pb-mace/configs/mace/pb_mace_a3.yaml`;
  ADR-0020 of pb-mace): short-range MACE fine-tuned from MACE-MP-0b3 medium, no multihead
  replay, weighted (MSE) loss, E0s `estimated`, r_max 6.0 Å, float64. Its training and
  MLMD pipeline runs on SDumont.
- No LES pipeline is built or tested in this repo; the SDumont stack test (MACE(-LES) +
  LAMMPS-MACE) is still waiting on the owner.
- Model 0 is used only to pick the round-1 frames (ADR-0105); production uses model 1 or
  later.
- Objectivity rule (CLAUDE.md): start from the established choice; test an alternative
  only where a plausible error would change the conclusion, with its rule written first.

## Decision
- Model 0 is trained with the A3 recipe: short-range MACE fine-tuned from MACE-MP-0b3
  medium, the A3 hyperparameters, stress weight 0 (ADR-0107), on the training side of the
  Phase 1 labels (`docs/mlip-validation.md`, M1–M5).
- LES and training from scratch are not tried on model 0. Whether model 1 needs LES is
  decided after model 0's results, with a rule written before that comparison (M10).

## Owner's approval and agent's check
Owner, 2026-12-24: "ok, aprovado M1–M8", answering the agent's M1–M8 of
`docs/mlip-validation.md` (M1: this decision). Agent's check: the A3 values were read from
`~/pb-mace/configs/mace/pb_mace_a3.yaml` and pb-mace's status block (production model A3,
ADR-0020), read-only, 2026-12-24.

## Consequences
- The training config of this repo copies A3's values; any difference is written in
  `docs/mlip-validation.md` (now: data, valid split, stress weight 0, which A3 also has).
- The foundation checkpoint is copied into `data/foundation/` with its sha256.
- Long-range electrostatics are absent from model 0; the σ split of P1 uses fixed integer
  charges (BRAINSTORM §6), not model charges. Residual risk: a short-range model may miss
  collective ionic effects (BRAINSTORM §12); M10 decides whether model 1 tests LES.
