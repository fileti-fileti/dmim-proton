---
name: start-session
description: Start a work session - read the status block and newest journal entry, check them against reality (git, Slurm queue, ended jobs, cost, purge, registered results) and give a short recap. Read-only except a fast-forward pull.
disable-model-invocation: true
---

# /start-session

Read-only: do not edit any file. Never invent a hash, job ID or number; write `unknown`.

1. Run `python3 scripts/session_facts.py --fetch` from the repo root. Its output is the
   reality to check against. `--fetch` only updates remote-tracking refs. Then run
   `python3 scripts/idle_nodes.py` (ADR-0018): idle CPUs on n09-n12.
2. Read the `CLAUDE.md` status block, the newest entry of `docs/journal.md`, and every
   doc either of them hands off to (experiment docs, claims they name).
3. Sync (ADR-0012): if the work tree is clean and the clone is only *behind* `origin`,
   run `git pull --ff-only origin main` (explain it in one line) and say what came in
   (`git log --oneline HEAD@{1}..HEAD`). If ahead, diverged or dirty: do not pull; report
   it under Mismatches.
4. Compare: status-block claims vs git/queue/ledger facts; its Now tasks vs git and the
   queue (already done or blocked → Mismatches); "last sync" lines vs `git log`; jobs the journal expected vs the queue and the ended jobs (give their
   error lines or report numbers from their run dirs, if readable); results whose
   checksums fail; purge rule of this machine.
5. Answer in Portuguese, at most ~25 lines, under exactly these headings:
   **Idle nodes** · **Last session** · **Jobs** · **Mismatches** · **Cost** · **Now** ·
   **Later** · **Waiting on owner** · **Ask first**
   - Idle nodes: if any, the first line is the script's alert, verbatim ("Eudão, tem
     máquinas paradas; vamos ocupá-las com algum job?" + nodes), followed by the jobs
     from Now/Later that could fill them (each still needs the owner's ok).
   - Cost: only the ended-jobs line from the facts (since/count/units); `unknown` if
     unavailable.
   - Now / Later / Waiting on owner: the status block's fields (ADR-0011), plus what the
     facts made urgent (ended or failed jobs, failing checksums).
   - Now: tasks tagged for this machine or `[any]` first. If none can be done here, the
     first line is "Nada acionável aqui; próxima tarefa em <machine>: <task>" (for a
     `[laptop]` task, also what this machine must pack first). An untagged Now/Later
     line is a Mismatch.
   - Ask first: jobs or actions that need the owner's ok (any job, per ADR-0005).
6. Propose where to start (normally the first Now task for this machine) and wait for the
   owner's go.
