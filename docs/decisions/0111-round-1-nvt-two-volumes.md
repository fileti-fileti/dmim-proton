# 0111. Round 1 at NVT, two volumes per state, 2 × 100 ps
- Status: Accepted. Amends [0105](0105-directed-mlmd-round.md): ensemble (NPT), states (350 K)
  and length (~1 ns) of the round-1 MLMD, and its T criteria. The rest of 0105 stands.
- Date: 2026-12-31. Decided by: owner (Eudes Fileti), on the agent's proposal. Process:
  protocol (ADR-0017, ADR-0110).

## Context
- 0105 asks for NPT so that the frames span the volumes of the production. The label stress
  is not converged (ADR-0107) and has weight 0 in the training (M4), so a model-0 NPT
  density means nothing.
- The 1:1 AIMD box is ~20 % too large. HFSI:DMIm 1:1 is at 1.25 g/cm3 (L 19.46 Å, the paper-1
  NaFSI box); [DMImH][FSI] has ~1.50 at 30 °C ([4], read from a figure). The molar volumes
  implied by the 1:4 and 1:8 boxes (DMIm 89.3, NaFSI 96.6 cm3/mol) put the Na 1:1 box ~19 %
  too large as well [Inf]. 1:4 and 1:8 agree with additive volumes within 0.2 %, using
  those same 89.3 cm3/mol; a supplier value for liquid DMIm (0.99 g/cm3 at 40 °C, Merck; search
  result, page not opened) would make them ~5–7 % larger.
- pb-mace runs 1.8 katom-steps/s on one V100 (A4, float32, water, 384 atoms): 1 ns in 9
  states is ~750 GPU-h, 2 × 120 ps in 8 states ~160 [Inf].

## Decision
1. NVT, two replicas per state, at V0 and 1.05 V0. V0 = experimental density where known;
   the other boxes from the molar volumes above. A density from Coutinho that arrives
   before the runs replaces V0.
2. States: HFSI:DMIm 1:1, 1:2, 1:4, 1:8 at 300 K and 1:4 at 400 K; NaFSI:DMIm 1:1, 1:4, 1:8 at
   300 K. 1:4 at 350 K is left out: it lies between two sampled temperatures.
3. 20 ps discarded + 100 ps per replica; 1 fs with H mass 2.014 (configurations do not
   depend on the masses, and no dynamics is reported from round 1).
4. Frames per state: U = 20; T ≤ 20 (≤ 10 transfer, ≤ 10 coverage gaps). Upper bound: 40
   labels per state, 280 in all; U doubles if ID-1 says "still improving".
5. The numbers and definitions are in `docs/mlip-validation.md`, Round 1.

## Owner's approval and agent's check
- Owner, 2026-12-31: "sim, aprovo as regras, escreve o ADR-0111 e mostra o diff".
- Agent's check: changed before any test error of a model or any MLMD was read (only the
  validation error of the 1-epoch smoke, job 11804032, had been seen).

## Consequences
- S of ID-2 is read on 2 × 100 ps per state, a weaker stability test than ~1 ns; longer
  failures are caught in production by monitoring (ADR-0110).
- 200 ps per state do not sample the ns structure of the liquid (residual risk).
- Expected cost [Inf]: ~160 GPU-h; ≤ 280 labels, ~12,000–14,500 core-h (~27–32 h of n12).
- The 1:1 test frames of G1 are at the expanded density; the U frames of 1:1 test the
  density of the production.
- TODO(owner): where does the 1:1 cell of paper 1 (19.46 Å) come from? If not from a
  measured density, the Na 1:1 dynamics of paper 1 needs a look.
