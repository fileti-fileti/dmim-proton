# <experiment name>

Optional (ADR-0110): copy to `docs/<experiment>.md` only when the design does not fit in the
claim. The rule itself is 1–3 lines in `docs/claims.md` (*pending*), before the output is read.

## Question
## Design
- Data (paths via `data/`), model, hyperparameters (from configs, never from memory)
- Fair comparison: same model and same compute per run; validation from the training
  side only; test data never influence a choice
## Reading rule (fixed before the result; date)
- Method: quantity, analysis parameters, how the error is computed
- Comparison only: when a difference counts (yes / no / inconclusive)
- Claim: `docs/claims.md` ID-n (pending)
## How to run
- Commit (`git rev-parse HEAD`, clean tree), machine, partition, job script, run dir
  under `runs/`
## Results
- Registered in `results/<name>/`; table printed by: <command>
- Jobs: IDs. Cost: `scripts/cost_ledger.py sum --jobs ...`
