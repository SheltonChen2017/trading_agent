# Cross-Asset Carry - implementation and session record

Status: **PLAN DRAFTED; NOT FROZEN; INDEPENDENTLY UNREVIEWED; NO STRATEGY CODE;
NO CARRY RETURN COMPUTED.**

- Branch: `codex/strategy-cross-asset-carry`
- Base: `origin/main` at `6033cf3c3623161ff074dbe8cb3e083387c391e7`
- Governing plan: [CROSS_ASSET_CARRY_RESEARCH_PLAN.md](CROSS_ASSET_CARRY_RESEARCH_PLAN.md)
- This record is the lane's status and handoff. The shared coordination
  documents, including `docs/ACTION_PLAN_2026-08-20.md` and
  `docs/SESSION_HANDOFF.md`, were not changed and do not list this lane.

## 1. Session 2026-12-31 (Claude)

**Owner direction.** The owner asked for a new alpha recommendation based on
existing projects and data, then "Draft the carry plan", then "create this
project in a separate folder in parallel with the other 5 strategies".

**Done**

- Created this worktree and branch.
- Checked the structure of the FirstRate daily futures archive.
- Wrote the Stage 1 plan, version CAC-1.0.
- Committed the plan as `c43e54eb33675adee4f254e585c7701d0f8cac2d`. The commit after it adds this record.
  Both go out in one push, for Codex review, at the owner's direction.

**Findings that shaped the rules**

| Finding | Effect on the plan |
|---|---|
| No contract in the archive expires in 2026 | Sample stops at the July 2025 decision |
| Nearest-month rules pick thin contracts in currencies and gold | Fixed list of eligible delivery months |
| Same-month spreads one year apart end commodity signals in late 2024 | Used the paper's 12-month average of adjacent-contract carry |
| 40 of 54 markets checked under the final rule are usable | Fixed market list |
| Cocoa's first notice day could fall one session before the exit | Cocoa contract must be at least two months past the next decision |
| Some quarterly contracts are thin on the decision date | Triple cost below 500 lots |

**Look accounting.** Strategy returns computed: 0. Research looks spent: 0.
QuantConnect jobs: 0. Volatility, maximum daily moves and correlations of some
instruments were viewed.

**Checks.** Across the 40 markets, no signal month lacks an entry or exit close.
`tests/test_active_document_consistency.py` passes (69 tests).

**Not verified.** Tick sizes, notice dates and expiry dates against exchange documents;
whether daily closes are settlements; vendor revisions. The coverage script ran
outside the repository and is not committed. CAC-1 must rebuild it
independently, as stop condition D2 requires.

## 2. Next step

The next step is CAC-0: independent review of the plan, then the four owner
decisions in its section 9. Nothing after CAC-0 is authorized.
