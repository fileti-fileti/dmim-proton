# 0105. One planned MLMD round (directed cycle) before production
- Status: Accepted. Ensemble, states, length and T criteria of round 1 amended by
  [0111](0111-round-1-nvt-two-volumes.md).
- Date: 2026-12-15. Decided by: owner (Eudes Fileti), on the agent's proposal. Process:
  protocol (ADR-0017). Supersedes the correction bullet of
  [0103](0103-targeted-dataset-no-iterative-al.md) ("labels are added only where a
  validation fails, at most two corrections"); the rest of 0103 stands, including "no
  iterative active learning", and so does [0104](0104-labels-from-single-points.md).

## Context
- ADR-0103 builds the H+ training set in one pass from AIMD (300 K seeds, 400 K runs,
  dimer bias) and adds labels after training only where a validation fails. BRAINSTORM §8
  (owner, 2026-12-14) added an MLMD-frame force test: single points at the label input on
  well-separated frames after ~1 ns of MLMD (DMIm H+ 1:2, 1:4, 1:8 and Na 1:4, 300 K);
  if the error rises, those frames become a correction.
- Owner, 2026-12-15: in pb-mace a *directed cycle* is in use: a preliminary MLMD, from
  which frames that complement the dataset are taken. Proposed here to mitigate the short
  sampling of each AIMD trajectory. (Owner-reported; the pb-mace procedure was not read by
  the agent.)
- Gaps of the one-pass set (agent's analysis, 2026-12-15):
  1. Few, correlated H+ environments: 8 H+ in the 1:4 box (560 atoms; counted on the last
     EQUIL frame of job 4622), 5 ps of PROD per run, while the liquid rearranges on the ns
     scale [Inf]. Every 300 and 400 K run starts from the same geometry, derived from the
     paper-1 Na box (`docs/phase1-dataset.md`, residual risks).
  2. P1 states without AIMD: DMIm H+ 1:2 and 1:4 at 350 K.
  3. One volume per composition: all AIMD is NVT at the paper-1 cell, while the MLMD will
     meet other densities (350/400 K density open; density vs experiment in §8).
  4. The model can invent or block transfers, which is the P1 observable; the frames where
     it does so are the most informative labels.
- What a preliminary MLMD cannot do: unbiased MLMD at 300 K visits the transfer path as
  rarely as AIMD, so the dimer bias (ADR-0103) stays. A poor model can drift into
  unphysical geometries, whose labels are useless or fail to converge.
- Cost argument of ADR-0103 (Davi Fileti's tests, owner-reported: active learning not
  cheaper than brute force, label jobs waiting in the SDumont queue every round): here
  labels run on neumann; the cost of one round is one training, the label jobs and two
  laptop hops (one VPN at a time). That stays acceptable for one or two rounds, not for an
  open loop.

## Decision
- **Model 0** is trained on the Phase 1 set (ADR-0103, unchanged).
- **Round 1 is planned, not conditional.** Model 0 runs MLMD at every P1 MLMD state
  (DMIm H+ 1:1, 1:2, 1:4, 1:8 at 300 K; 1:4 at 350 and 400 K; Na 1:1, 1:4, 1:8 at
  300 K), in boxes of the AIMD size (500–560 atoms), so that every frame can be labelled
  at the label input (ADR-0104). NPT, so that the frames span the volumes the production
  will visit. Length, barostat, the 1:2 box and the equilibration skipped are fixed in the
  MLIP validation doc (~1 ns per state, as §8, is the starting value).
- **Two frame sets per state, chosen from positions only** (no labels, no test data):
  - *U (uniform)*: well-separated frames at a fixed stride. They give the error of model 0
    on MLMD frames (the §8 test), then enter training.
  - *T (targeted)*: frames with H+ events and coverage gaps: short R_NN, small |δ|, an
    H+ on a new acceptor, H+···O(FSI) contacts, the volume extremes of the NPT run.
    Criteria, thresholds and counts per state are fixed in the MLIP validation doc before
    the round-1 MLMD runs.
  - No committee and no uncertainty score (as ADR-0103).
- **Physical filter before labelling:** bonds (S–F, S–N, S–O, ring, C–H) and the minimum
  interatomic distance. Frames after the first failure of a run are dropped; the failure
  is recorded as a validation result of model 0.
- **Model 1** = Phase 1 set + U + T of round 1, trained with the protocol of model 0
  (same architecture and hyperparameters; nothing chosen on test data). Production MLMD
  uses model 1 or later, never model 0.
- **Checks of model 1:** the fixed held-out test (last ps of each 400 K run, run 1-4-T;
  `docs/phase1-dataset.md`), the P1 validations of §8, and fresh U frames from its own
  MLMD (new runs, same states). **Round 2** only if one of these fails, with the same
  rules; no round 3: a failure after round 2 reopens the decision (new ADR).
- **Hygiene:**
  - The error on MLMD frames is reported on U only; T is biased towards hard frames.
  - Test frames never enter training or any choice.
  - The round-1 MLMD is used only to pick frames: no structure or transport result is
    reported from it.
  - The gate experiment doc (BRAINSTORM §7) is written before the first DMIm MLMD, the
    round-1 runs included.

## Owner's approval and agent's check
Owner, 2026-12-15: "ok, vamos seguir com essas propostas. [...] Ciclo dirigido bem
documentado no ADR", answering the agent's recommendation (one planned round merged with
the §8 MLMD-frame test; frames by physical criteria; a second round only after a
failure). Agent's check (2026-12-15): §8 already pays single points on MLMD frames, so
round 1 adds the T labels, one training and one MLMD-frame test. The 8 H+ per 1:4 box
were counted by `src/prep_toy_restraint.py` (molecule formulas on the last frame of
`runs/phase1-400k/hfsi-dmim-1-4/EQUIL-pos-1.xyz`). The box sizes (1:1 500, 1:4 560,
1:8 520 atoms) come from the `RUN_INFO.json` of the 400 K runs.

## Consequences
- The MLIP validation doc (status block, *Later*) gains, before any round-1 MLMD:
  - the states, length, ensemble and box of the round-1 runs;
  - the U stride and the T criteria and counts;
  - the physical filter;
  - the rule for "the error rises" (U frames vs the held-out AIMD test).
- Label budget: the U frames were already in the §8 plan; T and the round-2 contingency
  are new. Numbers wait for the label cost per frame from Phase 0a (i). TODO(owner):
  upper bound on round-1 labels per state.
- One extra training on SDumont and two extra laptop hops per round.
- BRAINSTORM §7 (Phase 2) and §8 point here. `docs/phase1-dataset.md` "Not planned" keeps
  "iterative active learning": one planned round with a capped second round is not an
  open loop.
- Open, not decided here: cell-scaled copies of AIMD frames in the Phase 1 set. They would
  give model 0 some volume coverage before its NPT runs and lower the risk of a failed
  round-1 MLMD.
- Revisit for MIm/Im: if round 1 changes little for DMIm (U error close to the AIMD test
  error, T sets with few events), the round can become conditional again there.
