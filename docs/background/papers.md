# Key papers — reading notes

Full texts read by the agent (PDFs outside git: `data/background/papers/`, see `SOURCE.txt`
and `MANIFEST.sha256` there; paper 1 in `data/background/`). Reference numbers are those of
`docs/BRAINSTORM.md`. Numbers below are the papers' own, with their location; "read from
figure" marks values taken from a plot (approximate). None is a project claim. Each note
ends with what it changes for P1 (objectivity rule: only what moves a decision).

Status (2026-12-10): read in full [4], [6], [7] (SI in the first reading), [8] (main text,
SI pp. 1–13 and 27–47), [9] + SI, [12] + SI, [13] + SI, [22] (paper 1); [36]
(2026-12-16, SI not read). Not read: [8] SI
pp. ~14–26 (`munoz2026-pnas-si_Parte2.pdf`, 12 MB, too large for the PDF reader; by its
page range, experimental figures).

---

## Synthesis for P1

1. **Relay between N-alkyl bases is rare.** [7] (EIM, 448 K): D_H/D_N = 1.058, ~80 % of
   the H never jump in 1.3 ns, no proton diffusion at 300 K within 500 ps. [8]: no
   1MIm–1MIm transfer in PIMD; σ falls with excess 1MIm. [6]: without wires (x_Im = 0.33)
   the proton hops and returns. [13]: 2H-Tri has the local barrier of imidazole but
   D_p/D_mol ≈ 1. DMIm adds the 2-Me group and is the most basic base of the series
   (pKa 8.21 vs 7.4 for 1-MIm and 6.95 for Im, [8] SI Table S1).
2. **Label level.** BLYP-D3 in [6], [8] (labels) and [22]; [8] SI Fig. S28: with labels
   from BLYP the RPMD diffusion follows the measured trend, with B3LYP it does not. [9]
   uses PBE-D3, [12] and [13] revPBE-D3. None of these works labels with a hybrid.
3. **The local transfer barrier does not discriminate transport** ([13]: 1.5–1.6
   kcal/mol in three liquids whose D_p differ 25-fold); topology, pair availability and
   reorientation do ([6], [7], [12], [13]).
4. **NQE** lower the symmetric N–H+···N barrier by ~1–1.5 kcal/mol: 1.3 kcal/mol in [12]
   (384 K); [8] SI Fig. S27 vs Fig. 3A and [9] SI Fig. S3 (298 K, read from figures).
   [9]: classical-nuclei MD misses the measured σ trend.
5. **Long times.** τ3 of charge or reorientation correlations is 0.4–2.5 ns near room
   temperature ([6] Table 2, [8] SI Fig. S31, [9] SI Table S2), in every case longer than
   the runs used to fit it.
6. **MLIP practice.** 1,000 ([7]), 2,278 ([8]) and ~2,100 ([9], a third gas-phase
   monomers and dimers) labels; committee active learning; force RMSE 38–58 meV/Å; no
   long-range term. [9] validates F(δ) of the MLIP against AIMD at 383 K (SI Fig. S4),
   because 300 K AIMD has too few transfers.
7. **Experiment.** [DMImH][FSI] was made without free HFSI ([4], metathesis). PFG-NMR
   D_NH is an apparent D (molecular + exchange) and does not give the structural share by
   itself ([9] Section 2.2).

---

## [4] Stettner, Walter, Balducci, Batteries & Supercaps — [1,2-DMImH][FSI] and analogues

The copy is the accepted manuscript (doi:10.1002/batt.201800096 printed on it); volume and
pages still need a Crossref check.

- **Systems:** 1,2-DMImFSI, 1,2-DMImTFSI, 1-MImFSI, 1-MImTFSI (1:1 PILs).
- **Synthesis (Experimental):** base + HCl (35 %) → chloride salt; metathesis with LiFSI or
  LiTFSI in water; PIL phase washed five times (AgNO3 test for chloride), dried at 80 °C
  and 1e-3 mbar for 3 days; water < 30 ppm (Karl Fischer). No free HFSI.
