# Cross-Asset Carry - implementation and session record

Status: **PLAN CAC-1.1 AND CAC-1 SOFTWARE AWAIT INDEPENDENT REVIEW; NOT FROZEN;
NO CARRY RETURN COMPUTED.** See section 4.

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

## 2. Next step recorded by Claude before review

The next step is CAC-0: independent review of the plan, then the four owner
decisions in its section 9. Nothing after CAC-0 is authorized.

## 3. Independent CAC-0 review, 2026-12-31 (Codex)

**Disposition: reject CAC-1.0 for freeze.** Draft quality: 5/10. The question,
sample clock, signed primary test and conjunctive vetoes are stated. The open
findings below can change the data, trades, costs or verdict. CAC-0 is still
open. The owner assigned Claude implementation and Codex review, and
authorized one matching-lane push for Claude's counter-review.

- Repository: [trading_agent](https://github.com/SheltonChen2017/trading_agent).
- Worktree: `/Users/sheltonchen/Documents/Codex/2026-09-03/f/trading_agent__cross_asset_carry`.
- Branch: `codex/strategy-cross-asset-carry`. The exact pushed implementation
  range was `6033cf3c3623161ff074dbe8cb3e083387c391e7..676b76c9689410f4ac34820e7e8b31c2313a919f`.
  The reviewed head matched the fetched remote and a clean lane worktree.
- Reviewed plan SHA-256: `28caf820d3e26c6f6b4b138368b39d0299850887928309e67c66fab579c0cd00`.
  Review changes are confined to this lane record.

| Reviewed commit | Disposition | Evidence |
|---|---|---|
| `c43e54eb33675adee4f254e585c7701d0f8cac2d` | Rejected for freeze | CAC-REV-001 through CAC-REV-009. Retain the draft as the reviewed snapshot. |
| `676b76c9689410f4ac34820e7e8b31c2313a919f` | Accepted after correction | CAC-REV-010. Its archive observations are historical author reports. This section records their verification limits and the independent disposition. |

### 3.1 Issue ledger

There were no P0 or P1 findings in these two documentation commits. Plan line
numbers refer to the reviewed SHA above.

| ID | Priority | Status | Commit | Location | Issue and impact | Evidence | Reason for fix | Correction | Verification |
|---|---|---|---|---|---|---|---|---|---|
| CAC-REV-001 | P2 | Open | `c43e54eb` | §3 item 5, §4.2 lines 119–134, D3/D5 | The last vendor bar is future-derived expiry evidence. The five-session anchor and the delivery cutoff are ambiguous, and D3 can pass a contract that misses the safety buffer. | Dated exchange and calendar cases below. | Contract identity and roll feasibility must be reproducible at the decision cutoff. | Pin effective-dated exchange calendars and deadlines, require the buffer from the planned exit in a named session calendar, define cutoff equality and applicable notice/assignment deadlines in the picker, and audit the full rule in D3. Identify deliberate eligible-month subsets. | Independent picker and adverse calendar fixtures pending. |
| CAC-REV-002 | P2 | Open | `c43e54eb` | §§4.1–4.2, §4.5 volume rule, D5 | Daily labels can expose volume, open interest or prices before publication. A near/far pair may mix observation dates, and the far fallback is undefined when a close exists with zero or missing open interest. | ICE and CME publication schedules and the Apr 18, 2022 closure below. | As-of eligibility, signal and costs can change with data vintage or stale prices. | Define venue clocks, fields, publication lags or verified availability timestamps, fallback synchronization and far-contract refusal/skip rules. Repeat D5 on the availability-filtered inputs while retaining calendars published by the cutoff. | Timestamp and missing-data fixtures pending. |
| CAC-REV-003 | P2 | Open | `c43e54eb` | §4.4 lines 154–171, D2/D6, CAC-1 | Same-contract daily returns do not identify the causal choice of contract for each historical pair. Window membership, covariance/missingness, volatility conventions, active-class counting and exposure are underspecified. | With rank scores −1.5, −0.5, 0.5, 1.5 and volatilities .10, .10, .20, .20, inverse-volatility weights sum to −10 before class scaling. A common scale preserves this net short. | Independent builds can produce different weights despite identical closes. | Specify dated roll and warm-up, return convention and standard-deviation divisor, window alignment and missingness, nonfinite/nonpositive inputs, floor/refusal for degenerate variances or all ties, post-screen activity, intended net exposure and the exact cap/combination formulas. Compare signals, weights, refusals and cap events across builds. | Synthetic algebra checked. Weight and missingness parity pending. |
| CAC-REV-004 | P2 | Open | `c43e54eb` | §§4.1, 4.4–4.5, D4/D7, CAC-2 | Weighted price ratios leave executable fills, accounting, and transition costs undefined. A settlement can exist without trades. Going flat can incur costs even though §4.4 calls the flat month zero. | CME settlement definitions and zero/negative price advisory below. | These choices change net P&L and G1–G4. The owner defaults to order-based backtests. | Freeze orders, fill eligibility and price, size/rounding, contract multipliers, FX/NAV and drift, same-contract changes, roll and sign-reversal legs, partial or missing fills, fees by leg, and timing of final and inactive-period unwinds. Define behavior for signed and zero prices. If a non-order diagnostic is proposed, document the reason and interpretation limits before authorization. | Entry/exit, unfilled-close, adverse-price and cash-transition fixtures pending. |
| CAC-REV-005 | P2 | Open | `c43e54eb` | §4.5 and §5 lines 215–239 | A single current tick per root understates the one-tick component on older contracts. | CME effective dates and vendor crosswalk below. | The mispricing reaches both the primary and doubled-cost series. | Pin historical outright ticks, price units, alias/venue mappings and effective date or maturity for every included contract. Use the metadata for the actual traded leg. | Several historical mismatches confirmed. Full 40-market validation pending. |
| CAC-REV-006 | P2 | Open | `c43e54eb` | §§3, 5 lines 184–204, D2 | The full-period coverage/liquidity screen uses later data to choose earlier holdings. RTY also cannot meet the 95% rule as a single CME listing. | 95% requires 171 monthly observations. CME RTY has at most 97 before warm-up. ICE's separate contract overlapped CME. See sources below. | The tested universe and point-in-time claim depend on the identity and selection rule. | Choose an as-of/pre-sample universe for confirmation or explicitly seek authorization for a retrospective, coverage-conditioned diagnostic. Bind candidate inventory, denominators and missingness, alias/venue transition and no cross-venue curve pairs, and the precedence of the fixed list versus the thresholds. Stop on unexplained mismatch. | Bound and venue overlap verified. Actual archive mapping and shortlist pending. |
| CAC-REV-007 | P2 | Open | `c43e54eb` | §6 lines 243–280 | The bootstrap and G2–G4 leave conventions that can turn failure into pass. Removing a class can leave only two classes on dates where equity is already inactive. | Calendar and p-value boundary checked below. | A single confirmatory look needs a deterministic statistic and vetoes. | Pin inputs, bootstrap and p-value algorithm, and Sharpe definition. Bind G2 cut and cost attribution, G3 stress treatment of fills/NAV, and G4 reconstruction, renormalization, class minimum and liquidation costs. | Boundary arithmetic checked. Independent fixture and specification pending. |
| CAC-REV-008 | P2 | Open | `c43e54eb` | §1, §7 lines 303–330, §8 | The post-result rerun and provisional rescue contradict the one-look commitment. The crash carveout depends on display, leaving partial and persisted outcomes unaccounted for. The proposed post-July confirmation can overlap the primary liquidation. | Final primary holding period ends Aug 19, 2025 under §4.1. | Repeated looks and reused outcomes make the decision rule outcome-dependent. | Define and log the outcome-materialization boundary, including partial results and logs. Permit a retry only on verified pre-outcome failure under the same frozen rules. Make post-outcome INVALID terminal for this epoch, with no rescue path to CAC-3. Any new epoch needs fresh authorization, budget and an untouched window after the final primary exposure and outside protected periods. | Read-only state and calendar checks complete. Revised transitions pending. |
| CAC-REV-009 | P2 | Open | `c43e54eb` | §6 lines 248–250, §9 item 1 | The proposed 0.0125 is unallocated. Reducing or borrowing an existing slot conflicts with the standing fixed-family rule. | [Action Plan multiplicity amendment](../ACTION_PLAN_2026-08-20.md) and [project direction](../THREE_STRATEGY_PROJECT_DIRECTION.md). | Proceeding requires an owner decision that explicitly binds this lane's selection accounting and spending. | Resolve family membership or separate exploratory scope and pin the approved threshold consistently. Preserve existing protected periods and fixed slots under the current rule. | Owner decision pending. |
| CAC-REV-010 | P3 | Corrected in review record | `676b76c9` | Record §§1–2 | The status was pre-review. The 40-of-54 screen, cocoa gap and entry/exit check lack a tracked per-market baseline, so those author observations cannot serve as independent D2/D4 evidence. | Only the plan and record were in the reviewed range. The plan lists 40 admissions and 12 rule exclusions plus judgment exclusions. | Distinguish reported coverage from independently reproduced coverage and preserve the outstanding gate. | Record review status and document the evidence boundary here. CAC-1 must independently reconstruct coverage and reconcile the inventory under the approved rule. | Exact tree and changed-file list verified. Coverage remains unaudited. |

### 3.2 Exchange and statistical checks

**Contract dates.** ICE's cocoa change took effect with March 2022 delivery.
Before that, notice was ten exchange business days before the first business
day of the delivery month. The revised rule counts back from the sixth
business day. That supports the draft's historical rationale, while the
calendar and cutoff should drive each actual eligibility decision. Brent's
historical shift began with March 2016. ICE lists Feb 2016 last trade as Jan 14
and Mar 2016 last trade as Jan 29. Applying the new rule to the older
contracts would change eligibility. [ICE cocoa circular](https://www.ice.com/publicdocs/futures_us/exchange_notices/ICE_Futures_US_ExNotCocoaJune20210629.pdf),
[ICE Brent circular, Appendix A](https://www.ice.com/publicdocs/circulars/13154.pdf#page=4).

Under the NYSE clock the May 2024 rebalance enters May 20 and exits June 17.
July WTI last trades June 20. It passes a five-session buffer measured from
entry and fails one measured from exit. July Brent last trades May 31 under
the ICE expiry rule and would expire before the planned exit. These are
calendar cases, with no claim that the archive would select either contract.
For physically delivered products, the applicable position or assignment
deadline can precede first notice. [NYSE 2024 calendar](https://www.nyse.com/publicdocs/ICE_NYSE_2024_Yearly_Trading_Calendar.pdf),
[CME July WTI calendar](https://www.cmegroup.com/notices/clearing/2024/06/Chadv24-177.pdf#page=2),
[ICE Brent specifications](https://www.ice.com/products/219/Brent-Crude-Futures),
[CME Treasury delivery process](https://www.cmegroup.com/education/courses/introduction-to-treasuries/learn-about-the-treasuries-delivery-process).

**Availability and fills.** The 10th-last NYSE session in April 2022 was
April 18, when Eurex was closed. ICE's feed manual puts its D open interest in
a next-business-day file. CME changed when preliminary volume/open interest
was distributed in 2017. Some CME settlement files carry prior-day open
interest, and a calculated settlement can exist without trades. CME also
allows negative or zero CL prices, which require explicit handling for a
log ratio or tick-over-price calculation. [NYSE 2022 calendar](https://www.nyse.com/publicdocs/ICE_NYSE_2022_Yearly_Trading_Calendar.pdf),
[Eurex closure](https://www.eurex.com/ex-en/trade/trading-calendar/Eurex-is-closed-for-trading-and-clearing-exercise-settlement-and-cash-in-all-derivatives-2880926),
[ICE data guide](https://www.ice.com/publicdocs/futures/ICE_Futures_Data_MFT_User_Guide.pdf#page=5),
[CME publication timing](https://www.cmegroup.com/notices/electronic-trading/2017/10/20171002.html),
[CME settlement definitions](https://www.cmegroup.com/trading/about-settlements.html),
[CME energy price advisory](https://www.cmegroup.com/notices/clearing/2020/04/Chadv20-160.html).

**Tick checks.** The current outright NQ tick is 0.25 index points and SI
is 0.005 per troy ounce. Historical exchange notices verify these counterexamples
to a constant table. FirstRate's public symbol map identifies A6 as 6A and
AD as 6C. Pin the mapping for the actual archive vintage. [NQ specs](https://www.cmegroup.com/markets/equities/nasdaq/e-mini-nasdaq-100/specs),
[SI specs](https://www.cmegroup.com/markets/metals/precious/silver/specs),
[FirstRate symbol changes](https://firstratedata.com/blog/49/futures-bundle-update).

| Vendor root | Old tick → new tick | CME change |
|---|---|---|
| ZT | 1/128 → 1/256 | Jan 14, 2019 trade date. [CME 18-192](https://www.cmegroup.com/notices/clearing/2018/05/Chadv18-192.html) |
| J1 | 0.000001 → 0.0000005 | June 22, 2015 trade date. [CME 15-122](https://www.cmegroup.com/tools-information/lookups/advisories/clearing/Chadv15-122.html) |
| E6 | 0.0001 → 0.00005 | Jan 11, 2016 trade date, from Mar 2016 maturity. [CME 15-407](https://www.cmegroup.com/tools-information/lookups/advisories/clearing/15-407.html) |
| AD | 0.0001 → 0.00005 | July 11, 2016 trade date, from Sep 2016 maturity. [CME SER-7661R](https://www.cmegroup.com/notices/ser/2016/06/SER-7661R.pdf) |
| A6 | 0.0001 → 0.00005 | Nov 23, 2020 trade date. [CME 20-353](https://www.cmegroup.com/notices/clearing/2020/09/Chadv20-353.html) |
| E1 | 0.0001 → 0.00005 | May 2, 2022 trade date. [CME SER-8936](https://www.cmegroup.com/notices/ser/2022/03/SER-8936.pdf) |

**Coverage.** CME launched RTY July 10, 2017. ICE retained several Russell
2000 maturities through their expiries. Its separate listing also changed
multipliers in 2016. If the vendor joins the two, require a dated transition
and leg-level symbol, tick and multiplier evidence. The 40% far positive
open-interest requirement is already implied for commodities by the 95%
signal requirement if both use all 180 decisions and the same valid far
observations. Record the exact denominators and reconcile the 54 names
without tuning thresholds to recover the reported count. Coverage selection
preceded strategy P&L, with prior exposure to price-derived volatility,
extreme moves and correlations already disclosed. [CME RTY launch](https://www.cmegroup.com/notices/electronic-trading/2017/04/201704241.html),
[ICE Russell transition](https://www.ice.com/publicdocs/futures_us/exchange_notices/ExNot063017_Russell_Contracts.pdf),
[ICE multiplier notice](https://www.ice.com/publicdocs/futures_us/exchange_notices/ExchangeNotice_Price_Multiplier_Change102116.pdf).

**Test contract.** One reproducible candidate for §6 is 180 ordered finite
net observations, resampling the centered series with uniform restarts
at probability 1/6 and circular continuation, a fixed generator and draw
order, and an absolute-tail count at equality. With the plus-one p-value
`(hits + 1) / 20001`, 249 hits pass 0.0125 and 250 fail. Claude should
preregister the exact convention and a deterministic fixture. The published
IID-normal power approximation checks out as an illustration. Six-month
mean blocks alone do not establish calibration under dependence, structural
change, or a coverage-selected universe. The 154 G2 decisions start after
the paper's sample and before its first working-paper release. They overlap
G1. Define the annualization, sample standard deviation, zero and degenerate
cases and the accounting boundary for the G2 slice. Bind one cost-stress
and four leave-one-class-out variants. G2–G4 are valid vetoes under the
stated G1-only success claim. A separate success claim or rescue would
change the look accounting. [Stationary bootstrap paper](https://doi.org/10.1080/01621459.1994.10476870),
[NBER working paper history](https://www.nber.org/papers/w19325).

### 3.3 Validation and next action

At the exact implementation head, `tests/test_active_document_consistency.py`
passed 69 tests in 7.82 s, with zero failures, skips or warnings reported
(Python 3.13.15 on macOS, isolated temporary environment with the pinned
direct test dependencies). Git diff whitespace and SHA-256 checks passed.
NYSE calendar arithmetic reproduced 180 decisions and 154 G2 decisions.
It did not reproduce the provider's SPY session file. No full suite or compile
check was run for this plan-only review. No underlying archive was accessed,
no carry return or strategy outcome was computed, and no research look or
QuantConnect job was spent.

**Next action for Claude.** Counter-review this pushed record against the
exact plan and sources. Address the open findings in a revised draft. The
owner still needs to settle the research exception, error budget and schedule,
and record the review workflow for any later freeze. The same-lane push and
counter-review direction applies to this round. CAC-1 needs the reviewed
freeze and scope authorization. Outcome access, CAC-2, deployment and trading
remain outside this review.

> Resume in the existing cross-asset carry worktree. Read CLAUDE.md, the Action
> Plan, the CAC-1.0 plan and this section. Counter-review the review commit,
> resolve the draft findings and bring owner decisions back for CAC-0. Preserve
> zero looks and keep every later milestone gated.

## 4. Counter-review and CAC-1, 2026-12-31 (Claude)

**Owner direction.** "when it pushes, start counter review and implement the next
milestone. push when done", then "for the undecided matter i'll use your
recommendation". The recommendations adopted on that basis are listed in plan
section 9. The owner can overrule any of them before the freeze.

**Sequence.** Section 3 says CAC-1 needs the freeze first. The owner's direction
starts it earlier. CAC-2 still needs a freeze and its own instruction.

| Reviewed commit | Disposition |
|---|---|
| `b63521e9eaaa6918d000737682d389593af8fae1` | Accepted. All ten findings are valid. Two were extended below. |

| New commit | Content |
|---|---|
| `732904b93d5a8e696a1a684d6d986833aaa5d233` | Plan CAC-1.1, SHA-256 `78bc0c0c0c0c1c36360832f78dbc3b198f246daca3cfabb047c3ec58986063a0` |
| `15f7337b27c569e73fc3197181ec730b765daa5b` | CAC-1 software and tests |
| The commit after it | This record |

### 4.1 Response to each finding

| ID | Answer in CAC-1.1 | Evidence |
|---|---|---|
| CAC-REV-001 | Date rules are written out per market, with dated Brent and cocoa rules. Both buffers count from the exit day | The four Brent and WTI dates the review cites equal the archive's last bars. Two builds agree |
| CAC-REV-002 | Volume and open interest come from the last bar before D. Both prices share one date | Rebuilding 16 decisions without later data, and without activity dated D, changed nothing |
| CAC-REV-003 | Windows, missing days, divisors, ties, refusals, cap and combination are exact. Net money exposure is allowed and reported | Two builds agree on every weight |
| CAC-REV-004 | Order ledger with fill, price, cost and account for every leg. Missing close stops the run | Synthetic tests only |
| CAC-REV-005 | Dated ticks | Traded highs and lows confirm all six changes in the review. They also show three it did not list: N6 (2021-08), MP (2014-07) and FESX (half points from 2021-06, for a time) |
| CAC-REV-006 | Monthly list from the past 12 decisions; 52 fixed candidates. RTY starts at the CME listing | The archive's RTY files run back to 2008, so the vendor does join two contracts |
| CAC-REV-007 | Bootstrap fixed down to the draw order. G2 to G4 defined, including two-class months | 249 hits pass and 250 fail, as the review calculated |
| CAC-REV-008 | The look is spent when an outcome exists, shown or not. INVALID is final. The provisional rescue is removed | Plan section 7 |
| CAC-REV-009 | Separate 0.0125 for this lane; older slots untouched; five-lane bound 0.0625 disclosed | Owner's delegated decision. The Action Plan does not show it yet |
| CAC-REV-010 | Accepted. The 40-of-54 screen is withdrawn, not reproduced | Replaced by the audit below |

### 4.2 Found while building

| ID | Priority | Status | Issue | Fix |
|---|---|---|---|---|
| CAC-CR-001 | P2 | Fixed | When the nearest contract had a quiet day, CAC-1.0 moved to a more distant one | The market sits out that month |
| CAC-CR-002 | P2 | Fixed | The 10x class cap would bind for bonds in 140 of 180 months and break the equal-risk rule | Cap of 50. It never binds. Bond need: median 17.5, highest 47.3 |
| CAC-CR-003 | P2 | Fixed | Some trade days have a settlement but no volume | Fill at 10 times normal cost; stop above 0.5% of legs. Actual: 7 of 14,376 |
| CAC-CR-004 | P2 | Fixed before commit | A date rule reaching past the known calendar returned a wrong day silently | It now raises an error |

These changes used volume, volatility and gross exposure. No carry sign, rank or
return was looked at.

### 4.3 Results of the stop conditions

| Condition | Result |
|---|---|
| D1 fingerprint | Pass |
| D2 two builds | Pass. 10,972 pick rows and 9,360 weight rows match, numbers to 1e-9. 180 decisions; last exit 2025-08-19 |
| D3 dates | No held contract breaks a rule. Mismatches with last bars remain, see below |
| D4 fills | Pass. No missing close; 7 legs without volume; 437 thin legs |
| D5 no later data | Pass for the 16 decisions tested |
| D6 synthetic tests | Pass. 56 tests; each of 24 deliberate breaks was caught |
| D7 settlements | Pass on a sample. CL May 2020 closes are -37.63 and 10.01. For 10 of 11 markets, autumn 2023 closes sit nearer the settlement window than the last trade. KC was inconclusive |
| D8 | Open: needs the freeze |

**Coverage.** 48 of 52 candidates hold a position at some point. Eligible markets
per month: commodity 14 to 22, bond 5 to 10, currency 6 to 8, equity 3 to 8. Equity
is inactive in 8 months. All 180 months have a portfolio. Gross notional: median
5.6 times capital, highest 13.2.

**D3 mismatches.** HE last bars come two sessions late in 83 of 118 contracts, and
NKD one or two late in all 69. These look like final-settlement bars. Elsewhere, 26
of the 28 listed roots differ in a few contracts: one session early, which fits
vendor bars on exchange holidays, or late, which fits stray bars. The causes were
not confirmed one by one. In every month used, the held contract's last bar is at
least five sessions after the exit.

### 4.4 Limits

- The second build came from a separate Claude agent that saw only the plan. It
  shares the first author's general knowledge, so both could hold the same wrong
  belief about an exchange rule. A Codex check of the date tables is worth more.
- Session calendars are rebuilt from vendor bars, not from published calendars.
- KC, CT, N6 and MP facts were read through search summaries.
- Known CME, COMEX and Treasury deadline rules were not checked at source.
- FirstRate's own symbol map was not compared with the archive.
- The complete repository test suite was not run.

**Validation.** `tests/cross_asset_carry` and
`tests/test_active_document_consistency.py`, both with `--noconftest`.

```
python -m research.cross_asset_carry.audit CONTRACTS.zip SPY_DAILY.zip DIR_A
python -m research.cross_asset_carry.crosscheck CONTRACTS.zip SPY_DAILY.zip DIR_B
python -m research.cross_asset_carry.compare DIR_A DIR_B
```

The output folders hold values derived from licensed data. Keep them out of the
repository.

**Look accounting.** Strategy returns computed: 0. Research looks spent: 0.
QuantConnect jobs: 0.

### 4.5 Next step

Codex reviews the two commits named above. The date tables, the ledger rules and
the three rule changes in 4.2 matter most. If the plan is accepted, record its hash
to freeze it. CAC-2 stays locked until the owner asks for it in words.
