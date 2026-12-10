# Funding proposal (FAPESP Regular, revised, October 2026): what this project takes from it

Source: `projeto-FAPESP-2026-revisado.pdf` (24 pages), supplied by the owner on
2026-12-10; copy in `data/background/` (not in git: it carries the process number, which
is not written here). TODO(owner): grant status and start date.

## Objective 2 as written (pages 8–10)
- Title: "Mechanisms of eutectic formation in DMIm-FSI systems: effect of cation identity".
- Systems: DMIm-FSI with H+, Li+, Na+ and K+.
- Central hypothesis: the progression H+ > Li+ > Na+ > K+ is a systematic decrease of
  cation–N and cation–π interaction strength, with direct consequences for eutectic depth,
  first-shell organisation and diffusion. Expected: H+ the "protonic limit"; Li+ strongest
  and most structured coordination; Na+ intermediate, competing between DMIm N and FSI O;
  K+ weakest, possibly not enough for a robust DEE.
- Method: AIMD as quantum reference; MLIPs trained on AIMD data to extend time and length
  and to explore composition and temperature.
- Properties named: RDFs and SDFs, coordination numbers, density maps around the ring;
  free-energy profiles and first-shell residence times for cation–N and cation–π;
  diffusion, viscosity, ionic conductivity; simulated vibrational spectra; charge
  distribution and electron-density changes.
- Expected result: which systems are true eutectics, and criteria separating hydrogen-bond,
  cation–ligand and cation–π regimes.
- Schedule (Table 1): CMD & AIMD of NaFSI/DMIm in S2–S3; MLFF training and validation
  S2–S4; Raman & SAXS (NaFSI/DMIm) S4–S5; integrated analysis S3–S5. Postdoc (BCO, 12
  months, from year 2) for production MLMD.
- People named for this axis: Coutinho (experiments, Aveiro); Ponce de Leon and Davi
  Fileti (MLFF development).

## How this project reads it
- This repo takes the H+ arm (scout candidate E). The BRAINSTORM (§1, item 1) explains why
  H+ is the protonation limit rather than one more point on a cation–N strength scale, and
  why the H+ question needs excess base.
- Paper 1 (J. Energy Storage 2026) already covers the Na+ arm at the AIMD level; its boxes,
  inputs and the PBE-D3 relabel are the legacy data here (`docs/legacy-data.md`).
- The proposal's methodology names GGA-PBE for AIMD; paper 1 used BLYP-D3. The label level
  is open (BRAINSTORM D4).
