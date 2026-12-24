# BRAINSTORM — the H+ arm of the DMIm–FSI series (protic N-heterocycle electrolytes)

- Date: 2026-12-10. Written by the agent for the owner (Eudes Fileti) and collaborators.
- Replaces, for this system, candidate E of "MLMD-only Liquid Electrolyte Scout (Oct 2026)"
  (`data/background/`, not in git). Sits under FAPESP Objective 2 (`docs/background/fapesp-objective2.md`).
- Tags: **[Lit]** reported in a cited source (abstract or indexed excerpt unless marked
  **[Full]**); **[Local]** measured from the owner's files on neumann (path given);
  **[Inf]** the agent's inference; **[UNVERIFIED]** citation detail not checked against
  Crossref/arXiv. Nothing here is a project claim (`docs/claims.md` is empty).
- Limits of this sweep: web search only (40 queries, list at the end). RSC, ChemRxiv, PMC
  and Wiley pages refused automated reads, and neumann has no PDF text extractor, so the
  methods of refs [6]–[9] are known from abstracts only. Competition levels are lower bounds.
- **Revised 2026-12-10 after the full texts** of [4], [6]–[9], [12], [13], [22]
  (notes and synthesis: `docs/background/papers.md`): §1 item 7–8, §2, §3, §5, §6, §7, §8,
  §10, §11, §12, §13 and the references changed; decisions in §11 and ADR-0102.

---

## 1. Bottom line

1. **HFSI + DMIm is a protic system, not a coordination eutectic.** At 1:1 it is the protic
   ionic liquid (PIL) [DMImH][FSI], already made and tested as a battery electrolyte [4].
   The proton binds N3 covalently. The FAPESP hypothesis "H+ > Li+ > Na+ > K+, weaker
   cation–N and cation–π interaction" therefore does not put H+ on the same scale:
   protonation is a reaction, coordination is not. Proposal: treat H+ as the
   *protonation limit* of the series, and compare it with the alkali cations only on
   observables they share (N-site occupancy and exchange time, ionicity, Walden position,
   mixing enthalpy).
2. **The physics needs excess base.** A proton can only move between molecules when free
   DMIm is present (x_DMIm > 0.5): DMImH+ + DMIm ⇌ DMIm + DMImH+ is a symmetric transfer.
   DMIm has no N–H (N1 is methylated), so the neutral base cannot donate and the
   imidazole-type N–H···N chain is impossible; the 2-methyl group flanks the only acceptor
   (N3). The open question is whether *pair transfer + reorientation* ("relay") adds
   measurably to conductivity, and what the 2-methyl group does to it.
3. **Correction to the scout: the closest system is already simulated.** A neural-network
   force field study of [HEIM][TFSI] (1-ethylimidazolium, an N-alkyl imidazolium) found
   proton transfer only with excess deprotonated base, controlled by the cost of forming
   the donor–acceptor dimer, not by the transfer step [7] (Salanne/Serva/Varela groups,
   2025). AIMD of [C2HIm][TFSI] + imidazole found proton wires whose length grows with
   added imidazole [6]. ML-accelerated path-integral MD of imidazole + carboxylic acid
   electrolytes found Grotthuss transport above ~45 mol% azole [8], and nuclear quantum
   effects drive it in an imidazole/levulinic acid eutectic [9].
4. **Still open** (gaps G1–G7, §4): no 2-substituted imidazolium (DMImH+) with excess base;
   no DMIm/MIm/Im series under one protocol; no FSI-based protic system simulated with an
   MLIP; no vehicular/structural/cross split of σ from ns MLMD for a PIL + base; no
   H+/Li+/Na+/K+ comparison in one matrix; no data on off-stoichiometric HFSI:DMIm.
5. **Verdict.** Still a valid MLMD-only target. Scout score 19/25 stays, redistributed:
   novelty 4 → 3 (because of [6]–[8]), MLMD-only 4 → 5 (dimer formation is a slow
   collective event; [7] shows it controls the rate). Worth doing as a *controlled series*
   (DMIm vs MIm vs Im at fixed HFSI) with an experimental Grotthuss test (PFG-NMR,
   Coutinho). As "MLMD of HFSI + DMIm" alone it is an incremental follow-up of [7].
6. **The group already has most of the infrastructure** (§9): BLYP-D3 AIMD of NaFSI/DMIm
   (1:1, 1:4, 1:8), NaFSI/Im, NaFSI/MPy, pure DMIm, and 30,000 PBE-D3 relabelled
   NaFSI/DMIm frames. A Na → H swap on the paper-1 boxes gives H+ seeds with no new force
   field.
7. **First jobs** (revised 2026-12-10): AIMD seeds of HFSI:DMIm 1:1, 1:4, 1:8 (jobs
   4618–4620, `docs/phase0b-seeds.md`) and of HFSI:Im 1:4 (positive control); label level
   BLYP-D3 (ADR-0102), so Phase 0a shrinks to a label-settings convergence test.
8. **What the full texts changed** (`docs/background/papers.md`): relay between N-alkyl
   bases is rare [6, 7, 8, 13], so a near-zero structural share in DMIm is the likely P1
   outcome. P1 must give a decisive answer either way: Im as positive control (gate, §7),
   a 400 K AIMD segment for transfer frames and MLIP validation, one PIMD check (Q4).

---

## 2. The system: what changes when the cation is H+

| | NaFSI:DMIm (paper 1 [22]) | HFSI:DMIm (this project) |
|---|---|---|
| Bond to N3 | Na···N ion–dipole, RDF peak at 240 pm [Lit 22] | covalent N3–H [Inf] |
| 1:1 | contact pairs; CN(Na···N) 1.5, CN(Na···O) 1.0 [Lit 22] | [DMImH][FSI] PIL [Lit 4]; fraction of neutral HFSI + DMIm open (below) |
| 1:4 | CN(Na···N) 0.8, CN(Na···O) 0.4 [Lit 22] | 1 DMImH+ : 3 DMIm : 1 FSI−; proton can move to a free DMIm |
| Transport | vehicular; ionicity above most DES on the Walden plot [Lit 22] | vehicular + possible structural (relay) |
| Why MLMD | longer sampling (a polarizable FF could do it) | bond breaking and forming + ns statistics |

