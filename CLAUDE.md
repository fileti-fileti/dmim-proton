# CLAUDE.md — dmim-proton

Instructions for the agent working in this repo. Personal preferences (tone, name, execution
habits) live in `~/.claude/CLAUDE.md` on each machine, not here. This file holds project
rules and conventions only. Keep it under ~160 lines; history goes to `docs/journal.md`.

## Project
- **dmim-proton** (owner, 2026-12-10; GitHub `fileti-fileti/dmim-proton`, private, to be
  created): the H+ arm of FAPESP Objective 2 (DMIm-FSI series with H+, Li+, Na+, K+).
  Question: in HFSI:base protic electrolytes with excess base (DMIm; controls MIm and Im),
  how often does a proton move between bases, and what share of the conductivity is
  structural (relay/Grotthuss) rather than vehicular? How does H+ compare with Na+ (paper
  1) in the same DMIm/FSI matrix? Answer: transfer statistics, free energy along the
  transfer, conductivity split from ns reactive MLMD (CP2K labels -> MACE(-LES) ->
  LAMMPS), checked against DFT above the label level and against experiment (Aveiro).
- Plan, literature (40 queries, 2026-12-10) and open decisions D1-D7: `docs/BRAINSTORM.md`.
  D1-D3 decided 2026-12-10 (journal; lean P1 plan); D4-D7 open. Phase 0 (one label-level
  scan and AIMD seeds) comes first.
- Legacy, read-only (ADR-0008): neumann `~/aveiro/DMim` (paper-1 AIMD of NaFSI with DMIm,
  Im, MPy; PBE-D3 REFTRAJ labels; GROMACS OPLS-AA runs). Inventory, levels of theory and
  measured label cost: `docs/legacy-data.md`; small inputs copied to
  `data/legacy-inputs/aveiro-DMim/` (sha256 manifest beside it).
- Background: `docs/background/fapesp-objective2.md`; the PDFs (scout, paper 1, FAPESP
  proposal) sit in `data/background/`, outside git (the proposal holds the process number).
- Machines: CP2K labels and AIMD on neumann; training and MLMD on SDumont (not cloned yet).
- People: Coutinho (experiments, Aveiro). TODO(owner): roles of Davi Fileti and Ponce de
  Leon (MLFF, per the proposal) in this repo.
- Unpublished work: private repo; data and results stay on the owner's machines.
- Started from lab-template `24e4016` (2026-12-10, `docs/new-project.md`); remote
  `template` = `~/git/lab-template.git` on neumann.

## Hard rules
- **Never fabricate** numbers, paths, versions, hyperparameters, job IDs, hashes or
  references. Unknown → `TODO(owner): <question>`, and list it in the report.
- **Fix the reading rule first** (ADR-0017). Before the output of any run that will support
  a claim or a comparison is analysed, the experiment doc fixes the method (quantity,
  analysis parameters, how the error is computed) and, for a comparison, when a difference
  counts (yes / no / inconclusive); `docs/claims.md` gets a *pending* claim with that rule.
  The rule is never changed after the results are seen; a changed rule makes a new claim.
  Benchmarks, dataset generation/labelling, tests and toy jobs are exempt (still ask-first).
- **Decisions** (ADR-0017): no teach-back. The agent proposes in 2–3 lines (what and why),
  the owner answers "ok"/"approved"; the record keeps the answer and the justification.
  ADR only for general choices on physics, protocol, analysis method or infrastructure;
  experiment-specific choices go in the experiment doc, small ones in the journal.
- **Ask first before:** submitting or cancelling **any** job (until per-machine limits are
  set, ADR-0005); deleting or overwriting files the agent did not create; force-push;
  `sudo` or any system-wide change; anything outside the repo. Existing work directories
  (Prussian blue, ZnCl2, AlCl3, ...) are **read-only**.
- **Secrets:** never ask for or write passwords, passphrases, tokens, VPN credentials or keys.
  Give the owner the command; the owner types it.
- **Explain commands:** git, SSH, VS Code and Claude Code commands get one line (what and
  why). Shell and Slurm: no explanation unless unusual.
- **Fair comparisons:** MD/AIMD: same force field or level of theory, protocol and length for
  every system compared, same analysis parameters fixed before the results are seen. MLFF:
  same model and same compute per run; validation data drawn from the training side only;
  test data never influence a choice.
- **Style:** simplest design, surgical changes, a check for every step (then run it). Show
  the diff before editing an existing file.
- **Objectivity** (owner, 2026-12-10): do only what changes a decision on the path to the
  current paper (now P1); anything else goes to *Later* or is dropped. Start from the
  established choice (group standard, paper-1 protocol); test only where a plausible error
  would change the conclusion, with at most 2-3 options and the stop rule written first.
  Once the evidence is enough, decide, note the residual risk in one line and move on. This
  limits scope, not rigor: the rules above still hold.