- **Properties:** FSI PILs liquid, TFSI PILs solid at room temperature (Fig. 1). At 60 °C
  (text): 1,2-DMImFSI η 16.0 mPa s, σ 14.8 mS/cm. Read from Fig. 2: at 30 °C η ≈ 38 mPa s,
  σ ≈ 6 mS/cm, ρ ≈ 1.50 g/cm3 (≈ 1.47 at 80 °C). 1-MImFSI: σ 9.5 (30 °C) and 20.8 mS/cm
  (60 °C).
- **Electrochemistry:** cathodic limit −0.6 to −0.65 V vs Ag (proton reduction) for all
  four; LiTFSI in 1,2-DMImFSI with LFP fails after ~25 cycles at 1C.
- **Not there:** excess base, PFG-NMR, ionicity, Walden plot.
- **For P1:** (1) Aveiro can make the 1:1 PIL this way and add DMIm for excess base; no
  HFSI handling. (2) ρ, η, σ vs T of the 1:1 PIL are the validation targets for the MLMD
  1:1 state (text values at 60 °C are exact, 30 °C values are read from a figure).

## [6] Moses & Arntsen, PCCP 25, 2142 (2023) — [C2HIm][TFSI] + imidazole (AIMD)

- **System:** 16 [C2HIm][TFSI] + 0, 8, 16, 32 Im (x_Im = 0, 0.33, 0.50, 0.67), 343 K.
  Classical NPT/NVT 10 ns each (CL&P/OPLS, LAMMPS) before AIMD (Section 2).
- **Level:** CP2K BLYP-D3, TZV2P, GTH, 0.5 fs; NVT 20 ps + 80 ps production, two runs per
  composition. Data on request only.
- **Charge position:** N holding the labile H; for a relay Im (accepts, then donates its
  other H) a time-weighted interpolation between its two N (Section 3.1, Fig. 2).
- **Results:** TFSI never accepts the proton. Hops per ps 0, 3.28, 7.38, 10.28 (whole box,
  rattling included; Table 1). Transferred fraction (H–N < 1.33 Å) 4.6, 13.4, 22.7 %.
  D_charge/D_C2HIm 1.70, 3.39, 4.42 for x = 0.33, 0.50, 0.67, a trend opposite to PFG-NMR
  (their ref. 21). Wires: none at x = 0.33 (cations isolated or in dimers; the proton hops
  to Im and back, and long-range motion waits for reorientation); 13 % of cations in wires
  ≥ 4 at 0.67 (Fig. 7). F(δ) barrier ~2.4 kcal/mol, no trend with x (Fig. 8). Charge
  correlation c(t), triexponential: τ1 0.06–0.12 ps, τ2 0.8–1.7 ps, τ3 2474/772/427 ps
  (x = 0.33/0.50/0.67), longer than the 80 ps runs (Table 2); rattling filter: return
  within 0.5 ps counts as no hop. Slowest orientational time 555 ps (0.50), 372 ps (0.67).
- **For P1:** (1) BLYP-D3 again. (2) x = 0.33 is the regime DMIm is always in (no N–H on
  the base): expect hop-and-return and transport limited by reorientation. (3) AIMD vs
  NMR disagree on the trend, so the comparison with experiment must compare like with like.
  (4) Analysis kit: δ with an acceptor criterion, charge c(t) with a rattling filter,
  triexponential fits, H-bond c(t), wire lengths.

## [7] Otero-Lema et al., Mater. Today Energy 53, 102018 (2025) — [HEIM][TFSI] + EIM

Closest prior work: the excess base (1-ethylimidazole, EIM) has no N–H, as DMIm, so the
only structural path is the relay between N-alkyl bases.

- **System:** [HEIM][TFSI] doped with neutral EIM or HTFSI: 90 ion pairs + 10 neutral
  molecules in the NNFF production (Section 2.3).
- **Labels and model:** GPAW, vdW-DF (Cooper exchange), DZP; 1,000 configurations from
  small boxes (7 ion pairs + 5 neutrals): 500 from polarizable MD, then 500 from 250 fs
  runs of the generation-1 model; NeuralIL (ResNet, committee of 10). No active learning
  beyond two generations, no long-range term mentioned (Section 2.3).
