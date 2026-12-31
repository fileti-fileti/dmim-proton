# Decisions (ADRs)

Never edit an accepted ADR; write a new one that supersedes it and link both ways.
Status: Proposed → Accepted → "Superseded by NNNN".
Decisions need the owner's "ok"/"approved" plus the agent's justification; no teach-back
(ADR-0017). ADRs only for general choices on physics, protocol, analysis or infrastructure.
Numbers 0013-0016 are not used here (project ADRs of hidrotopia-co2). Projects number their
own ADRs from 0101, so template and project numbers never collide (ADR-0017).

| ADR | Title | Status |
|---|---|---|
| [0001](0001-conventions.md) | Repo conventions and decision process | Accepted; decision process and research rule 1 superseded by 0017 |
| [0002](0002-repositories.md) | Template repo plus one repo per project | Accepted |
| [0003](0003-sync-mac-hub.md) | Sync through the Mac hub with bare repos | Superseded by 0012 |
| [0004](0004-locations-and-storage.md) | Repo locations and large-storage symlinks | Accepted (neumann); bare repos and SDumont superseded by 0012 |
| [0005](0005-cost-and-ask-first.md) | Cost accounting and ask-first limits | Accepted (partial) |
| [0006](0006-language.md) | Language of docs and chat | Accepted |
| [0007](0007-python-environments.md) | Python environments recorded per machine | Accepted |
| [0008](0008-legacy-results.md) | Legacy work stays in place; registered as legacy-* | Accepted |
| [0009](0009-cost-ledger-per-machine.md) | One cost ledger file per machine | Accepted |
| [0010](0010-ledger-attribution-and-shared-extension-list.md) | Ledger attribution by WorkDir; shared blocked-extension list | Accepted |
| [0011](0011-workflow-and-tasks.md) | Session and task workflow; tasks live in the status block | Accepted |
| [0012](0012-github-origin-and-sdumont-locations.md) | GitHub as origin; SDumont locations | Accepted |
| [0017](0017-lighter-decision-process.md) | Lighter decision process: the owner's ok replaces the teach-back | Accepted; research rule 1 (item 3) superseded by 0110 |
| [0018](0018-idle-node-alert.md) | Idle-node alert: n09-n12 should never sit idle | Accepted |
| [0101](0101-idle-node-alert.md) | Idle-node alert: n09-n12 should never sit idle (project) | Superseded by 0018 |
| [0102](0102-label-level-blyp-d3.md) | Label level: BLYP-D3 | Accepted |
| [0103](0103-targeted-dataset-no-iterative-al.md) | Targeted dataset instead of iterative active learning | Accepted; AIMD forces as labels superseded by 0104; corrections superseded by 0105 |
| [0104](0104-labels-from-single-points.md) | Labels from single points with stress, dipole and charges | Accepted |
| [0105](0105-directed-mlmd-round.md) | One planned MLMD round (directed cycle) before production | Accepted; ensemble, states, length and T criteria of round 1 amended by 0111 |
| [0106](0106-no-d3-on-metal-cations.md) | No D3 on pairs that involve a metal cation | Accepted |
| [0107](0107-stress-out-of-label-rule-nvt-at-experimental-density.md) | Stress out of the label-settings rule; production MLMD at the experimental density | Accepted |
| [0108](0108-orca-dlpno-reference-for-the-error-bar.md) | ORCA DLPNO-CCSD(T) as the reference of the BLYP-D3 error bar (D7) | Accepted |
| [0109](0109-model-0-group-recipe-short-range.md) | Model 0: the group's MACE recipe, short-range, fine-tuned (D6) | Accepted |
| [0110](0110-empirical-first.md) | Empirical first: a-posteriori comparison over a-priori gates | Accepted |
| [0111](0111-round-1-nvt-two-volumes.md) | Round 1 at NVT, two volumes per state, 2 × 100 ps | Accepted |

## Template

```
# NNNN. <title>
- Status: Proposed | Accepted | Superseded by [NNNN](...)
- Date: YYYY-MM-DD. Decided by: <who>

## Context
## Decision
## Owner's approval and agent's check
## Consequences
```
