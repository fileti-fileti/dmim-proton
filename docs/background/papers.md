# Key papers — reading notes

Full texts read by the agent (PDFs outside git: `data/background/papers/`, see `SOURCE.txt`
and `MANIFEST.sha256` there). Reference numbers are those of `docs/BRAINSTORM.md`.
Numbers below are the papers' own [Full], with their location; none is a project claim.
Each note ends with what it changes for P1 (objectivity rule: only what moves a decision).

Status (2026-12-10): read [7] and [13] in full; [6] up to its Section 3.3 (truncated PDF,
to be replaced); [8], [9], [12] not read yet.

---

## [7] Otero-Lema et al., Mater. Today Energy 53, 102018 (2025) — [HEIM][TFSI] + EIM

Closest prior work: the excess base (1-ethylimidazole, EIM) has no N–H, as DMIm, so the
only structural path is the relay between N-alkyl bases.

- **System:** [HEIM][TFSI] doped with neutral EIM or HTFSI: 90 ion pairs + 10 neutral
  molecules in the NNFF production (Section 2.3).
- **Labels and model:** GPAW, vdW-DF (Cooper exchange), DZP; 1,000 configurations from
  small boxes (7 ion pairs + 5 neutrals): 500 from polarizable MD, then 500 from 250 fs
  runs of the generation-1 model; NeuralIL (ResNet, committee of 10). No active learning
  beyond two generations, no long-range term mentioned (Section 2.3).
- **Sampling:** JAX MD, NVT, 1.3 ns at **448 K**; at 300 K the NNFF showed no proton
  diffusion for at least 500 ps (Section 2.3; SI 3.6.1).
- **Transfer analysis:** vacant-cage autocorrelation functions with cutoffs 1.3/1.5/2.0 Å
  (Eq. 4, Fig. 8); PMF along ξ = r_a − r_d projected on the donor–acceptor axis
  (Eq. 5, Fig. 9); number of acceptor sites visited per H, N(t) (Fig. S24).
- **Results:** transfer barrier [HEIM]+→EIM ~1.5 kcal/mol (static B3LYP-D3(BJ)/
  6-311++G(d,p), implicit medium; Fig. 5a). The NNFF PMF shows the bottleneck is forming
  the H-bonded donor–acceptor dimer, ~4 kcal/mol (A± → C±, Fig. 9), not the transfer.
  ~80 % of H never jump, ~20 % jump once, ~1 % visit three sites (Fig. S24).
  D_H/D_N = 1.058 from MSDs (Fig. 10). Excess HTFSI: no transfers (dimer barrier ≥ 8
  kcal/mol). Data and inputs: doi:10.5281/zenodo.14697374.
- **Not done there:** 300 K statistics, conductivity split (only D_H/D_N), comparison
  with an alkali cation, FSI, base series, condensed-phase label level for the barrier.
- **For P1:**
  1. Phase 0a should test the functionals also on the dimer-formation energy (H-bond
     energy of [DMIm-H···DMIm]+), not only on the transfer barrier at fixed R_NN.
  2. Transfers at 300 K may be too rare for ns statistics; the 350/400 K points of the
     MLMD plan carry weight. Risk, not yet a decision.
  3. Novelty against [7]: 300 K statistics, FSI, H+ vs Na+, conductivity split,
     DFT check above the label level, experiment.

## [6] Moses & Arntsen, PCCP 25, 2142 (2023) — [C2HIm][TFSI] + imidazole (AIMD)

Read up to Section 3.3 (the PDF in hand is truncated).

- **System:** 16 [C2HIm][TFSI] ion pairs + 0, 8, 16 or 32 imidazole (x_Im = 0–0.67),
  343 K (Section 2).
- **Level:** CP2K, **BLYP-D3**, TZV2P, GTH, 0.5 fs; BLYP-D3 chosen for its record on the
  hydrated proton in water. Classical equilibration (CL&P/OPLS, LAMMPS), then AIMD NVT
  20 ps + 80 ps production, two replicas per composition (Section 2).
- **Charge position:** on the N that holds the labile proton; while a relay molecule
  holds the charge between accepting and donating, a time-weighted average of its two N
  (Section 3.1, Fig. 2).
- **Results:** TFSI never accepts the proton; hops per ps 0, 3.28, 7.38, 10.28 for
  x_Im = 0, 0.33, 0.50, 0.67 (Table 1); transferred fraction of the C2HIm+ proton (H–N
  cutoff 1.33 Å, first RDF minimum) 4.6 %, 13.4 %, 22.7 % (Section 3.2).
- **For P1:** supports BLYP-D3 (the paper-1 level) for this chemistry; the charge-position
  rule is a candidate for our relay analysis. Imidazole has an N–H and forms wires; DMIm
  cannot, so the mechanism differs from ours.

## [13] Atsango, Tuckerman, Markland, JPCL 12, 8749 (2021) — imidazole vs 1,2,3-triazole

- **Level:** CP2K revPBE-D3, TZV2P, 400 Ry, with multiple time-stepping (DFTB3 reference,
  i-PI); 64 molecules + 1 excess proton; ~1–1.6 ns per liquid (SI Section I).
- **Analysis:** δ = r(N_a–H*) − r(N*–H*); CEC = the molecule with two acidic H; proton
  MSD split into vehicular and structural parts (SI Table S2); hops classified as
  rattling (reversed by the next hop) or productive (SI Table S3); protonation population
  correlation functions with triexponential fits (SI Section V).
- **Results:** in imidazole at 384 K the δ distribution peaks at ±0.6 Å with a
  ~1.6 kcal/mol barrier; > 90 % of hops are rattling, 8.0 % productive (main text p. 2).
- **For P1:** raw hop counts overstate transport, so the reading rule must count
  productive hops; the vehicular/structural MSD split is a ready method for our
  conductivity split. revPBE-D3 appears only here among [6], [7], [13], so it is not
  added to Phase 0a.
