# Glossary

One line per term.

- **ADR**: Architecture Decision Record, `docs/decisions/NNNN-*.md`; never edited once accepted, only superseded.
- **Bare repo**: a git repo with no working tree; `origin` of the neumann repos created before ADR-0012.
- **Claim**: a statement in `docs/claims.md` with a reading rule fixed before the result.
- **Deploy key**: an ssh key with access to one GitHub repo only; one per (repo, machine) (ADR-0012).
- **Ledger**: `results/cost_ledger_<machine>.csv`, one row per ended job.
- **Reading rule**: method (quantity, analysis parameters, error) and, for a comparison, when
  a difference counts (yes/no/inconclusive), fixed before the output is analysed (ADR-0017).
- **Registered result**: verbatim copy under `results/<name>/` with `PROVENANCE.json` checksums.
- **Status block**: the part of `CLAUDE.md` between the STATUS markers; current state only.
- **Teach-back**: the owner explains a research decision in their own words before it is
  adopted. Dropped by ADR-0017.
- **DMIm, MIm, Im**: 1,2-dimethylimidazole, 1-methylimidazole, imidazole (the bases).
- **DMImH+**: 1,2-dimethylimidazolium, DMIm protonated at N3; [DMImH][FSI] is the 1:1 PIL.
- **HFSI / FSI−**: bis(fluorosulfonyl)imide acid / anion.
- **Excess base**: HFSI:base below 1:1 (e.g. 1:4), so free base can accept a proton.
- **Grotthuss (structural) transport**: charge moves by proton transfer between molecules, not with a molecule.
- **Vehicular transport**: the proton moves with its host molecule.
- **Relay**: proton transfer between two N-alkyl bases followed by reorientation; the only structural path when the neutral base has no N–H.
- **δ (proton-sharing coordinate)**: d(Na–H) − d(Nb–H) for a proton between two acceptors.
- **Rattling hop / productive hop**: a proton hop reversed by the next hop of that proton / one that is not (usage of BRAINSTORM ref [13]).
- **CEC (center of excess charge)**: the protonated molecule that carries the excess proton; its MSD gives the proton diffusion coefficient (ref [13]).
- **Dimer-formation barrier**: free-energy cost of bringing a protonated donor and a neutral acceptor into an N–H···N contact before any transfer; the bottleneck in ref [7].
- **CACF (vacant-cage autocorrelation function)**: probability that an acceptor site with no H within a cutoff r0 at t = 0 also has none at time t (intermittent; ref [7]).
- **PIL**: protic ionic liquid, made by proton transfer from a Brønsted acid to a base.
- **REFTRAJ**: CP2K run type that recomputes energies and forces on a stored trajectory (legacy PBE-D3 labels).
- **N3**: the unsubstituted ring N of DMIm/MIm, the proton acceptor (N1 carries the methyl).
- **Seed (Phase 0b)**: an HFSI:DMIm box made by the Na → H swap of a paper-1 frame, relaxed and run briefly with the paper-1 AIMD protocol (`docs/phase0b-seeds.md`).
- **Generation 0**: the first training frames, taken before any MLIP exists (from the seeds); later frames come from active learning.
- **Gate (second base)**: the point after the first DMIm MLMD where MIm or Im is chosen by a criterion fixed beforehand.
- **Idle-node alert**: message from `scripts/idle_nodes.py` or the user-level SessionStart hook when n09-n12 have idle CPUs (ADR-0018).
