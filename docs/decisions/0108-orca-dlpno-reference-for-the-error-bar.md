# 0108. ORCA DLPNO-CCSD(T) as the reference of the BLYP-D3 error bar (D7)
- Status: Accepted
- Date: 2026-12-24. Decided by: owner (Eudes Fileti), on the agent's proposal. Process:
  protocol (ADR-0017). Settles D7 (`docs/BRAINSTORM.md` §11). The label level
  ([0102](0102-label-level-blyp-d3.md), BLYP-D3) stands.

## Context
- Phase 0a (ii) (`docs/BRAINSTORM.md` §7): optional, not a gate; error of BLYP-D3 on the
  [DMIm-H···DMIm]+ binding energy and the N–H+···N transfer barrier against a higher
  reference. D7 asked whether that reference may come from a code other than CP2K.
- What can change the P1 conclusion [Inf]: a GGA that underestimates the transfer
  barrier overestimates transfers, so a structural fraction near zero (the likely outcome,
  [6, 7, 8, 13]) stays a conservative bound. The dimer is the bottleneck ([7]: forming
  the H-bonded donor–acceptor dimer, ~4 kcal/mol, not the transfer) and the barrier does
  not discriminate transport ([13]); an underbound dimer would make fewer transfers, so
  the dimer binding energy is the quantity whose error could make the bound
  non-conservative. The barrier comes second.
- In CP2K the levels above BLYP-D3 are hybrids and RI-MP2. A hybrid is not clearly better
  here: B3LYP labels fail the transport test that BLYP labels pass ([8], SI Fig. S28).
  [36] measured the D3 error of the same kind of complexes against CCSD(T)/def2-TZVPP with
  counterpoise (`docs/background/papers.md`).
- neumann has no ORCA module (`module avail`, 2026-12-24).

## Decision
- The reference of Phase 0a (ii) is DLPNO-CCSD(T)/def2-TZVPP with counterpoise correction
  in ORCA; BLYP-D3 is computed on the same geometries with CP2K and the H+ label input
  (`inputs/labels/label_hplus.inp`: TZV2P-MOLOPT-GTH 600/60 Ry), the cluster in a box large
  enough to be isolated.
- Quantities: the [DMIm-H···DMIm]+ binding energy first, then the symmetric transfer
  barrier at 2–3 donor–acceptor distances R_NN.
- The error-bar doc fixes, before any calculation, the geometries, the ORCA settings
  (version, PNO thresholds, auxiliary bases) and when a difference counts (agent's
  proposal: |ΔE| > k_BT at 300 K, 0.6 kcal/mol), with a pending claim (ADR-0017).
- ORCA is installed by the owner, at user level. TODO(owner): ORCA version and install
  path on neumann.

## Owner's approval and agent's check
Owner, 2026-12-24: "ok, D7 com ORCA aprovado", answering the agent's proposal (ORCA
DLPNO-CCSD(T)/def2-TZVPP with counterpoise as the reference; BLYP-D3 in CP2K on the same
geometries; the dimer binding energy before the barrier; the alternative was CP2K only
with RI-MP2). Agent's check: [36] notes (read in full 2026-12-16) give CCSD(T)/def2-TZVPP
with counterpoise as their gas-phase reference; [8] notes give the BLYP vs B3LYP transport
test; [7] notes give the dimer bottleneck; no ORCA in `module avail` on neumann. DLPNO
instead of canonical CCSD(T) is the agent's choice for cost; its error against canonical
CCSD(T) is not measured here.

## Consequences
- A second electronic-structure code enters the project, for this check only; no label
  and no training data come from ORCA.
- The error bar is reported, not a gate: it neither changes the labels nor blocks the
  MLMD. A difference above the doc's threshold is stated in P1 as a limitation of the
  label level, with its sign.
- Nothing runs before ORCA is installed and the error-bar doc is approved.