- **Sampling:** JAX MD, NVT, 1.3 ns at **448 K**, one trajectory; at 300 K the NNFF showed
  no proton diffusion for at least 500 ps (Section 2.3; SI 3.6.1).
- **Transfer analysis:** vacant-cage autocorrelation functions with cutoffs 1.3/1.5/2.0 Å
  (Eq. 4, Fig. 8); PMF along ξ = r_a − r_d projected on the donor–acceptor axis
  (Eq. 5, Fig. 9); number of acceptor sites visited per H, N(t) (Fig. S24).
- **Results:** transfer barrier [HEIM]+→EIM ~1.5 kcal/mol (static B3LYP-D3(BJ)/
  6-311++G(d,p), implicit medium; Fig. 5a). The NNFF PMF shows the bottleneck is forming
  the H-bonded donor–acceptor dimer, ~4 kcal/mol (A± → C±, Fig. 9), not the transfer.
  ~80 % of H never jump, ~20 % jump once, ~1 % visit three sites (Fig. S24).
  D_H/D_N = 1.058 from MSDs (Fig. 10). Excess HTFSI: no transfers (dimer barrier ≥ 8
  kcal/mol). The polarizable CL&Pol model reproduces density and viscosity of the pure PIL
  at 298 K. Data and inputs: doi:10.5281/zenodo.14697374.
- **Not done there:** 300 K statistics, replicas, conductivity split (only D_H/D_N),
  comparison with an alkali cation, FSI, base series, condensed-phase label level for the
  barrier, NQE.
- **For P1:**
  1. Transfers at 300 K may be too rare for ns statistics; P1 needs a design that gives a
     decisive answer if they are (positive control, high-T points, NQE check).
  2. The dimer population, not the transfer barrier, is the quantity to measure.
  3. Novelty against [7]: 300 K statistics with replicas, FSI, H+ vs Na+, conductivity
     split, NQE check, experiment.

## [8] Muñoz et al., PNAS 123, e2530367122 (2026) — azole:carboxylic acid electrolytes

- **Systems:** 1:1 mixtures of eleven azoles (1HIm, 1MIm, 2MIm, 4MIm, 1,2DMIm, triazoles,
  ...) with acetic (AA) or levulinic acid (LA); composition scans of 1HIm:AA and 1MIm:AA.
  1,2DMIm:AA at 298 K: σ 2.36 mS/cm, η 10.69 mPa s, ΔpKa 3.45 (SI Table S1).
- **Labels and model (SI S8):** CP2K 7.1, **BLYP-D3**, TZVP-MOLOPT, 450 Ry, GTH; 2,278
  periodic configurations by query-by-committee from MD and PIMD; equivariant transformer
  (TorchMD-Net, 8 Å cutoff, 171k parameters); force RMSE 38 (1HIm:AA) and 44 meV/Å
  (1MIm:AA); no long-range term. Functional test (SI Fig. S28): BLYP vs B3LYP labels on the
  same configurations, RPMD diffusion vs experiment: BLYP follows the measured trend,
  B3LYP does not.
- **Simulation (SI S9–S10):** 60 molecules per box (17.6–19.2 Å) at experimental density,
  298 K; classical 3 × (50 + 200) ps; PIMD 20 beads, 3 × (10 + 50) ps; RPMD NVE 450–500 ps
  for D; D finite-size corrected with the experimental viscosity; proton defect tracked by
  nearest-acceptor assignment.
- **Results:** 1MIm:AA: the proton stays on the acid at high 1MIm content and no
  1MIm–1MIm transfer is seen (p. 5, Fig. 3B); 1MIm–1MIm H-bonds ~1 or fewer per box
  (Fig. 2A); σ peaks at ~15 mol% 1MIm and falls with more 1MIm (SI Table S9: 8.65 → 1.02
  mS/cm from 15 to 85 mol%). 1HIm:AA: Grotthuss contribution from ≥ 50 mol% (RPMD split,
  Fig. 2E); PFG-NMR onset criterion: D_NH-OH ≥ 10 % above the molar-weighted average
  (> 45 mol%, Fig. 2B). Classical-nuclei barriers differ strongly from PIMD (SI Fig. S27):
  Im–Im ~2.3–2.6 kcal/mol classical vs ~1 kcal/mol PIMD (read from figures).
  Imidazolium lifetime τ3 368–2170 ps (SI Fig. S31), beyond the runs.
