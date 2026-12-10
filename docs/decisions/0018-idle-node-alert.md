# 0018. Idle-node alert: n09-n12 should never sit idle
- Status: Accepted. Supersedes dmim-proton ADR-0101 (the same rule, first written there).
- Date: 2026-12-10. Decided by: owner (Eudes Fileti). Process: infrastructure (owner's rule).

## Context
The owner wants the neumann compute nodes kept busy in every project. On 2026-12-10 `sinfo`
showed n09, n10 and n11 fully idle and n12 with 336 of 448 CPUs idle.

## Decision
- User level (every project and session on neumann): `~/.claude/hooks/idle-nodes.sh`,
  registered as a `SessionStart` hook in `~/.claude/settings.json`, puts the alert into the
  session context when n09-n12 have idle CPUs. It is self-contained (works in any
  directory) and silent on other machines, when the nodes are busy or if `sinfo` fails.
- Repo level: `scripts/idle_nodes.py` (stdlib, tested) gives the same report; `/start-session`
  shows it first and `/end-session` ends with it. Repos do not register their own
  SessionStart hook (it would repeat the user-level alert).
- The alert text, said verbatim: "Eudão, tem máquinas paradas; vamos ocupá-las com algum
  job?", followed by the free CPUs and the jobs from Now/Later that could fill them.
  Submitting stays ask-first (ADR-0005).
- Each project keeps jobs that need no new research decision in *Later*, so an idle node
  always has a candidate.

## Owner's approval and agent's check
Owner, 2026-12-10 (verbatim): "Uma meta é nunca ter maquinas ociosas; os nós n09-n12 devem
estar sempre ocupados. Isso vale para todos os projetos, em algum lugar de cada projeto
deveria haver um alerta do tipo: \"Eudao, tem maquinas paradas; vamos ocupa-lar com algum
sob?\"" and, for this scope, "sim, instala o alerta global e leva pro lab-template".
Agent's check: `tests/test_idle_nodes.py` (parse, filter, hook JSON, silent when busy,
other machine); live runs of both the script and the user-level hook reported the idle
nodes above.

## Consequences
- The node list is an owner rule written in the scripts, not in the machine YAML (its schema
  rejects unknown keys). Changing it means editing both scripts.
- Existing projects get the repo part with `git pull template main`; the user-level hook
  already covers them.
- On SDumont the user settings are separate; the hook is not installed there and the script
  does nothing there.
