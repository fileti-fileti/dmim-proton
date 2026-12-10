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

## 2026-12-10 — neumann — GitHub origin and first push
- Goal: close the project start: GitHub origin, first push, end of session.
- Done: owner created the private repo `fileti-fileti/dmim-proton`, the deploy key
  `~/.ssh/github_dmim-proton` (SHA256:P06Oc9deXLYeHRoFzqMASsM0qKqksTiPqBp42GXGLKY) and the
  ssh alias `github-dmim-proton`; `ssh -T` greets the repo; first push `git push -u origin
  main` of `b24a199` and `5ba9967`. Cost ledger: 0 project jobs since 2026-12-10 (11 ended
  jobs of other projects skipped). Commit: this end-of-session log.
- Results: none.
- Decisions: none new (D1-D7 still open, BRAINSTORM §11).
- Problems: first `ssh -T` refused (`Permission denied (publickey)`): the deploy key was
  not yet on GitHub; fixed by the owner.
- Next: owner answers D1-D3; then Phase 0a inputs (cluster scans) and Phase 0b seeds
  (Na -> H swap), and the first jobs on idle n09-n12 after the owner's ok.

## 2026-12-10 — neumann — Template merge: idle-node alert at user level
- Goal: carry the idle-node alert to every project (owner's ok, 2026-12-10).
- Done: `git pull template main` (lab-template `2c99a11`, ADR-0018); conflicts resolved in
  favour of the template's script and skills; project SessionStart hook removed from
  `.claude/settings.json` (the user-level hook `~/.claude/hooks/idle-nodes.sh` covers it);
  ADR-0101 marked superseded by ADR-0018. Commit: this merge.
- Results: none.
- Decisions: ADR-0018 (template), owner's ok verbatim there.
- Problems: none.
- Next: as in the project-start entry.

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

## 2026-12-10 — neumann — Project start
- Goal: start the H+ arm of FAPESP Objective 2 as its own repo; literature sweep and a
  system-specific brainstorm before the dataset and MLMD plan.
- Interview summary (from the owner's request of 2026-12-10; **pending the owner's
  approval**):
  - Research question: proton transfer and Grotthuss vs vehicular conduction in protic
    N-heterocycle electrolytes, HFSI with DMIm (scout candidate E); dataset generation and
    MLFF training for MLMD.
  - Data: legacy AIMD and CMD in `~/aveiro/DMim` (paper 1), read-only, used as reference
    and templates.
  - Compute: neumann for CP2K (labels, AIMD); SDumont for training and MLMD. Ask before any
    job. Owner's rule: n09-n12 should never sit idle (ADR-0101).
  - Confidential: unpublished work; the FAPESP PDF holds the process number (kept in
    `data/`, outside git). Language: ADR-0006 defaults.
- Done: repo cloned from lab-template `24e4016`; `template` and `origin` remotes; hook path;
  store `~/dmim-proton-store/{data,runs,logs}` and symlinks; background PDFs (scout, paper 1,
  FAPESP) to `data/background/` with `MANIFEST.sha256`; 946 small legacy inputs (39 MB) to
  `data/legacy-inputs/aveiro-DMim/` with `MANIFEST-aveiro-DMim.sha256`;
  `docs/BRAINSTORM.md` (40 web queries), `docs/legacy-data.md`,
  `docs/background/fapesp-objective2.md`; `scripts/idle_nodes.py` + tests + SessionStart
  hook + session-skill lines (ADR-0101); glossary terms; CLAUDE.md project section and
  status. Commit: this entry's commit.
- Results: none (no runs). Literature reading in `docs/BRAINSTORM.md` §1 and §4: the
  closest prior work is the NNFF study of [HEIM][TFSI] with excess base (Mater. Today
  Energy 2025), so the novelty rests on the DMIm-specific constraints, the base series,
  FSI, the H+ vs alkali comparison and experiment.
- Decisions: ADR-0101 (owner's rule, verbatim in the ADR). Project name `dmim-proton`
  chosen by the agent; rename before the GitHub repo exists if the owner prefers another.
- Problems: full texts of refs 6-9 not readable (403, bot checks; no PDF text extractor on
  neumann); method details of those papers are from abstracts. The legacy REFTRAJ labels
  use PBE with GTH-BLYP pseudopotentials (`docs/legacy-data.md`).
- Next: owner creates the GitHub repo and deploy key, pushes; answers D1-D7; then Phase 0a
  inputs and Phase 0b seeds, and the first jobs on the idle nodes after the owner's ok.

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