- **For P1:** (1) BLYP-D3 as label level has a published transport test in a close
  chemistry. (2) N-methylated azoles conduct protons poorly; but in [8] the acid is weak,
  so 1MImH+ donors are scarce; our superacid case (full protonation, excess base) is not
  covered. (3) NQE matter for absolute rates. (4) Competition: this group measured
  1,2-DMIm (with carboxylic acids) but did not simulate it.

## [9] Hansen et al., Adv. Sci. e77781 (2026) — imidazole:levulinic acid DES

- **System:** Im + LA, 0–100 mol% Im; experiment (DSC, BDS, rheology, PFG-NMR, SANS) at
  298 K. Same NYU/Gurkan team as [8].
- **Labels and model (Section 4.10, SI):** AIMD seeds 33/50/66 % Im, CP2K 7.1, **PBE-D3**,
  TZVP-MOLOPT, 450 Ry, 300 and 383 K, ~45 ps each; TorchMD-Net (reactive proton as its own
  atom type), committee of 4, ~2,100 configurations (a third gas-phase monomers and
  dimers); force RMSE 58 meV/Å; no long-range term. F(δ) and RDFs of the MLIP checked
  against AIMD at 383 K (SI Fig. S4).
- **Methods (SI):** σ by Green–Kubo with ML Hirshfeld-I charges; D_H+ by defect tracking;
  D_NH-OH as the PFG-NMR analogue; Yeh–Hummer correction with experimental η; H-bond
  cutoffs from the 2 kT contour of −kT ln P(r, θ); P2 reorientation τ3 1.0–2.3 ns from
  300 ps runs (SI Table S2).
- **Results:** PIMD lowers the Im–Im barrier from ~1.5 kBT to ~0.5 kBT (Section 2.5, SI
  Fig. S3) and lengthens chains (SI Table S3); classical MD misses the σ trend, RPMD
  follows it. Caveat (Section 2.2): D_NH-OH from PFG-NMR mixes molecular and exchange
  motion; the structural share cannot be extracted from it alone.
- **For P1:** (1) NQE check needed before absolute rates are stated. (2) Validate the MLIP
  F(δ) against AIMD at high T. (3) PFG-NMR is a qualitative Grotthuss test only.

## [12] Long, Atsango, Napoli, Markland, Tuckerman, arXiv:2110.13357 — excess proton in imidazole

- **System and level:** 64 Im + 1 excess proton (no counter-ion), 384 K; MTS AIMD with a
  DFTB3 reference and revPBE-D3/TZV2P/400 Ry corrections; 7 trajectories, ~1 ns in total;
  AI-PIMD 15 ps.
- **Results:** D(Imi*) 0.47 vs D(Im) 0.06 Å²/ps. F(δ = 0) 1.6 kcal/mol, lowered by
  1.3 kcal/mol in AI-PIMD. Protonation C(t): 0.21 / 2.9 / 25.6 ps; with rattling (hop
  reversed by the next hop) removed, 2.25 / 21.4 ps; chain-protonation C(t) 40.6 ps.
  H-bond criteria from the kT contour of F(r, θ) (N···N ≤ 3.09 Å, N···H ≤ 2.11 Å,
  θ ≤ 21.5°). 1D random walk on a chain: MSD(∞) = (n² + 2) d²/6.
- **For P1:** the analysis definitions to adopt (δ, rattling, triexponential C(t), H-bond
  criteria from F(r, θ)); for DMIm the chain C(t) becomes a pair C(t) [Inf].

## [13] Atsango, Tuckerman, Markland, JPCL 12, 8749 (2021) — imidazole vs 1,2,3-triazole

- **Level:** CP2K revPBE-D3, TZV2P, 400 Ry, with multiple time-stepping (DFTB3 reference,
  i-PI); 64 molecules + 1 excess proton; ~1–1.6 ns per liquid (SI Section I).
- **Analysis:** δ = r(N_a–H*) − r(N*–H*); CEC = the molecule with two acidic H; proton
  MSD split into vehicular and structural parts (SI Table S2); hops classified as
  rattling (reversed by the next hop) or productive (SI Table S3); protonation population
  correlation functions with triexponential fits (SI Section V).
