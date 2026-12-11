# 0102. Label level: BLYP-D3
- Status: Accepted
- Date: 2026-12-10. Decided by: owner (Eudes Fileti), on the agent's proposal. Process:
  physics/protocol (ADR-0017).

## Context
D4 (`docs/BRAINSTORM.md` §11) left the label level to a Phase 0a scan along δ of
[DMIm-H-DMIm]+ at BLYP-D3, PBE-D3 and PBE0-D3. The full texts read on 2026-12-10
(`docs/background/papers.md`) show: (1) BLYP-D3 is the level of paper 1 [22], of the
closest AIMD [6] and of the MLP labels of [8]; (2) [8] (SI Fig. S28) relabelled the same
configurations with B3LYP and found that RPMD diffusion follows the measured trend with
BLYP labels and not with B3LYP; (3) none of [6]–[9], [12], [13] labels with a hybrid;
(4) [13] finds the same δ barrier (1.5–1.6 kcal/mol) in liquids whose proton diffusion
differs 25-fold, so the δ scan cannot decide the transport question of P1.

## Decision
- Labels for the H+ and Na+ datasets are computed at BLYP-D3 with GTH-BLYP
  pseudopotentials, one CP2K version and one input for every frame.
- Phase 0a no longer chooses a functional. It fixes the label settings (basis
  DZVP-MOLOPT-SR vs TZV2P-MOLOPT, cutoff 350/450/600 Ry; forces and stress on a few seed
  frames; criterion fixed in its doc first). An error estimate of BLYP-D3 on the
  [DMIm-H···DMIm]+ binding energy and transfer barrier against a higher reference (D7) is
  optional and does not gate anything.
- The legacy REFTRAJ labels (PBE-D3 with GTH-BLYP pseudopotentials) stay out of training;
  the legacy Na frames are relabelled at BLYP-D3, which also removes their
  pseudopotential mismatch.

## Owner's approval and agent's check
Owner, 2026-12-10, answering the proposals A–D (B = this decision): "sim, submeter os
seeds"; after the agent stated it took this as approval of A–D: "sim, mostre os diffs".
Agent's check: sources and locations in `docs/background/papers.md` ([8] SI S8 and
Fig. S28; [6] Section 2; [22] Section 2.4; [13] p. 2 and Table I).

## Consequences
- The stop rule proposed for the old Phase 0a (1 kcal/mol, R_NN 2.6/2.8/3.0 Å) is dropped.
- Absolute barriers and rates carry the GGA error; P1 states relative results (base,
  composition, cation) and treats the barrier error with the optional estimate and the
  PIMD check (BRAINSTORM Q4).
- Revisit only if the Phase 0a (ii) estimate or the MLIP vs AIMD check at 400 K shows an
  error that would change a P1 conclusion; then supersede this ADR.