- **Idle nodes** (ADR-0018): n09-n12 should never sit idle. The owner's user-level
  SessionStart hook (`~/.claude/hooks/idle-nodes.sh`), `/start-session` and `/end-session`
  (`scripts/idle_nodes.py`) check them; when CPUs are idle, say the alert verbatim ("Eudão,
  tem máquinas paradas; vamos ocupá-las com algum job?") and propose jobs from Now/Later.
  Submitting stays ask-first.

## Workflow
**Session loop** (one machine per session): `/start-session` (read-only recap,
fast-forward pull) → work the *Now* tasks → `/end-session` (journal, status, ledger,
results, commit, push). Skills in `.claude/skills/`; their facts come from
`python3 scripts/session_facts.py`.

**Tasks** live only in the status block (ADR-0011): *Now* (this session), *Later*
(backlog), *Waiting on owner* (blocked on the owner's decision or a fact). One line each.
A finished task leaves the block and goes to the journal entry (Done or Problems).

**Task loop** — every step has a check; run it and report its output:
1. Decision involved? Propose it in 2–3 lines; owner's "ok" before it is applied; ADR,
   experiment doc or journal as ADR-0017 says.
2. Run that will support a claim or comparison? Copy `docs/experiment-template.md`, fix
   the reading rule and add the *pending* claim before its output is analysed.
3. Job? Ask first; submit from a dir under `runs/`, clean tree, commit recorded.
4. Ended? At `/end-session`: register results, apply the fixed rule to the claim, cost
   from the ledger.

## Two machines
- `origin` is a private GitHub repo (ADR-0012): pull at `/start-session`, push at
  `/end-session`; one deploy key per (repo, machine) behind an ssh alias `github-<repo>`.
  Repos created before ADR-0012 keep their bare `origin` (`~/git/<repo>.git`) until migrated.
- Scripts detect the machine from `hostname` and read `configs/machines/<machine>.yaml`
  (strict YAML subset, unknown keys rejected; `scripts/machine_config.py detect|show|validate`).
  Paths, partitions, modules, envs and cost unit live there, never hard-coded; `unknown`
  marks an unverified fact and is never replaced by a guess.
- Scripts in `scripts/` use the Python standard library only, run on Python >= 3.6
  (neumann `/usr/bin/python3` is 3.6.8) and must not rely on the active conda env
  (neumann auto-activates `deepmd_intel` in interactive shells only).
  Job scripts activate their env explicitly, from the machine YAML.
- neumann: `/home` is NFS-exported to the nodes; `/scratch` exists on the headnode only.
- SDumont: the login node limits CPU time per process (`ulimit -t 1800`); heavy interactive
  work goes to `salloc`/`srun` on a `*_dev` partition. TODO(owner): confirm usage policy.
- CP2K: never guess MPI×threads; copy the layout of the owner's benchmarked SLURM scripts.

## Conventions
- **Journal** (`docs/journal.md`): append-only, newest first, below the marker line.
  Title: `## YYYY-MM-DD — <machine> — <short title>`; fields Goal / Done (commit hashes, job
  IDs) / Results / Decisions / Problems / Next.
- **ADRs** (`docs/decisions/NNNN-title.md`): Context → Decision (who, date) → owner's
  explanation or approval + agent's check → Consequences. Never edit an accepted ADR;
  supersede it (linked both ways). Index and template: `docs/decisions/README.md`.
- **Claims** (`docs/claims.md`): status final / provisional / pending (+ "negative").
  A number not in a claim is not stated.
- **Results** (`results/<name>/`): verbatim copies + `PROVENANCE.json`, via
  `scripts/register_result.py`; never hand-edited. Legacy results enter as `legacy-*`
  (ADR-0008).
- **Cost**: one ledger per machine, `results/cost_ledger_<machine>.csv`, appended by
  `scripts/cost_ledger.py` from scheduler accounting; failed and cancelled jobs count.
  Only jobs submitted under `runs/` (or given with `--jobs`) are charged to the project
  (ADR-0005, ADR-0009, ADR-0010).
- **Runs** record the exact commit (`git rev-parse HEAD`) and refuse a dirty tree.
- **Never in git**: `data/`, `runs/`, `logs/` (gitignored; symlinks to large storage),
  extensions in `scripts/blocked_extensions.txt` (checkpoints, arrays, archives,
  datasets, trajectories), files > 1 MiB. Enforced by `.githooks/pre-commit` →
  `scripts/check_staged_files.sh`.
- Docs in English; chat with the owner in Portuguese (ADR-0006).
- Commit messages: `<type>: <summary>` (feat, fix, docs, chore, test).

## Where things live
| Question | Place |
|---|---|
| What is true now? | status block below |
| What is the plan? Which decisions are open? | `docs/BRAINSTORM.md` |
| What do we do next? | status block: Now / Later / Waiting on owner |
| Are n09-n12 busy? | `python3 scripts/idle_nodes.py` |
| What happened? | `docs/journal.md` |
| Why is it built this way? | `docs/decisions/` |
| What can we state? | `docs/claims.md` |
| What is it based on? | `results/<name>/` |
| What did it cost? | `results/cost_ledger_<machine>.csv` |
| What does this word mean? | `docs/glossary.md` |
| Who said so? | `docs/references.bib` (entry only after a Crossref/arXiv check) |
| Machine facts | `configs/machines/<machine>.yaml` |
| Python envs (record only) | `envs/<machine>.environment.yml` |
| Agent permissions | `.claude/settings.json` (ask: jobs, push; deny: force-push, `rm -rf`, edits in `results/`) |

## New clone checklist
1. `git config core.hooksPath .githooks` (turns on the pre-commit hook; per clone).
2. Create the `data`, `runs`, `logs` symlinks to the machine's storage (project repos only).
3. Run the tests: `python3 -I -m unittest discover -s tests` (stdlib only).
4. `scripts/machine_config.py detect` prints this machine's name (else add/fix its YAML).

## Status
<!-- BEGIN STATUS -->
- Updated: 2026-12-10 — neumann
- State: D1-D3 decided and lean P1 plan approved (journal 2026-12-10); objectivity rule in
  Hard rules. Phase 0b seed run dirs ready, not submitted (`runs/phase0b-seeds/`, commit
  `900eb6e`, `docs/phase0b-seeds.md`). No project jobs. Key-paper PDFs in
  `data/background/papers/` (outside git, manifest OK): [7], [8], [9], [12], [13] complete;
  [6] truncated. Notes in `docs/background/papers.md` ([6] partial, [7], [13]).
- Now:
  - Finish [6] once re-copied (checksum, `SOURCE.txt`, notes).
  - Phase 0a after the owner's ok on its stop rule: doc + inputs of the δ scan
    [DMIm-H-DMIm]+, R_NN 2.6/2.8/3.0 A, BLYP-D3 / PBE-D3 / PBE0-D3 (ADMM); dimer
    H-bond energy per functional if approved.
  - Submit the seeds after the owner's ok (1:1 n10, 1:4 n09, 1:8 n11; `sbatch job.sh`).
- Later:
  - Phase 1 labels: decorrelated PROD frames of the seeds + ~1,000 legacy Na frames.
  - MACE(-LES) + AL on SDumont; MLMD: DMIm H+ 1:1/1:2/1:4/1:8 at 300 K, 1:4 at 350/400 K;
    Na 1:1/1:4/1:8 at 300 K.
  - Gate for the second base (MIm or Im) after the first DMIm MLMD; criterion fixed first.
  - Extend the 1:4 seed to the paper-1 length only if P1 needs AIMD H+ vs Na+.
  - Read [12], [8], [9] (+ SIs); BRAINSTORM tags [Lit] -> [Full] where checked (diff first).
  - Risk from [7] for the MLMD plan: few or no transfers at 300 K on ns; weigh 350/400 K.
  - `docs/references.bib` after a Crossref check (journal versions of [12], [13] included).
  - SDumont clone and setup (ADR-0012).
- Waiting on owner:
  - Re-copy `moses2023-pccp.pdf` ([6]; the copy on neumann is truncated).
  - Seeds: ok to submit, and their priority against the zn-proton label chains on n09-n11;
    resubmit on n09 if it kills the job?
  - Phase 0a stop rule (1 kcal/mol, R_NN 2.6/2.8/3.0 A, BLYP-D3 on a tie) and the added
    dimer H-bond energy per functional (proposed after [7]).
  - D4-D7 (BRAINSTORM §11); approval of the interview summary (journal, project start).
  - Paper-1 equilibration: 2.5 ps (legacy step counters) or 5 ps (BRAINSTORM)?
  - Does n09 still kill CP2K after ~11-13 h? (job 2919 ran 22 days there.)
  - n12 layout: 224 MPI x 2 ran in jobs 2829 and 2978 (CP2K headers); the benchmarked one?
  - Aveiro: can HFSI be handled there; is [DMImH][FSI] available?
- Last sync — neumann: 2026-12-10, end-of-session commit on top of `2f3c121`
- Last sync — sdumont: never (not cloned)
<!-- END STATUS -->