- **Results:** in imidazole at 384 K the δ distribution peaks at ±0.6 Å with a
  ~1.6 kcal/mol barrier; > 90 % of hops are rattling, 8.0 % productive (main text p. 2).
  2H-Tri (300 K): barrier 1.6 kcal/mol, D_p 0.020 vs D_mol 0.019 Å²/ps (Table I), i.e. no
  structural diffusion; protonation τ3 1604 ps, not converged (SI Table S4).
- **For P1:** raw hop counts overstate transport, so the reading rule must count
  productive hops; the vehicular/structural MSD split is a ready method for our
  conductivity split. The δ barrier alone does not predict transport, so a cluster δ scan
  cannot decide the P1 question.

## [22] Fileti et al., J. Energy Storage 180, 124255 (2026) — paper 1 (NaFSI with DMIm, Im, MPy)

- **AIMD (Section 2.4, Table 1):** CP2K, BLYP-D3, DZVP-MOLOPT-SR-GTH, 350/40 Ry, SCF 1e-6,
  NVT 300 K, "equilibrated for 5 ps, followed by a 30 ps production run". The legacy step
  counters show ~2.5 ps of equilibration (`docs/legacy-data.md`). Table 1 gives the Im
  box as 17.32 Å; the legacy files 17.21 Å.
- **Results:** structure only (RDF, CN, enrichment, SDF, no-D3 test); no dynamics from the
  AIMD. Experiment at 298 K: NaFSI/DMIm 1:4 η 49.3 ± 3.7 cP, σ 1.24 ± 0.02 mS/cm;
  NaFSI/MIm 1:4 η 13.4 ± 2.0 cP, σ 2.83 ± 0.01 mS/cm.
- **For P1:** an AIMD H+ vs Na+ comparison can only be structural; Na dynamics must come
  from the MLMD (D1).

## [36] Kostal, Mason, Martinez-Seara, Jungwirth, JPCL 14, 4403 (2023) — D3 on metal cations

Read in full 2026-12-16 (`kostal2023-jpcl.pdf`; SI not read).
- **Problem:** D3 gives a cation the C6 of its neutral atom; polarizability of Na 24 Å³ vs
  Na+ 0.18 Å³ (p. 4403). D4 only slightly reduces the artifact (p. 4404, SI).
- **Gas phase (Fig. 1):** revPBE-D3 vs CCSD(T) (def2-TZVPP, counterpoise): spurious
  stabilization of 10–30 kJ/mol near the neutral-pair vdW minima, cation–water at 3–4 Å
  and cation–cation at 4–5 Å; revPBE without D3 follows CCSD(T). Relative effect larger
  for Na+ and K+ (weaker electrostatics) than for Li+ and Ca2+.
- **AIMD (Table 1, Figs. 2–3):** CP2K 9.1, revPBE, D3 two-body with zero damping, TZV2P,
  400 Ry, GTH, NVT 300 K. D3 on Na+: Na–O peak 2.48 vs 2.43 Å (experiment 2.38), CN 6.04
  vs 5.32 at infinite dilution (experiment 5), 5.63 vs 5.19 in 4 M NaCl; Na–Na first
  peak much higher; Na–Cl first maximum and minimum shifted by ~0.2–0.3 Å. K+ larger
  (CN 7.70 vs 6.39, experiment 6.1); K+ structure factor agrees better with neutron data
  without D3 on K (Fig. 5).
- **Fix:** zero D3 for every pair that involves the metal cation; keep it for molecules
  and anions.
- **For P1:** our D3 is the same variant (`TYPE DFTD3`, zero damping, two-body) and the
  Na C6 do not depend on the functional, so the artifact is present in BLYP-D3; its size
  differs through the damping parameters [Inf]. Paper 1 ([22]) ran D3 on Na; the owner's
  2026 reruns exclude it (`D3_EXCLUDE_KIND 7`, `docs/legacy-data.md`). Not tested on
  molecular cations (DMImH+). Decision: ADR-0106 (D3 off for pairs with a metal cation
  in every label).
