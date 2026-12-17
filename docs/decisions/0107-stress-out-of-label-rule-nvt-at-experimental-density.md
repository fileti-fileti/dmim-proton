# 0107. Stress out of the label-settings rule; production MLMD at the experimental density
- Status: Accepted
- Date: 2026-12-17. Decided by: owner (Eudes Fileti), on the agent's proposal, after the
  Phase 0a (i) results were seen. Process: protocol (ADR-0017). Amends the rule of
  `docs/phase0a-label-settings.md` (fixed 2026-12-16, before any run).

## Context
- Phase 0a (i) report (`results/phase0a-label-settings/`, code at `43156fb`): no setting
  passes the fixed rule against R (TZV2P 600/60 Ry); the reference check (S3 vs S4) fails,
  with |ΔP| 0.191–0.246 GPa on F1–F8 and a force RMSE of 20.407 meV/Å on F8. At a fixed
  basis, 450 → 600 Ry moves P by +0.19 to +0.25 GPa; within a box ΔP is nearly the same on
  every frame. The stress check passes (numerical − analytical ≤ 0.0013 GPa): the stress is
  computed right but is not converged in the cutoff.
- The rule bounded the stress at 0.05 GPa because the MLMD density was to be compared with
  experiment (BRAINSTORM §8, density row of the property table: NPT vs Coutinho), and an
  NPT run on biased stress labels gives a biased density.
- Owner, 2026-12-17: pressure is secondary data; the MLMD can run at the experimental
  density, or use NPT only to relax the box and then NVT; if TZV2P is needed, we go.

## Decision
- The Phase 0a rule decides on forces (all atoms; transferable H + N3; 15 meV/Å) and ΔΔE
  (1 meV/atom) only, with the tolerances fixed 2026-12-16. ΔP and Δσ_ij stay in the report,
  outside the verdict. The change was made after the results were seen; every citation of
  the verdict says so.
- It applies to the R′ round of the doc (R′ = TZV2P 800/60 Ry becomes the reference, R joins
  the candidates). Under the amended rule the reference check still fails (F8 forces,
  20.407 > 15 meV/Å), so R′ is still required.
- Production MLMD runs NVT at the experimental density of each state point. NPT (box
  relaxation) only after a stress check shows the label stress converged.
- The cost of a TZV2P label input is accepted.

## Owner's approval and agent's check
Owner, 2026-12-17: "ok, submete os 8 jobs e aprovado a proposta", answering the agent's
proposal (rule on forces + ΔΔE with stress reported; the change recorded as made after the
results; NVT at the experimental density, NPT only after a stress check; TZV2P cost
accepted). Agent's check: the amended rule does not remove R′ (F8, above); the R′ jobs
4677–4684 (n09, 64 × 2, inputs at `2dfc713`) were submitted before this ADR and their
outputs are not read before the report code for R′ is committed. NPT to relax the box
depends on the stress it ignores: a bias of ~0.2 GPa gives ~10 % in density for a bulk
modulus of ~2 GPa [Inf; modulus not measured, as in the doc].

## Consequences
- Every production state point needs its experimental density: HFSI:DMIm 1:1, 1:2, 1:4, 1:8
  at 300 K, 1:4 at 350 and 400 K; NaFSI:DMIm 1:1, 1:4, 1:8 at 300 K. TODO(owner): which ones
  Coutinho has measured or will measure; 1:1 from [4] (BRAINSTORM §8).
- Density stops being a model test at production; it becomes an input. An NPT density, if
  run, is reported with the stress caveat.
- Stress labels are still computed and stored (ADR-0104); whether and with which weight the
  MLIP trains on stress is fixed in the training doc.
- Fair comparisons: every composition at its own experimental density, same protocol.
- `docs/phase0a-label-settings.md` and `src/label_test_report.py` follow this ADR.
