# 0110. Empirical first: a-posteriori comparison over a-priori gates
- Status: Accepted. Supersedes, in this repo, research rule 1 as split in item 3 of
  [0017](0017-lighter-decision-process.md) (full reading rule in an experiment doc before
  every run that supports a claim). The rest of 0017 stands.
- Date: 2026-12-31. Decided by: owner (Eudes Fileti), proposed by the agent. Process:
  research protocol.

## Context
- The owner's rule for all projects (2026-12-18), adopted in pb-mace as its ADR-0027. Both
  texts: `docs/background/empirical-first.md`, `docs/background/pb-mace-0027-empirical-first.md`.
- Specific to this project: every AIMD here was sampled at S0, whose forces differ from the
  label level R by 79–150 meV/Å (`docs/mlip-validation.md`, M6). An RDF difference between
  MLMD and AIMD mixes model error with S0 − R.

## Decision
1. Models and simulations are judged a posteriori against reference data: DFT single points
   at R on MLMD frames, experiment (density, conductivity, diffusion where measured), and
   AIMD RDFs with the S0 caveat above.
2. Before a training or production run, only checks that save the allocation: inputs parse,
   the model loads, a few steps run. Anything more only if a failure points there.
3. A claim's rule is 1–3 lines in `docs/claims.md`, fixed before its output is read: what is
   compared, against which reference, what counts as agreement (yes, no, inconclusive). It
   never changes after the results are seen; a changed rule makes a new claim. An experiment
   doc is optional, for a design that does not fit there.
4. Tests, health checks, tuning, benchmarks and dataset generation: no claim, one journal
   line.
5. Failures are caught while the run goes (monitor, physical filter, stop on a breakup).
6. Extra checks only when a result is surprising or disagrees with the reference; then the
   smallest one that decides.
7. Unchanged: decision process and rules 2–3 of ADR-0017; ask-first for jobs (ADR-0005);
   checksums on transfers; the commit recorded per run; test data never drive a choice.

## Owner's approval and agent's check
- Owner, 2026-12-31, after the diff: "sim, aplica o ADR-0110, commita e dá push".
- Agent's check: ID-1 and ID-2 keep their rules. Their DFT is paid (test labels, G3), G2 is
  already item 1, and nothing was read yet. The open round-1 rules and the gate doc
  (Im vs MIm) are written in the short form.

## Consequences
- `CLAUDE.md` (hard rule, task loop), `docs/experiment-template.md` (header) and the ADR
  index follow this ADR. ADR-0017's status line links here.
