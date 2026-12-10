# Journal

Append-only. Newest entry first, directly below the marker line.
Title: `## YYYY-MM-DD — <machine> — <short title>`.

```
## YYYY-MM-DD — <machine> — <short title>
- Goal: ...
- Done: ... (each item with its commit hash and job ID)
- Results: the conclusion and the few numbers that carry it, linked to the doc
- Decisions: proposals with the owner's ok; ADRs added or changed (ADR-0017)
- Problems: what failed, with job IDs and error lines (root cause)
- Next: concrete steps
```

<!-- NEW ENTRIES BELOW -->

## 2026-12-10 — neumann — Idle-node alert (ADR-0018)
- Goal: the owner's rule that n09-n12 never sit idle, in every project.
- Done: `scripts/idle_nodes.py` + `tests/test_idle_nodes.py` (first written in dmim-proton
  as its ADR-0101, now superseded by this ADR); `/start-session` and `/end-session` run it;
  CLAUDE.md hard rule; glossary; ADR-0018. Outside this repo, with the owner's ok: hook
  `~/.claude/hooks/idle-nodes.sh` registered as SessionStart in `~/.claude/settings.json`.
- Results: live check at 2026-12-10 ~19:20: n09, n10, n11 idle; n12 336/448 CPUs idle.
- Decisions: ADR-0018 (owner's ok, 2026-12-10, verbatim in the ADR).
- Problems: none.
- Next: each project runs `git pull template main` at its next session (ADR-0002 path).

## 2026-11-18 — neumann — ADR-0017 carried over from hidrotopia-co2
- Goal: drop the teach-back in the template before the aimd-xgnt project starts from it.
- Done: ADR-0017 (lighter decision process) added with the number it has in
  hidrotopia-co2; ADR-0001 accepted; CLAUDE.md hard rules and task loop, experiment
  template, glossary, ADR index and the new-project ADR numbering updated (this commit).
- Results: none.
- Decisions: ADR-0017 (owner's ok, 2026-11-18); project ADRs numbered from 0101 (owner's
  ok, 2026-11-18).
- Problems: none.
- Next: `git pull template main` in aimd-xgnt before its first push.