**Acid–base strength.** 1,2-dialkylimidazoles are more basic than 1-alkylimidazoles: series
fits give pKa(aq) ≈ 8.0 for the conjugate acid of the 1,2-dialkyl series vs ≈ 7.2 for
1-alkyl [Lit, review table PMC9201807]; for 1,2-dimethylimidazolium itself 8.21, with
1-MIm 7.4 and Im 6.95 [Full 8, SI Table S1, citing ref. 35]. HFSI: one source gives
aqueous pKa 1.28 [UNVERIFIED]; colourless liquid, mp
17 °C, bp 170 °C, slow hydrolysis to HF, H2SO4 and amidosulfuric acid [Lit, patent and
review excerpts]. If pKa 1.28 holds, ΔpKa ≈ 6.9, below the ΔpKa > 8–10 range where PILs
behave as fully ionic on the Walden plot [Lit, via reviews of Angell's work]; ionicity of
[DMImH][FSI] at 1:1 is then not settled [Inf]. MLMD counts neutral HFSI directly; the
closest experiment is 15N NMR of base protonation [Lit 31].

**Molecular constraints (where the hypotheses come from)** [Inf]:
- DMIm: one acceptor (N3), no donor. DMImH+: one donor (N3–H). After a transfer the new
  DMImH+ points its N–H back at the old partner; the proton moves on only after a rotation
  or the arrival of another DMIm. This is a relay, not a chain.
- The 2-CH3 sits next to N3 in donor and acceptor: a steric cost on the head-on
  N–H+···N dimer that [7] identified as rate-controlling. It also removes the acidic C2–H
  (no carbene path, no C2–H···anion hydrogen bond).
- Controls: **MIm** (N-alkyl, no 2-Me) has the same relay topology without the 2-Me
  hindrance and isolates sterics; **Im** (free N1–H) lets the neutral base donate and
  allows chains [6, 8, 12] and isolates topology. **2-MeIm** (N–H + 2-Me) would complete a
  2 × 2 design.
- Paper 1 already used DMIm and Im (AIMD) and MIm (experiment) with Na+, so the same base
  set gives a cation × base design across both papers.

---

## 3. State of the art

**Experiments**

| Ref | System | Key result | Relevance |
|---|---|---|---|
| [1] Susan, Noda, Mitsushima, Watanabe, Chem. Commun. 2003 | Im:HTFSI, several ratios | off-stoichiometric mixtures melt below salt and pure components; σ rises with Im fraction; fast exchange between ImH+ and Im (PFG-NMR); Grotthuss + vehicular | the experimental template: same design, other base/acid |
| [2] Noda et al., J. Phys. Chem. B 2003 [UNVERIFIED] | Im:HTFSI | NMR diffusion; DC polarization confirms proton conduction | benchmark protocol |
| [3] Hoarfrost, Tyagi, Segalman, Reimer, J. Phys. Chem. B 2012 | [Im][TFSI] + excess Im | QENS + PFG-NMR: proton hopping, less frequent at higher T, still significant at 120 °C | NMR/QENS signature of hopping |
| [4] Stettner, Walter, Balducci, Batteries & Supercaps 2019 | [1,2-DMImH][FSI], [1,2-DMImH][TFSI], MIm analogues | [Full] made by metathesis (HCl salt + LiFSI in water), no free HFSI; ρ, η, σ vs T (1,2-DMImFSI at 60 °C: η 16.0 mPa s, σ 14.8 mS/cm); LiTFSI in [1,2-DMImH][TFSI] best with LFP | the 1:1 end point exists; validation data for MLMD at 1:1; synthesis route for Aveiro |
| [5] Menne, Vogl, Balducci, Chem. Commun. 2015 | first FSI PIL (pyrrolidinium) | ESW and Li-ion use | FSI PIL electrochemistry |
| [22] Fileti et al., J. Energy Storage 2026 (paper 1) | NaFSI with DMIm, MIm, Im, MPy | sp2 N coordination drives DEE formation; η 49.3 cP, σ 1.24 mS/cm at 298 K (DMIm 1:4) | the Na+ reference for this project |
| [20] Xiong 2023; [21] Pei 2022 | NaFSI/DMIm; Li–N DMIm gel | DMIm DEEs for Na and Li metal | alkali arms |
| [23] Wang ... Sjödin, ACS AMI 2021 | rocking-chair proton battery, non-stoichiometric PIL | PILs with excess base as proton-battery electrolytes | application |
| [24] Liao 2022; [26] Nat. Mater. 2025; [27] Adv. Sci. 2025 | PPA; H3PO4 electrolytes; H3PO4 in EMImOTf | proton batteries beyond water; structural vs vehicular split; MoO3 ‖ Cu–Fe PBA | application; PBA link to Objective 3 |
| [25] Wu et al., Nat. Energy 2019 | PBA proton host | Grotthuss through lattice water | PBA link |

**AIMD**

| Ref | System | Method | Key result |
|---|---|---|---|
| [6] Moses & Arntsen, PCCP 2023 | [C2HIm][TFSI] + Im0 | AIMD BLYP-D3/TZV2P, 343 K, 2 × 80 ps [Full] | proton wires; wire length and D_proton grow with Im0; without wires (x = 0.33) hop-and-return, long-range motion limited by reorientation (τ3 0.4–2.5 ns) |
| [10] Ingenmey, Gehrke, Kirchner, ChemSusChem 2018; [11] Wylie et al. 2023 | MIm + acetic acid (pseudo-protic) | AIMD | mostly neutral species, high σ via Grotthuss-like relay along acid chains |
| [12] Long, Atsango, Napoli, Markland, Tuckerman, arXiv 2021 | excess proton in liquid imidazole, 384 K | ns AIMD (MTS with DFTB reference), revPBE-D3 [Full] | D(defect) ≈ 8 × D(imidazole): structural diffusion dominates; AI-PIMD lowers the δ barrier by 1.3 kcal/mol |
| [13] Atsango, Tuckerman, Markland, arXiv 2021 | imidazole vs 1,2,3-triazole | ns AIMD, revPBE-D3 [Full] | D_proton differs by up to 25× with the same δ barrier (1.5–1.6 kcal/mol); > 90 % of hops are rattling; chain linearity and blocking |

**ML / MLMD**

| Ref | System | Method | Key result |
|---|---|---|---|
| [7] Otero-Lema, Goloviznina, Varela, Salanne, Montes-Campos, Serva, Mater. Today Energy 2025 | [HEIM][TFSI] doped with excess base or excess acid | NNFF + polarizable MD + DFT barriers [Full] | transfer only with excess base; dimer formation cost > transfer cost; 448 K: D_H/D_N = 1.058; 300 K: no proton diffusion in 500 ps |
| [8] Muñoz et al., PNAS 2026 | azoles (incl. 1MIm, 1,2-DMIm) + acetic or levulinic acid | MLP on BLYP-D3 labels, PIMD/RPMD + NMR [Full] | Grotthuss more likely > 45 mol% azole; imidazole chains; no 1MIm–1MIm transfer; BLYP labels follow the measured D trend, B3LYP does not |
| [9] Hansen et al., Adv. Sci. 2026 | imidazole/levulinic acid DES | MLP on PBE-D3 labels, PIMD/RPMD [Full] | NQEs promote imidazole protonation and chain formation; classical MD misses the σ trend |
| [14] Lagerweij ... Vlugt, J. Phys. Chem. B 2025 | KOH(aq) | MLFF, ~50,000 transfer events | σ vs T matches experiment; H-bond loss of OH− is rate-limiting |
| [15] J. Phys. Chem. C 2025 (arXiv 2501.04876) | CsH2PO4 solid acids | MACE foundation + fine-tuning | 1 ps of AIMD fixes RDFs; ns MLMD needed for converged D and Ea; long AIMD gets trends wrong |
| [16] Montes-Campos ... Varela, Madsen, JCIM 2022 | EAN (protic IL) | NeuralIL | IL NNFF baseline (proton transfer not tested) |
| [28] Shayestehpour & Zahn, JCTC 2023; [30] Chem. Mater. 2025 (NEP) | DES; imidazole ILs | MLIPs | IL/DES MLIP practice |
| [17] Cheng 2025; [18] Kim 2025 | LES long-range | latent Ewald | long-range for ionic liquids; σ under field |

---

## 4. Gaps (what was not found)

Search-limited: "not found" means not in 40 web queries, not "does not exist".

- **G1.** No AIMD or MLMD of a 2-substituted imidazolium PIL (DMImH+) with excess base
  ([8] measured 1,2-DMIm with carboxylic acids but simulated only 1HIm and 1MIm).
- **G2.** No controlled base series (DMIm, MIm, Im) at fixed acid and protocol. [6], [7], [8]
  differ in acid, cation, method and temperature.
- **G3.** No FSI-based protic system with an MLIP (TFSI in [6], [7]; carboxylic acids in
  [8], [9]).
- **G4.** No vehicular/structural/cross split of σ from ns MLMD for PIL + base; [14] did it
  for KOH(aq).
- **G5.** No study placing H+ beside Li+/Na+/K+ in one solvent matrix with one model.
- **G6.** No K+/DMIm electrolyte at all (experiment or simulation).
- **G7.** No experimental phase diagram, σ, η or PFG-NMR for off-stoichiometric
  HFSI:DMIm (only the 1:1 PIL [4]).

---

## 5. Research questions and hypotheses

Each becomes an experiment doc with a reading rule before its MLMD output is analysed
(ADR-0017). Thresholds below are placeholders until then.

- **Q1 (core).** In HFSI:DMIm with excess base, how often does DMImH+ → DMIm transfer, and
  what fraction of σ is structural? **H1:** transfer is dimer-limited, as in [7], and the
  2-Me group lowers the N–H+···N dimer population, so the structural fraction orders
  DMIm < MIm < Im at equal x and T. *Falsified if* the productive-transfer frequency per
  proton in DMIm is not lower than in MIm. P1 tests DMIm against Im (positive control,
  gate in §7); MIm (sterics) is P2. [6, 7, 8, 13] make a structural share near zero in
  DMIm the likely outcome; P1 then reports it as a bound with its interval.
- **Q2.** Is there a base fraction above which structural transport switches on (cf. > 45
  mol% azole in [8])? Grid HFSI:base = 1:1, 1:2, 1:4, 1:8. *Falsified if* the structural
  fraction is flat in x within its error.
- **Q3 (protonation vs coordination).** For H+, Li+, Na+, K+ in DMIm/FSI at 1:4: N3
  occupancy, exchange time, ionicity (Einstein–Helfand vs Nernst–Einstein), mixing
  enthalpy. **H3:** H+ has the longest N3 residence yet the only non-vehicular channel.
  *Falsified if* the H+ conductivity has no structural part (then H+ is just the most
  tightly bound cation).
- **Q4 (NQE).** How much does PIMD change the transfer frequency and D_H in the relay
  regime? H/D isotope effect on σ as the experimental check. *Falsified if* PIMD and
  classical-nuclei rates agree within error. P1 runs one PIMD/TRPMD check at one DMIm
  1:4 state point (transfer frequency and F(δ)), its reading rule fixed first, since
  [8, 9, 12] find NQE lower the N–H+···N barrier by ~1–1.5 kcal/mol; the full NQE study is P2.
- **Q5 (applied, later).** Proton activity and electrochemical window of excess-base
  HFSI:DMIm vs Im analogues; compatibility with a PBA proton host (Objective 3, [25, 26]).

---

## 6. Analyses catalogue

| Quantity | How (definition) | Tool | Compare with |
|---|---|---|---|
| RDF, CN, SDF (N–H, N···N, H···O/N of FSI) | as paper 1 (same rmin rule) | TRAVIS, MDAnalysis | paper 1 (Na), AIMD |
| Proton host and events | each transferable H on its nearest acceptor (N3 of bases, N or O of FSI); rattling = hop reversed by the next hop, productive = not reversed [Full 13]; [6] counts a return within 0.5 ps as no hop | own script (`src/`) | [6, 7, 13, 14] |
| Productive vs return hops | return probability; waiting-time distributions; rates k(x, T); protonation population C(t), triexponential, with and without rattling; pair C(t) for the relay [Inf] | own script | [6, 12, 13, 14] |
| Dimer population and lifetime | N–H+···N pairs (distance + angle cut); free energy of dimer formation | own script | [7] |
| Reorientation of N3–H | C1(t), C2(t) of the N–H vector; correlation with next transfer | own script | [12, 13] |
| Free energy of transfer | 2D F(δ, R_NN), δ = d(Na–H) − d(Nb–H); umbrella or metadynamics on the MLIP | PLUMED + LAMMPS | AIMD at 400 K (1:4 seed); [6, 12, 13] |
| Chains / percolation | H-bond graph (criteria from the kT contour of F(r, θ) [Full 9, 12]); chain-length distribution | NetworkX | [6, 8] |
| D per species | MSD of DMIm, DMImH+, FSI−, transferable H; Yeh–Hummer correction with the experimental η [Full 8, 9] | MDAnalysis | PFG-NMR (1H N–H, 1H ring, 19F) |
| PFG-NMR analogue | D_H(all transferable H) vs D(ring CH3 of all bases): ratio > 1 is a qualitative sign of structural transport only; D_NH is an apparent D [Full 9] | own script | [1, 3, 8] |
| σ total | Einstein–Helfand with fixed integer charges per atom (transferable H +1, FSI −1, bases 0): the polarization stays continuous across transfers, so σ is exact for this charge topology [Lit 19 + Inf] | own script | experiment; LES-charge σ |
| σ split | vehicular (molecular centres) + structural (jumps) + cross; Onsager matrix; proton MSD split as [13] SI Table S2 | own script | [13, 14] |
| Ionicity, Walden | Haven ratio; Walden vs paper 1 | own script | [22] |
| Viscosity | Green–Kubo / Einstein, replicas | LAMMPS | [4], paper 1 |
| Density, excess enthalpy | NPT; H^E(x) | LAMMPS | experiment (Coutinho) |
| Vibrational spectra | VDOS (as paper 1); IR from dipoles (N–H stretch, shared-proton continuum) [Inf] | TRAVIS; dipole model | FTIR/Raman |
| Neutral HFSI fraction | H on FSI vs on base at 1:1 | own script | 15N NMR [31] |
| NQE | TRPMD/PIGLET on the MLIP; H/D | i-PI + MLIP | [8, 9] |

---

## 7. Dataset construction (draft; decisions in §11)

**Principles** (carried over from the group's other MLFF repos): one label level, one CP2K
version and input for every frame; sampling energies never mixed with labels; train/test
splits by trajectory, never by frame; print dipoles and charges with every label (the
ZnCl2 MACE-LES over-structuring was traced to missing dipole data [scout]); stress tensor on.

**Phase 0a — label settings (revised 2026-12-10).** The label level is BLYP-D3 with
GTH-BLYP pseudopotentials (ADR-0102), so no functional is chosen here. (i) Convergence of
the label input: basis (DZVP-MOLOPT-SR vs TZV2P-MOLOPT) and cutoff (350/450/600 Ry) on a few
seed frames, forces and stress; criterion fixed in its doc before the runs. (ii) Optional,
in parallel, not a gate: error of BLYP-D3 on the [DMIm-H···DMIm]+ binding energy and
transfer barrier against a higher reference (D7). The previous multi-functional δ scan is
dropped: the δ barrier does not discriminate transport [Full 13].

**Phase 0b — seeds** (`docs/phase0b-seeds.md`). Na → H swap on the paper-1 final boxes
(1:1, 1:4, 1:8): H on N3 of the DMIm nearest each Na, Na removed; GEO_OPT, EQUIL 2.5 ps,
PROD 5 ps (paper-1 level and thermostat, 300 K). Submitted 2026-12-10 (jobs 4618–4620).
Added 2026-12-10: (a) HFSI:Im 1:4 from the paper-1 NaFSI:Im box by the same swap
(positive control; `src/swap_na_h.py` must first exclude N–H nitrogens from N3);
(b) after its PROD, the 1:4 seed gets a 400 K NVT AIMD segment (length TODO(owner)) for
transfer configurations and for the MLIP vs AIMD check of F(δ) [as Full 9, SI Fig. S4].
1:2 is an MLMD state only.

**Gate for the second base** (criterion fixed 2026-12-10, before any MLMD; D3): Im 1:4
enters the P1 MLMD if, in DMIm 1:4 at 300 K, the structural part of the proton MSD (split
as [13] SI Table S2) has a 95 % interval over independent replicas that includes zero;
otherwise MIm becomes the second base. Replicas and the interval method are fixed in the
experiment doc.

**Phase 1 — first dataset.** Decorrelated AIMD frames (stride ≥ 20–50 fs [Inf]) at 300
and 400 K; frames biased on DMImH+···DMIm dimer formation (δ windows only if the δ test
asks, ADR-0103); dimers and small clusters on the transfer path; neutral HFSI
conformers. ~2,000–3,000 labels [Inf] (1,000 in [7], 2,278 in [8], ~2,100 in [9],
a third of them gas-phase monomers and dimers).

**Phase 2 — active learning.** Replaced 2026-12-11 by ADR-0103: no iterative active
learning; the Phase 1 set adds 400 K AIMD (1:1, 1:4, 1:8) and AIMD biased on DMImH+···DMIm
dimer formation (1:4, 1:8); after training, labels are added only where a P1 validation
fails, at most two corrections (`docs/phase1-dataset.md`). Amended 2026-12-15 by ADR-0105:
one planned MLMD round (model 0 → uniform + targeted frames → model 1), a second round only
after a failure. Then MIm and Im.

**Alkali merge (only if D1 = unified model).** Relabel a decorrelated subsample of the
legacy NaFSI/DMIm frames at BLYP-D3 (ADR-0102), which matches their GTH-BLYP
pseudopotentials (the legacy relabel used PBE with GTH-BLYP pseudopotentials, §9).

**Measured cost of a label** [Local, legacy REFTRAJ, PBE-D3/DZVP, 650/65 Ry, CP2K 2024.1]:

| System (atoms) | Job, node, layout | Mean s/frame | core-h/frame |
|---|---|---|---|
| NaFSI:DMIm 1:1 (500) | 2910, n10, 64 MPI × 2 | 203 | 7.2 |
| NaFSI:DMIm 1:4 (560) | 2919, n09, 64 × 2 | 196 | 7.0 |
| NaFSI:DMIm 1:8 (520) | 2920, n11 (96 CPUs), 48 × 2 | 151 | 4.0 |

So one batch node gives ~430 labels/day at this level [Inf from the table]; 3,000 labels
≈ 7 node-days, ~2–3 days of wall time on n09–n11 + n12 [Inf]. The BLYP-D3 label cost at
the settings chosen in Phase 0a is measured there.

---

## 8. MLIP training and validation

- **Architecture.** MACE with LES long-range (fully ionic, low-dielectric liquid [17, 18]),
  fine-tuned from a foundation checkpoint and compared with training from scratch; [15]
  found fine-tuning on ~1 ps of AIMD enough for RDFs of a solid acid. A distilled DeePMD
  model (env `deepmd_intel`) for the long Onsager and viscosity runs if MACE is too slow.
- **Validation, before any production.** Force RMSE per element and separately for
  transferable H; F(δ) along the transfer vs AIMD at 400 K (1:4 seed segment); RDFs and
  CNs vs AIMD (paper-1 analysis); ns stability; forces on frames from the ns MLMD (owner,
  2026-12-14): single points at the label input on well-separated frames after ~1 ns of
  DMIm H+ 1:2, 1:4, 1:8 and Na 1:4 at 300 K, error vs the held-out AIMD test; then those
  frames enter training in a planned round (ADR-0105; all P1 states, plus targeted frames)
  and the next model is tested on new MLMD frames; density vs experiment (1:1 from [4], others from Coutinho); σ vs experiment as a
  test, never as a fitting target.
- **Production.** 2,000–5,000 atoms; 10–50 ns per state; 4 compositions × 3 temperatures
  per base; one PIMD/TRPMD check in P1 (Q4). Long enough to fit τ3 inside the run, which
  [6, 8, 9] could not (τ3 0.4–2.5 ns near room temperature). GPU throughput:
  TODO(owner): MACE-LES ns/day on SDumont and on the RTX PRO 4500.

---

## 9. Legacy assets (neumann, read-only: `~/aveiro/DMim`)

Small inputs copied to `data/legacy-inputs/aveiro-DMim/` with `MANIFEST-aveiro-DMim.sha256`;
details in `docs/legacy-data.md`.

| Asset | Content | Level | Use here |
|---|---|---|---|
| `OLD-simulations/{1:1,1:4,1:8}` | paper-1 AIMD, NaFSI:DMIm, 5 + 30 ps | BLYP-D3, 350/40 Ry | Na reference; seeds (Na → H) |
| `OLD-simulations/{1:1-no-grimme,pure,vacuo}` | no-D3 test; pure DMIm; gas-phase DMIm and ion pair | BLYP(-D3) | pure-base reference; cluster seeds |
| `imidazol/`, `pirrol/` | NaFSI:Im 1:4, NaFSI:MPy 1:4, 32.5 ps | BLYP-D3 | Im series reference |
| `11/`, `14/`, `18/` | 2026 reruns 1:1/1:4/1:8 with forces every step | BLYP-D3 | extra sampling |
| `REFTRAJ/{11,14,18}` | 10,000 frames each, every 6th step of the 30 ps runs | PBE-D3, 650/65 Ry, **GTH-BLYP pseudopotentials** | alkali arm labels (see D4) |
| `REFTRAJ/11/benchmark-*` | CP2K MPI × threads benchmarks | — | job layouts |
| `OLD-simulations/classicas/{npt,nvt}/1:1…1:8, dmim-puro` | GROMACS OPLS-AA; density, viscosity, MSD | CMD | CMD baseline; topology templates |

---

## 10. Experimental plan (Coutinho, Aveiro)

- Make [DMImH][FSI] as in [4]: DMIm + HCl → [DMImH]Cl, metathesis with LiFSI in water,
  washing (AgNO3 test), drying (water < 30 ppm); excess base by adding DMIm; mixtures 1:1 →
  1:8; the same with Im (and MIm). No free HFSI is needed. TODO(owner): does Coutinho
  accept this route, and what residual Li+/Cl− is tolerable?
- DSC phase diagram (is the H+ mixture a eutectic, and how deep?), density, viscosity, σ(T)
  for Walden, 1H/19F PFG-NMR (D of N–H vs ring vs FSI: a qualitative Grotthuss test [1, 3];
  D_NH is an apparent D [9]),
  15N NMR (protonation extent), FTIR/Raman (N–H, FSI modes), optional H/D.

---

## 11. Decisions for the owner (before Phase 0)

**Decided 2026-12-10** (owner's ok; journal 2026-12-10): D1 = H+ and Na+ in one model, Na
from relabelled legacy frames only, Li/K in P3; D2 = HFSI; D3 = DMIm now, second base at a
gate after the first DMIm MLMD. Lean plan: no xTB/DFTB; Phase 0a reduced to one δ scan
(BLYP-D3, PBE-D3, PBE0-D3), so §7's functional list and the Li/Na/K binding scans are out.

**Decided 2026-12-10, second set** (owner's ok after the full-text reading; journal
2026-12-10): D4 = BLYP-D3 label level (ADR-0102), legacy REFTRAJ labels stay out, Na frames
relabelled at BLYP-D3; Phase 0a = label-settings convergence (+ optional error bar);
HFSI:Im 1:4 seed now and the gate criterion of §7; one PIMD check in P1; 400 K segment of
the 1:4 seed; seeds keep EQUIL 2.5 ps (paper 1 states 5 ps, the legacy files 2.5 ps).

**Decided 2026-12-24** (owner's ok; journal 2026-12-24): D7 = ORCA, DLPNO-CCSD(T)/def2-TZVPP
with counterpoise as the reference of Phase 0a (ii) (ADR-0108); the [DMIm-H···DMIm]+
binding energy first, the transfer barrier second. D6 = model 0 with the group's A3 recipe
(short-range MACE fine-tuned from MACE-MP-0b3 medium; ADR-0109); LES for model 1 decided
after model 0 (`docs/mlip-validation.md`, M10).

- **D1. Scope.** H+ arm only, or one model for H+/Li+/Na+/K+? *Proposal:* H+ first, labels
  built so they can be merged later (same level, same input).
- **D2. Acid.** HFSI (anion matches the alkali series) or HTFSI (easier experiment)?
  *Proposal:* HFSI in simulation; ask Coutinho before deciding the experiment.
- **D3. Bases.** DMIm only, or DMIm + MIm + Im? *Proposal:* DMIm and Im from the start (Im
  is the topology control; paper 1 already has NaFSI/Im), MIm third.
- **D4. Label level and legacy labels.** Chosen by Phase 0a. The legacy REFTRAJ labels mix
  PBE with GTH-BLYP pseudopotentials: keep them out of the training set, or relabel?
- **D5. Grid.** Compositions 1:1, 1:2, 1:4, 1:8; T = 300, 350, 400 K?
- **D6. MLIP.** MACE-LES fine-tuned vs from scratch; DeePMD distillation for long runs?
- **D7. Reference code for Phase 0a (ii).** CP2K only, or ORCA allowed? (Now only for the
  optional BLYP-D3 error bar.)

---

## 12. Risks

| Risk | Effect | Mitigation |
|---|---|---|
| Transfers too rare in DMIm at 300 K (likely: [6, 7, 8, 13]) | weak statistics | Im positive control (gate, §7); 350/400 K + Arrhenius; biased sampling for F(δ); report a bound with its interval |
| GGA underestimates the transfer barrier [Lit 32] | structural fraction too high | BLYP labels follow measured D trends better than B3LYP [Full 8]; NQE (−1 to −1.5 kcal/mol) partly offsets a GGA underestimate [Inf]; optional error bar (Phase 0a ii); PIMD check (Q4) |
| Short-range MLIP misses collective σ | wrong σ | LES; σ from fixed-charge polarization; compare with experiment |
| HFSI handling in the lab | no experimental check | metathesis route of [4] (no free HFSI); HTFSI fallback |
| Competition ([7] group, [8] group; [8] already measured 1,2-DMIm with carboxylic acids) | scooped | the distinct angles (superacid with excess N-alkyl base, FSI, alkali comparison, converged ns time constants, experiment); preprint early |
| Few transfer configurations in training | model breaks on the transfer path | δ-biased frames from the start |

---

## 13. Paper plan

1. **P1 (6–9 months):** H+ vs Na+ in DMIm/FSI. AIMD seeds (DMIm 1:1/1:4/1:8, Im 1:4),
   MLMD transfer statistics vs x with replicas, Im positive control (gate, §7), one PIMD
   check, 1:1 validated against [4]; measured phase diagram and σ from Aveiro if
   available. J. Phys. Chem. B / Lett. level.
2. **P2:** the base series DMIm/MIm/Im: sterics (MIm) vs topology, σ split, PFG-NMR, NQE.
   Target Chem. Sci. / JACS Au if experiment and MLMD agree on the structural fraction.
3. **P3:** one model for H+/Li+/Na+/K+ (completes FAPESP Objective 2).
4. **Methods note:** σ with proton transfer: fixed-charge polarization vs LES charges vs
   identity reassignment (links to the scout's gap G1).

---

## 14. Inherited from the scout (candidate E) and what changed

- Kept: H+ arm is MLMD-only; Li/Na/K arms are not; alkali transferability paper as a
  companion; PNAS 2026 [8] as benchmark and competitor.
- Changed: [7] (2025) and [6] (2023) were missing from the scout; novelty drops; the
  DMIm-specific angle (no N–H donor, 2-Me sterics) is the new core; the "protic
  N-heterocycle eutectic" label is only justified off-stoichiometry (as for Im:HTFSI [1]).

---

## References

DOIs only where they appeared in a retrieved page or URL. Add to `docs/references.bib`
only after a Crossref/arXiv check.

1. Susan, Noda, Mitsushima, Watanabe. Brønsted acid–base ionic liquids and their use as new materials for anhydrous proton conductors. Chem. Commun. 2003, 938. doi:10.1039/B300959A
2. Noda, Susan, Kudo, Mitsushima, Hayamizu, Watanabe. Brønsted acid–base ionic liquids as proton-conducting nonaqueous electrolytes. J. Phys. Chem. B 2003 [journal/DOI UNVERIFIED]
3. Hoarfrost, Tyagi, Segalman, Reimer. Proton hopping and long-range transport in the protic ionic liquid [Im][TFSI], probed by PFG-NMR and QENS. J. Phys. Chem. B 2012 [DOI UNVERIFIED]
4. Stettner, Walter, Balducci. Imidazolium-based protic ionic liquids as electrolytes for lithium-ion batteries. Batteries & Supercaps 2, 55–59 (2019). doi:10.1002/batt.201800096 (from the accepted manuscript; volume/pages UNVERIFIED)
5. Menne, Vogl, Balducci. The synthesis and electrochemical characterization of bis(fluorosulfonyl)imide-based protic ionic liquids. Chem. Commun. 2015. doi:10.1039/C4CC09665G
6. Moses, Arntsen. Ab initio molecular dynamics study of proton transport in imidazolium-based ionic liquids with added imidazole. PCCP 25, 2142–2152 (2023). doi:10.1039/d2cp03262g
7. Otero-Lema, Goloviznina, Varela, Salanne, Montes-Campos, Serva. Modelling proton transfer in [HEIM][TFSI] ionic liquid. Mater. Today Energy 53, 102018 (2025). doi:10.1016/j.mtener.2025.102018
8. Muñoz et al. Structured electrolytes facilitate Grotthuss-type transport for enhanced proton-coupled electron transfer reactions. PNAS 123, e2530367122 (2026). doi:10.1073/pnas.2530367122
9. Hansen et al. Nonlinear quantum effects drive Grotthuss proton conduction in structured electrolytes based on deep eutectic solvents. Adv. Sci. e77781 (2026). doi:10.1002/advs.77781 (Crossref-checked 2026-12-10)
10. Ingenmey, Gehrke, Kirchner. How to harvest Grotthuss diffusion in protic ionic liquid electrolyte systems. ChemSusChem 11, 1900–1910 (2018). doi:10.1002/cssc.201800436
11. Wylie, Kéri, Udvardy, Hollóczki, Kirchner. On the rich chemistry of pseudo-protic ionic liquid electrolytes. ChemSusChem 2023 [DOI UNVERIFIED]
12. Long, Atsango, Napoli, Markland, Tuckerman. Elucidating the proton transport pathways in liquid imidazole with first-principles molecular dynamics. arXiv:2110.13357 (2021)
13. Atsango, Tuckerman, Markland. Characterizing and contrasting structural proton transport mechanisms in azole hydrogen bond networks using AIMD. arXiv:2110.13915 (2021)
14. Lagerweij, Bougueroua, Habibi, Dey, Gaigeot, Moultos, Vlugt. From Grotthuss transfer to conductivity: machine learning molecular dynamics of aqueous KOH. J. Phys. Chem. B 129, 6093–6099 (2025) [DOI UNVERIFIED]
15. Modelling complex proton transport phenomena: exploring the limits of fine-tuning and transferability of foundational MLFFs. J. Phys. Chem. C (2025). doi:10.1021/acs.jpcc.5c02064 (arXiv:2501.04876) [authors UNVERIFIED]
16. Montes-Campos, Carrete, Bichelmaier, Varela, Madsen. A differentiable neural-network force field for ionic liquids. J. Chem. Inf. Model. 62, 88–101 (2022) [DOI UNVERIFIED]
17. Cheng. Latent Ewald summation for machine learning of long-range interactions. npj Comput. Mater. 11, 80 (2025). doi:10.1038/s41524-025-01577-7
18. Kim et al. A universal augmentation framework for long-range electrostatics in MLIPs. J. Chem. Theory Comput. (2025). doi:10.1021/acs.jctc.5c01400
19. Pegolo, Grasselli, Baroni. Oxidation states, Thouless' pumps, and nontrivial ionic transport in nonstoichiometric electrolytes. arXiv:2006.16749 [published version UNVERIFIED]
20. Xiong, Zhang, Tu, Hu, Wu. Novel deep eutectic electrolyte induced by Na···N interactions for sodium batteries. Ind. Eng. Chem. Res. 62, 51–61 (2023). doi:10.1021/acs.iecr.2c03313
21. Pei et al. Li–N interaction induced deep eutectic gel polymer electrolyte for high performance lithium-metal batteries. Angew. Chem. Int. Ed. 61 (2022) [DOI UNVERIFIED]
22. Fileti, Dias, Camilo, Abranches, Coutinho. Cation–aromatic nitrogen interaction as a design principle for sodium deep eutectic electrolytes. J. Energy Storage 180, 124255 (2026). doi:10.1016/j.est.2026.124255
23. Wang, Emanuelsson, Karlsson, Jannasch, Strømme, Sjödin. Rocking-chair proton batteries with conducting redox polymer active materials and protic ionic liquid electrolytes. ACS Appl. Mater. Interfaces (2021). doi:10.1021/acsami.1c01353
24. Liao et al. Solvent-free protic liquid enabling batteries operation at an ultra-wide temperature range. Nat. Commun. 13, 6064 (2022). doi:10.1038/s41467-022-33612-2
25. Wu et al. Diffusion-free Grotthuss topochemistry for high-rate and long-life proton batteries. Nat. Energy (2019). doi:10.1038/s41560-018-0309-7
26. Quantitative and mechanistic insights into proton dynamics for fast energy storage. Nat. Mater. (2025). doi:10.1038/s41563-025-02366-9 [authors UNVERIFIED]
27. Ionic liquid-based electrolyte with multiple hydrogen bonding network enabling high-voltage stable proton batteries across wide temperature range. Adv. Sci. (2025). doi:10.1002/advs.202416931 [authors UNVERIFIED]
28. Shayestehpour, Zahn. Efficient MD of deep eutectic solvents with first-principles accuracy using MLIPs. J. Chem. Theory Comput. 19, 8732 (2023). doi:10.1021/acs.jctc.3c00944
29. Prado et al. Breakthrough conductivity enhancement in deep eutectic solvents via Grotthuss-type proton transport. Adv. Mater. Interfaces (2024) [DOI UNVERIFIED]
30. Machine learning-driven neuroevolution potentials for imidazole ionic liquids. Chem. Mater. (2025). doi:10.1021/acs.chemmater.5c02624 [citation UNVERIFIED]
31. Hasani, Amin, Yarger, Davidowski, Angell. Proton transfer and ionicity: an 15N NMR study of pyridine base protonation. J. Phys. Chem. B (2019) [DOI UNVERIFIED]
32. Kaila, Hummer. Proton transfer between imidazolium and imidazole through water chains: DFT functionals vs CCSD references [title and citation UNVERIFIED]
33. Stoimenovski, Izgorodina, MacFarlane. Ionicity and proton transfer in protic ionic liquids. PCCP 2010 [DOI UNVERIFIED]
34. UMA: a family of universal models for atoms. arXiv:2506.23971; and OMol25-trained potential for electrolyte solvation, J. Phys. Chem. Lett. (2026). doi:10.1021/acs.jpclett.6c01037
35. Lenarcik, Ojczenasz. J. Heterocycl. Chem. 39 (2002). doi:10.1002/jhet.5570390206 (as cited in [8] SI; UNVERIFIED)
36. Kostal, Mason, Martinez-Seara, Jungwirth. Common cations are not polarizable: effects of dispersion correction on hydration structures from ab initio molecular dynamics. J. Phys. Chem. Lett. 14, 4403–4408 (2023). doi:10.1021/acs.jpclett.3c00856 (Crossref-checked 2026-12-16)

## Search protocol (40 queries, 2026-12-10)

```
imidazole HTFSI Brønsted acid-base ionic liquid proton conduction excess imidazole Grotthuss Noda Watanabe
Hoarfrost Segalman Reimer proton hopping protic ionic liquid imidazolium TFSI PFG NMR quasi-elastic neutron scattering
Ingenmey Gehrke Kirchner how to harvest Grotthuss diffusion protic ionic liquid electrolyte ab initio molecular dynamics
PNAS 2025 structured electrolytes Grotthuss-type transport proton-coupled electron transfer azole acid machine learning path integral
1,2-dimethylimidazole bis(fluorosulfonyl)imide HFSI protic ionic liquid
machine learning potential protic ionic liquid proton transfer molecular dynamics 2024 2025
"Ab initio molecular dynamics study of proton transport in imidazolium-based ionic liquids with added imidazole" PCCP 2023 authors
"Modelling proton transfer in [HEIM][TFSI]" neural network force field Materials Today Energy 2025 Varela Montes-Campos
Stettner Walter Balducci 1,2-dimethylimidazolium FSI TFSI protic ionic liquids lithium-ion batteries
non-aqueous proton battery protic ionic liquid electrolyte imidazole excess base organic electrode 2024 2025
deep eutectic electrolyte 1,2-dimethylimidazole LiFSI KFSI sodium potassium 2024 2025 Li-N interaction
nuclear quantum effects proton transfer imidazole path integral machine learning potential Grotthuss
Muñoz concentrated hydrogen-bonded electrolytes CoHBE imidazole triflic acid proton conduction NMR ML path integral (extended)
Kirchner ChemSusChem 2018 Grotthuss diffusion protic ionic liquid 1-methylimidazole acetic acid pseudo-protic AIMD
Sjödin rocking-chair proton battery protic ionic liquid excess base imidazole TFSI conducting redox polymer
"From Grotthuss Transfer to Conductivity" machine learning molecular dynamics aqueous KOH
bis(fluorosulfonyl)imide acid HFSI superacid pKa gas phase acidity properties handling hydrolysis
1,2-dimethylimidazole pKa conjugate acid basicity compared 1-methylimidazole imidazole aqueous
Hansen "Nonlinear Quantum Effects Drive Grotthuss Proton Conduction" deep eutectic solvents imidazole levulinic acid
arXiv 2501.04876 modelling complex proton transport fine-tuning foundational machine-learned force fields MACE
Prussian blue analogue proton battery Grotthuss topochemistry non-aqueous protic electrolyte copper hexacyanoferrate
imidazole imidazolium proton transfer barrier DFT functional benchmark CCSD(T) GGA underestimates N-H...N
protic ionic liquid ionicity ΔpKa proton transfer completeness Walden plot Yoshizawa Angell Stoimenovski MacFarlane
long-range electrostatics MLIP ionic liquid conductivity latent Ewald summation MACE-LES 2025 2026
Muñoz 2026 PNAS imidazole levulinic acid acetic acid CoHBE ML potential DeePMD MACE path integral (extended)
imidazole proton conduction AIMD Münch Kreuer structural diffusion chain reorientation MS-EVB Voth
ionic conductivity reactive MD proton transfer charge assignment Einstein-Helfand Born charges Wannier ML
protic ionic liquid imidazolium FSI electrochemical stability window hydrogen evolution excess base
potassium KFSI imidazole deep eutectic electrolyte K-N coordination cation-π 2024 2025
Noda Susan Kudo Mitsushima Hayamizu Watanabe 2003 J Phys Chem B imidazole HTFSI composition
"Machine learning-accelerated path integral molecular dynamics simulations of reactive organic electrolytes"
1-methylimidazole HTFSI excess base proton exchange N-methylimidazolium Grotthuss reorientation
Coutinho Abranches imidazole acid eutectic phase diagram proton transfer ionicity
"Machine Learning-Driven Neuroevolution Potentials for Imidazole Ionic Liquids" Chem Mater 2025
OMol25 UMA MACE-OFF foundation model ionic liquids protic proton transfer benchmark fine-tuning
Long Tuckerman Markland liquid imidazole excess proton AIMD nanosecond
"Solvent-free protic liquid enabling batteries operation at an ultra-wide temperature range"
protic deep eutectic electrolyte proton battery imidazole OR triazole OR azole acid anhydrous 2025 2026 (extended)
neural network potential protic ionic liquid ethylammonium nitrate proton transfer NeuralIL
Grotthuss proton transport analysis excess proton identity tracking center of excess charge
```
Full-text reads attempted and refused (403, bot check or binary PDF without extractor):
refs [6], [7], [8], [9]. Re-read them from the owner's machine before P1 is drafted.
Done 2026-12-10 from the owner's copies (`docs/background/papers.md`).
