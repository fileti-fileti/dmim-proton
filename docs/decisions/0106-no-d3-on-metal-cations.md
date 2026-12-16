# 0106. No D3 on pairs that involve a metal cation
- Status: Accepted
- Date: 2026-12-16. Decided by: owner (Eudes Fileti), on the agent's proposal. Process:
  physics (ADR-0017). Complements [0102](0102-label-level-blyp-d3.md) (label level
  BLYP-D3), which stands.

## Context
- ADR-0102 fixes BLYP-D3 for every label, including the ~1,000 legacy NaFSI:DMIm frames
  relabelled for the Na side of P1. Phase 0a (`docs/phase0a-label-settings.md`, Open
  points) left open whether D3 acts on Na.
- [36] (`docs/background/papers.md`): D3 gives a metal cation the C6 of its neutral atom
  (polarizability of Na 24 Å³, of Na+ 0.18 Å³). In the gas phase this adds a spurious
  10–30 kJ/mol of attraction at 3–5 Å against CCSD(T); in AIMD of aqueous Na+ and K+ it
  loosens and widens the first shell (Na+ CN 6.04 vs 5.32, experiment 5) and shifts ion
  pairing. Zeroing D3 for every pair with the cation brings the structure back toward
  neutron data. D4 does not remove the artifact.
- Our D3 is the variant of [36] (`TYPE DFTD3`, zero damping, two-body); the C6 of Na do not
  depend on the functional, so the artifact is present at BLYP-D3, with a size set by the
  BLYP damping parameters [Inf].
- Paper 1 ([22]) ran D3 on Na (`OLD-simulations/1:4/PRODUCTION.inp`, no
  `D3_EXCLUDE_KIND`); the owner's 2026 reruns exclude it (`D3_EXCLUDE_KIND 7`, Na being the
  7th `&KIND`; `docs/legacy-data.md`).

## Decision
- In every label and every new AIMD or test input, D3 is switched off for all pairs that
  involve a metal cation (Na+ now; Li+ and K+ when those arms start), with CP2K
  `D3_EXCLUDE_KIND`. Molecules and anions keep D3, as in [36].
- The H+ systems are unchanged: DMImH+ is a molecular cation with a covalent N–H, a case
  [36] does not treat; D3 there is the same approximation as for any molecule [Inf].
- `D3_EXCLUDE_KIND` takes `&KIND` indices, not element names: every input writer derives
  the index from its `&KIND` order, and a test checks that it points to the metal.

## Owner's approval and agent's check
Owner, 2026-12-16: "ok, aprova a ADR-0106 e registra o artigo", answering the agent's
proposal (D3 off for pairs with a metal cation in every label; F8 of Phase 0a with the
exclusion plus one single point with D3 on Na to measure the artifact). Agent's check:
[36] read in full (main text; SI not read), Crossref record matches (2026-12-16);
`TYPE DFTD3` in `inputs/phase0b-seeds/force_eval.inc`; `D3_EXCLUDE_KIND 7` and the
`&KIND` order in `data/legacy-inputs/aveiro-DMim/14/PRODUCTION.inp`.

## Consequences
- The Na structure of P1 differs by construction from the AIMD of paper 1; P1 states this.
  The size of the artifact in our matrix is measured on one frame in Phase 0a (F8 with and
  without D3 on Na: forces on Na and its first shell, pressure), reported, not a gate.
- Legacy Na frames stay valid as geometries (labels are single points). Frames of the 2026
  reruns were sampled without D3 on Na; paper-1 frames were not. Which ones feed the Na
  labels is fixed with the Phase 1 label split; the planned MLMD round (ADR-0105) adds
  frames from the corrected model.
- A comparison of paper-1 and rerun Na–N3 / Na–O(FSI) RDFs is not planned; only if P1
  needs it, with its reading rule first.
