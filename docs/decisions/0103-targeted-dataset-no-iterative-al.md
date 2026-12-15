# 0103. Targeted dataset instead of iterative active learning
- Status: Accepted. The last decision bullet (AIMD forces as labels) superseded by
  [0104](0104-labels-from-single-points.md) (2026-12-14); the correction bullet superseded
  by [0105](0105-directed-mlmd-round.md) (2026-12-15).
- Date: 2026-12-11. Decided by: owner (Eudes Fileti), on the agent's proposal. Process:
  protocol (ADR-0017).

## Context
BRAINSTORM §7 planned a first dataset (Phase 1) followed by committee active learning on
SDumont (Phase 2). The owner reported on 2026-12-11 that tests by Davi Fileti found active
learning not cheaper than brute-force labelling in the group's case, with label jobs
waiting in the SDumont queue every round (owner-reported; the tests were not seen by the
agent). For the H+ question the physics adds a second point: relay between N-alkyl bases
is rare and its bottleneck is forming the N–H+···N dimer (~4 kcal/mol), not the transfer
step (~1.5 kcal/mol) ([7]; `docs/background/papers.md`), so unbiased AIMD at 300 K holds
few transfer configurations, and a model trained without them could block or invent
transfers.

## Decision
- The H+ training set is built in one pass from AIMD at the seed FORCE_EVAL: the 300 K
  seed PROD, 400 K AIMD of 1:1, 1:4 and 1:8, and AIMD with a bias on the formation of the
  DMImH+···DMIm dimer (1:4, 1:8), plus the relabelled legacy Na frames (ADR-0102) and the
  clusters and conformers of Phase 1.
- δ is not biased by default; a short test on a held dimer at 400 K decides whether δ
  windows are needed, with its threshold written before the test.
- No iterative active learning. After training, the P1 validations run (forces on held-out
  data, F(δ) against biased AIMD at 400 K, RDFs and CNs against AIMD, ns stability);
  labels are added only where a validation fails, at most two corrections.
- A held-out test set (one biased run, the last ps of each 400 K run) is fixed before
  those runs produce output.
- New AIMD runs print forces, so frames serve as labels if Phase 0a accepts the AIMD
  settings.

## Owner's approval and agent's check
Owner, 2026-12-11: "sim, aprovado; prepara o doc e os inputs do 400 K", answering the
agent's revised proposal (300 K + 400 K + bias on dimer formation, not on δ; short δ test).
Agent's check: [7] numbers in `docs/background/papers.md` ([7] notes, Fig. 9 and Fig. S24);
design and split in `docs/phase1-dataset.md`.

## Consequences
- BRAINSTORM §7 Phase 2 (committee active learning) is replaced by the validation-driven
  corrections above. SDumont is used for training and production MLMD only; labels and AIMD
  stay on neumann.
- No committee uncertainty watches the production MLMD; ns stability runs and the
  validations above take that role.
- Revisit if a validation still fails after two corrections; then supersede this ADR.
