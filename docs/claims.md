# Claims

A number that is not here is not stated. Status: final, provisional or pending; add
"negative" when the result went against the hypothesis. The rule is fixed before the
result and never changed afterwards; a changed rule makes a new claim.

```
### ID-1. <the claim, as a question or a statement> (status)
- Rule, fixed before the result: ...
- Numbers: copied from the registered files or from a report script run on them, never from memory
- Reading: what the rule says the numbers mean
- Limits: seeds, sizes, what was not tested
- Evidence: results/<name>/ and the command that prints the table
- Method: link to the doc section. Jobs: IDs. Cost: from the ledger
```

### ID-1. Is the Phase 1 pool large enough, or does the test force error still fall at 100 %? (pending)
- Rule, fixed before the result (2026-12-24; `docs/mlip-validation.md`, ID-1): the A3
  protocol (M4) on nested 25, 50 and 100 % subsets of the training frames (M5), the same
  valid set (M3) and the same cap in optimizer steps. Quantity: all-atom force RMSE on the
  pooled DMIm H+ test frames. "Still improving at 100 %" if RMSE(50 %) − RMSE(100 %) >
  0.10 × RMSE(100 %): the round-1 U frames per state are then doubled; otherwise unchanged.
- Numbers: pending
- Reading: pending
- Limits: one seed per size (no seed error); force RMSE only, no observables in the curve.
- Evidence: pending
- Method: `docs/mlip-validation.md`. Jobs: pending. Cost: pending

### ID-2. Does the model reproduce the label level well enough for the P1 production MLMD? (pending)
- Rule, fixed before the result (2026-12-24; `docs/mlip-validation.md`, ID-2): gate for
  model 1; model 0's numbers are reported under the same rule. G1: test force RMSE on the
  pooled DMIm H+ test frames ≤ 60 meV/Å (all atoms) and ≤ 80 meV/Å (transferable H).
  G2: force RMSE on the U frames of the model's own MLMD, per state, ≤ 1.5 × G1's all-atom
  RMSE. G3: |ΔE‡(model − R)| ≤ 0.6 kcal/mol along the δ scan of both M8 frames (amended
  2026-12-30, before any G3 point: δ to ±0.75 Å; without a barrier in R, the end-to-end
  energy difference). S: no
  round-1 state fails the physical filter, loses atoms or gives non-finite values (amended
  2026-12-31, before any test error or MLMD: 2 × 100 ps per state instead of ~1 ns,
  ADR-0111). Yes if G1, G2, G3 and S pass; no otherwise (round 2, ADR-0105).
- Numbers: model 0, G3 (reported, not the gate): 2.65 Å frame, E(+0.75) − E(−0.75) 10.809
  (model) vs 11.279 kcal/mol (R), −0.470; 2.85 Å frame, barrier 6.675 vs 6.371 kcal/mol,
  +0.305. G1, G2, S: pending; model 1: pending.
- Reading: model 0 passes G3 (both within 0.6 kcal/mol); the rest pending.
- Limits: the thresholds are proposals [Inf], not measured references; RDF, CN and F(δ)
  against AIMD are reported only, since every AIMD was sampled at S0 (M6). G3 at 2.65 Å:
  R has no barrier, so the quantity is E(+0.75) − E(−0.75), and +0.75 Å is on the
  repulsive wall (N–H ~0.95 Å): it tests the wall more than the transfer.
- Evidence: `results/g3-m0/`, `results/g3-delta-scan/`; `python3 src/g3_report.py --run
  results/g3-delta-scan --model results/g3-m0/g3_points.dmim_m0.headers.txt`.
- Method: `docs/mlip-validation.md`. Jobs: 11804050 (model 0), 11804708 (G3).
  Cost: pending (SDumont cost unit unknown)
