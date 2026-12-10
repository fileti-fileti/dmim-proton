# 0101. Idle-node alert: n09-n12 should never sit idle
- Status: Superseded by lab-template [0018](0018-idle-node-alert.md) (2026-12-10): the alert moved to a user-level SessionStart hook; this repo keeps the script and the skill steps, not its own hook.
- Date: 2026-12-10. Decided by: owner (Eudes Fileti). Process: infrastructure (owner's rule).

## Context
The owner wants the neumann compute nodes kept busy in every project. On 2026-12-10, while
this project was being set up, `sinfo` showed n09, n10 and n11 fully idle and n12 with
336 of 448 CPUs idle.

## Decision
- `scripts/idle_nodes.py` (stdlib) reads `sinfo` for n09, n10, n11, n12 and reports idle
  CPUs; it does nothing on other machines and never submits.
- It runs (a) as a Claude Code `SessionStart` hook (`.claude/settings.json`), which puts
  the alert into the session's context; (b) in `/start-session` (first heading) and at the
  end of `/end-session`.
- When nodes are idle the agent says, verbatim: "Eudão, tem máquinas paradas; vamos
  ocupá-las com algum job?", lists the free CPUs, and proposes jobs from the status block.
  Submitting stays ask-first (ADR-0005).
- The status block keeps a *Later* list of jobs that can start without a new research
  decision, so an idle node always has a candidate.

## Owner's approval and agent's check
Owner, 2026-12-10 (verbatim): "Uma meta é nunca ter maquinas ociosas; os nós n09-n12 devem
estar sempre ocupados. Isso vale para todos os projetos, em algum lugar de cada projeto
deveria haver um alerta do tipo: \"Eudao, tem maquinas paradas; vamos ocupa-lar com algum
sob?\""
Agent's check: `python3 -I -m unittest tests/test_idle_nodes.py` (parse, filter, hook JSON,
silence when busy, other machine) and a live run that reported the idle nodes above.

## Consequences
- "Every project": this repo has it now. Other repos get it when the script, the hook and
  the skill lines are carried into lab-template and merged from its `template` remote, or
  when the hook is installed in the owner's user settings (`~/.claude/settings.json`).
  Both are changes outside this repo: owner's ok first.
- The node list is an owner rule, written in the script (`WATCH`), not in the machine YAML
  (its schema rejects unknown keys).
