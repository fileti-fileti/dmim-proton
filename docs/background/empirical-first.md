# Empirical first: sources

Copied on SDumont, 2026-12-31 (owner's request). Reference texts, not rules of this repo; an
ADR here has to adopt them.

- pb-mace ADR-0027: `pb-mace-0027-empirical-first.md`, byte-identical copy of
  `docs/decisions/0027-empirical-first.md` at pb-mace commit `2724f63` (sha256
  `3d0da3a4951ef6a03fed8a3a56ac24327f74528bb7f8a6ff94eac666d8c4c99f`). Its links and its
  ADR and claim numbers (other than 0005) refer to pb-mace.
- Section of the owner's user-scope `~/.claude/CLAUDE.md` on SDumont, verbatim:

> ## Research protocol: empirical first (owner, 2026-12-18; all projects, above all ML/MLMD)
> - A model or simulation is judged a posteriori against reference data (experiment, AIMD
>   RDFs, DFT on MD frames), not by a-priori gates.
> - Before a training or production run, only checks that save the allocation: inputs
>   parse, the model loads, a few steps run. No validation cascades, extra dev jobs, export
>   identity or precision checks, unless a failure points there.
> - Fixed before reading, in 1–3 lines: what is compared, against which reference, what
>   counts as agreement. Tests, health checks and tuning need no experiment doc or claim.
> - Catch failures while running (monitor, stop on a breakup), not by gating before.
> - Extra checks only when a result is surprising or disagrees with the reference; then the
>   smallest one that decides. Propose the shortest path to the run; name a skipped check
>   in one line instead of running it.
> - If a project's CLAUDE.md or ADRs ask for more, propose at /start-session an ADR that
>   aligns them with this section.
> - Unchanged: ask-first for jobs, no fabricated numbers, checksums on transfers, commit
>   recorded per run, test data never drive a choice.
