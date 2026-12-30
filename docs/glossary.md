# Glossary

One line per term.

- **ADR**: Architecture Decision Record, `docs/decisions/NNNN-*.md`; never edited once accepted, only superseded.
- **Bare repo**: a git repo with no working tree; `origin` of the neumann repos created before ADR-0012.
- **Claim**: a statement in `docs/claims.md` with a reading rule fixed before the result.
- **Deploy key**: an ssh key with access to one GitHub repo only; one per (repo, machine) (ADR-0012).
- **Ledger**: `results/cost_ledger_<machine>.csv`, one row per ended job.
- **Machine tag**: `[neumann]`, `[sdumont]`, `[laptop]` or `[any]` at the start of a Now/Later
  task: where it runs; `[laptop]` = data the owner moves between the servers.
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
- **N3**: the ring N of the neutral base with neither substituent nor H (DMIm, MIm, Im), the proton acceptor (N1 carries the methyl, or in Im the H).
- **Seed (Phase 0b)**: an HFSI:DMIm or HFSI:Im box made by the Na → H swap of a paper-1 frame, relaxed and run briefly with the paper-1 AIMD protocol (`docs/phase0b-seeds.md`).
- **Generation 0**: the first training frames, taken before any MLIP exists (from the seeds); later frames come from the targeted dataset and validation-driven corrections (ADR-0103).
- **Gate (second base)**: the point after the first DMIm MLMD where MIm or Im is chosen by a criterion fixed beforehand (BRAINSTORM §7).
- **Idle-node alert**: message from `scripts/idle_nodes.py` or the user-level SessionStart hook when n09-n12 have idle CPUs (ADR-0018).
- **Protonation population function C(t)**: probability that a molecule protonated at t = 0 is protonated at t (intermittent); fitted with three exponentials: τ1 rattling, τ2 local exchange, τ3 long-time rearrangement (refs [6], [12], [13]).
- **NQE, PIMD, RPMD, TRPMD**: nuclear quantum effects; path-integral MD (statics); ring-polymer MD and its thermostatted variant (approximate quantum dynamics).
- **Yeh–Hummer correction**: finite-size correction of a diffusion coefficient from the box length and the viscosity.
- **Label settings**: basis set, cutoff and SCF settings of the CP2K label input at the fixed label level (ADR-0102; Phase 0a).
- **Metathesis route**: [DMImH]Cl + LiFSI in water → [DMImH][FSI] + LiCl; makes the PIL without free HFSI (ref [4]).
- **R_NN**: distance between the donor N3 (of a DMImH+) and the acceptor N3 (of a neutral DMIm); the dimer-formation coordinate biased in Phase 1, symmetric in donor and acceptor, so the proton stays free (`docs/phase1-dataset.md`).
- **Targeted dataset**: the H+ training set built in one pass from 300 K, 400 K and R_NN-biased AIMD, with labels added only where a validation fails (ADR-0103); replaces iterative active learning. Amended by ADR-0105 (one planned MLMD round).
- **Label (single point)**: a CP2K single point at the label input, printing energy, forces, stress, dipole and charges; AIMD supplies only the geometry (ADR-0104).
- **MLMD-frame force test**: single points on frames from the ns MLMD of the model under test, error compared with the held-out AIMD test; checks that the training set covers what the MLMD visits (BRAINSTORM §8).
- **Directed cycle (planned MLMD round)**: model 0 runs MLMD at every P1 state; frames picked from positions (U, T) are labelled and train model 1; a second round only after a failed validation (ADR-0105).
- **U / T frames**: uniform frames at a fixed stride (error estimate, then training) and targeted frames with H+ events or volume extremes (training only) of a planned MLMD round (ADR-0105).
- **Training pool (400 K)**: PROD steps 1–7,000 of each 400 K run, the only part used for training or any choice; 7,001–8,000 unused, 8,001–10,000 test (`docs/phase1-dataset.md`).
- **Dimer census**: per H+ and frame of a 400 K training pool, R_NN to the nearest free N3 and |δ|; decides which R_NN windows the unbiased AIMD already covers (`src/dimer_census.py`).
- **Window, pull, hold**: an R_NN target of a biased run; the 1,000 steps in which the restraint target moves from the start R_NN to the window, then the 4,000 steps held there (`docs/phase1-dataset.md`).
- **Label-settings test (S0–S4, R; F1–F8)**: Phase 0a (i): five basis/cutoff settings against the reference R (TZV2P 600/60 Ry) on eight frames, rule fixed before the runs (`docs/phase0a-label-settings.md`).
- **Reference check (R′)**: Phase 0a: the rule applied to S3 vs S4 (TZVP, 450 → 600 Ry); a fail means 600 Ry is not converged and R′ = TZV2P 800/60 Ry becomes the reference, R a candidate (`docs/phase0a-label-settings.md`).
- **Stress check**: Phase 0a: F3 at S0, diagonal numerical vs analytical stress (pass ≤ 0.01 GPa); tests the analytical stress with the NN10-smoothed XC grid.
- **Continuation cap (MAX_STEPS)**: MAX_STEPS = stage total + 1 in every MD input that restarts its counters; in CP2K 2024.1 STEPS counts from the restarted step and MAX_STEPS N stops at step N − 1 (`tests/test_md_continuation.py`).
- **Production density**: production MLMD runs NVT at the experimental density of each state point; NPT only after a stress check (ADR-0107).
- **Shared-proton frame (F7)**: the 400 K 1:4 training-pool frame with the smallest |δ| among the H+ with R_NN ≤ 2.8 Å (`src/prep_label_test.py`).
- **Pulay stress**: spurious stress from an incomplete basis set or grid; the suspected cause [Inf] of the large negative pressures at the AIMD settings (`docs/phase0a-label-settings.md`).
- **Cationic D3 exclusion**: D3 switched off for every pair with a metal cation (`D3_EXCLUDE_KIND`), since D3 gives the cation the C6 of its neutral atom (ref [36]; ADR-0106).
- **Label input (R)**: `inputs/labels/label_hplus.inp` and `label_na.inp`, the Phase 0a setting R (TZV2P-MOLOPT-GTH 600/60 Ry) written by `src/write_label_input.py`; FORCE_EVAL identical to the Phase 0a `R.inp`.
- **Uniform label grid**: the Phase 1 frames taken every 50 fs (100 steps) from each pool and test block (`docs/phase1-dataset.md`, Frame selection).
- **Transfer subset**: Phase 1 pool frames on a 10 fs grid with an H+ at R_NN ≤ 2.8 Å and |δ| < 0.2 Å, at most 50 per run, training side only; fills the transfer region the uniform grid thins out.
- **Learning curve**: the same training protocol on 25, 50 and 100 % of the Phase 1 pool, read on test errors and observables; its rule is fixed in the MLIP validation doc before model 0.
- **Physical filter**: the check every selected label frame passes before labelling (topology bond lengths, every H within 1.6 Å of a heavy atom, no two atoms closer than 0.8 Å; `docs/phase1-dataset.md`, ADR-0105); a failing frame is dropped and counted, not replaced.
- **Label chunk**: a list of Phase 1 frame directories (`runs/phase1-labels/chunks/*.txt`) one job runs in sequence, one single point per frame; a resubmitted chunk skips the frames whose `label.out` has ended.
- **Stalled frame**: a label frame whose outer SCF loop reaches OUTER_SCF MAX_SCF (200) without reaching EPS_SCF; CP2K 2024.1 then aborts (IGNORE_CONVERGENCE_FAILURE not set), so the frame has no label and no `PROGRAM ENDED AT` line, and a resubmitted chunk reruns it.
- **Energy screen**: per label source, the frames whose energy lies more than 4 robust MAD (1.4826 × median absolute deviation) from the source median; flags labels on a wrong SCF state (`src/prep_label_cg.py`, `docs/phase1-dataset.md`).
- **Method check**: a rerun of normal frames with a changed SCF method that must reproduce their labels (force RMSE ≤ 1 meV/Å, |ΔE| ≤ 0.01 meV/atom) before the method relabels other frames.
- **Wrong SCF state**: a label that met EPS_SCF in a higher-energy SCF solution than another minimizer finds for the same input and geometry (slow OT DIIS NaFSI frames, 2026-12-24); its forces differ from the lower state's.
- **Labels v2**: `data/phase1-labels-v2/`, the Phase 1 labels with the accepted CG labels in place (`src/extract_labels.py --relabel`); training and tests read it, not `data/phase1-labels/`.
- **Valid block**: the validation frames of one label source: the last 10 % of its pool by step plus the transfer frames in that step range (M3, `src/prep_train_data.py`).
