# Cross-Asset Carry: Stage 1 futures test plan

**CAC-1.1 | Prepared 2026-12-31 by Claude | Replaces CAC-1.0**

**Status: DRAFT, NOT FROZEN. CAC-1.0 was independently reviewed and rejected
for freeze; this revision answers that review and has not itself been reviewed.
No carry return has been computed.** The rules below become binding only when the owner freezes
this exact file by SHA-256 (section 8). Until then nobody may compute a
strategy return, a signal/return correlation, or a class or market profit.

## 1. Decision summary

**Question.** After realistic costs, did a long-short portfolio that buys
high-carry futures and sells low-carry futures earn a reliably positive return
between August 2010 and August 2025?

| Item | Fixed choice |
|---|---|
| Signal | 12-month average of annualized futures carry |
| Markets | 52 candidates; each month's list uses only information available then |
| Trading | Monthly orders, filled one session after the decision |
| Portfolio | Rank-weighted long-short inside each class; equal risk across classes |
| Sample | 180 monthly decisions, 2010-08-18 through 2025-07-18 |
| Primary test | Mean monthly net return differs from zero, two-sided p <= 0.0125, and is positive |
| Looks | One. One specification, one run, one final verdict |
| If it fails | The lane closes. No retuning on this data |
| If it passes | Permission to *design* the ETF version. No trading |

This is a research test only. The futures and short positions are simulated
to find out whether the signal works. They are not a proposal to trade futures.

## 2. Why test this

**Mechanism.** Carry is what a position earns if prices do not move. Investors
may demand extra return for holding assets with high carry because those assets
do badly when liquidity dries up or volatility rises. If so, the premium is
payment for a real risk and losses will cluster in bad times.

**Published evidence.** Koijen, Moskowitz, Pedersen and Vrugt, "Carry"
(Journal of Financial Economics, 2018) [S1]. Their data end in September 2012.

| Published result, before costs | Sharpe |
|---|---:|
| 12-month-average carry, all nine classes combined | 1.12 |
| Commodities | 0.65 |
| Currencies | 0.55 |
| Global equities | 0.58 |
| 10-year global bonds | 0.46 |
| US Treasuries by maturity | 0.78 |

Their Table 9 reports that the classes used here stay positive after estimated
trading costs. The averaged signal traded far less than the unaveraged one.

**Why the result may be weaker here.** This test uses four classes instead of
nine, about 5 equity markets instead of 13, and about 8 currencies instead of 20. Published
effects also tend to shrink after publication. The published Sharpe is a reason
to look, not a forecast.

**Difference from existing lanes.** The five current lanes use events in
individual US stocks. This one uses futures curves and no company data.

## 3. Data

**Source.** FirstRate Data individual futures contracts, daily bars.

- File: `firstrate/market/Futures_-_Most_Active_130_Most_Active_Futures/1-Day_Archive.zip`
  on the owner's USB drive; 70,300,552 bytes.
- SHA-256: `85e9237822326f4b8e930d2d28de981b49b9b21395227af11d9c1432533c42f7`
- Calendar: NYSE sessions, taken from the daily SPY file in the same collection.

**What was checked before this draft (no returns).** Contract counts, dates,
volume, open interest, tick sizes, coverage of the section 4 rules, volatility
and maximum daily moves of some instruments, and correlations between
continuous futures series. For CAC-1.1: trailing volatility, gross notional, traded
volume on trade days, and price increments.

**Known limits**

1. The archive has no contracts expiring in 2026. Signals therefore stop in
   mid-2025, and the sample cannot be extended without a new archive.
2. Prices look like exchange settlements: they usually change on zero-volume
   days. The vendor does not state this.
3. This is a present-day vendor file, not a record of what was visible each
   day. Settlement prices are rarely revised, but this remains an assumption.
4. The far contract of a bond often has no open interest at the decision date.
   Its price is then an exchange calculation, not a traded price.
5. The vendor chose "most active" markets with hindsight. Markets that faded
   may be missing, which could flatter the result. The monthly market list in
   section 5 cannot repair this.
6. The vendor joins two different Russell 2000 contracts under RTY. Only the CME
   contract, listed 2017-07-10, is used.
7. A few bars carry a zero close. These are treated as missing, not as prices.

## 4. Fixed rules

"Session" means an NYSE session unless a rule says "root session", which means a
weekday on which any contract of that root has a bar. Outside the archive's dates,
every weekday counts. Codes such as CL are vendor roots.

### 4.1 Decision clock and what is known when

- **Decision day D:** the 10th-last session of each calendar month.
- **Trade day E:** the next session after D.
- **Exit day X:** the next decision's trade day.
- **Prices for the signal:** daily closes for D. These are published on the
  evening of D, after which orders are prepared for E.
- **Volume and open interest:** from the contract's last bar dated before D, and
  no older than two sessions before D. This is its **activity bar**. A bar with
  zero volume still counts as the last bar. Exchanges publish final activity on
  the following morning, so figures for D itself never choose anything.
- **Valid close:** finite and above zero. Anything else counts as missing.
- **Price date P:** D if both contracts have a valid close on D, otherwise the
  session before D if both do. The two prices must always share one date.

### 4.2 Which contracts are used

**Eligible months.** Financial futures use March, June, September and December.
Commodities use the months below. Letters are standard futures month codes.
The lists deliberately leave out thinly traded listed months.

| Market | Months | Market | Months |
|---|---|---|---|
| CL, B, NG, HO, RB | all | ZC, ZW, KE | H K N U Z |
| GC | G J M Q Z | ZS | F H K N X |
| SI, HG | H K N U Z | ZL, ZM | F H K N Z |
| PL | F J N V | KC, CC | H K N U Z |
| PA | H M U Z | SB | H K N V |
| LE | G J M Q V Z | CT | H K N Z |
| HE | G J M N Q V Z | OJ | F H K N U X |

**Last trading day.** These follow each exchange's published rule, counted in
root sessions. "Month" means the delivery month. The vendor's last bar is used only
to check them.

| Market | Last trading day |
|---|---|
| CL | Third session before the 25th of the prior month; if the 25th is not a session, third before the last session preceding it |
| B, to February 2016 | Session before the 15th day before the month starts; if that day is not a session, the session before the last one preceding it |
| B, from March 2016 | Last session of the second month before; if that month is December, the session before that |
| NG | Third-last session of the prior month |
| HO, RB, SB | Last session of the prior month |
| GC, SI, HG, PL, PA, G | Third-last session of the month |
| ZC, ZS, ZW, KE, ZL, ZM | Last session before the 15th |
| KC / CC / OJ / CT | 9th-last / 12th-last / 15th-last / 17th-last session of the month |
| LE, ZT, ZF | Last session of the month |
| HE | 10th session of the month |
| ZN, US, UB | 8th-last session of the month |
| FGBS, FGBM, FGBL, FGBX | Second session before the first session on or after the 10th |
| Currencies | Second session before the third Wednesday; AD: first session before |
| NKD | Session before the second Friday |
| Other equity | Third Friday, or the last session before it |

**Delivery deadline.** The first day a holder of a long position can be drawn into
delivery, counted back from the first session of the month:

| Market | Deadline |
|---|---|
| KC | 7 sessions before |
| CT | 5 sessions before |
| CC, to December 2021 | 10 sessions before |
| CC, from March 2022 | 10 sessions before the 6th session of the month |
| GC, SI, HG, PL, PA, ZC, ZS, ZW, KE, ZL, ZM, LE, ZT, ZF, ZN, US, UB | 2 sessions before |
| All others | None before the last trading day or the delivery month |

**Held contract.** Take the nearest eligible contract that passes the date rules:

1. its delivery month is later than the calendar month of the next decision;
2. its last trading day is at least five root sessions after X;
3. its delivery deadline, if any, is at least two root sessions after X.

That contract must also have positive volume and open interest on its activity
bar, and a valid close on D or on the session before D. If it does not, or it is
not in the archive, the market has no held contract that month. The rule never
moves on to a more distant contract.

"At least n root sessions after X" means the date is the n-th root session
following X, or later.

**Far contract.** Look at the next two eligible delivery months after the held
one, no more than six months later. A month missing from the archive still uses
up one of the two. For P = D, take the first with a valid close. If
the held contract has no close on D, or neither far contract does, repeat for the
session before D. A commodity far contract also needs positive open interest on
its activity bar; one without it is skipped. If nothing qualifies, the market
has no carry observation that month.

### 4.3 Carry signal

For held price `N`, far price `F`, and `m` months between delivery months:

`carry = ln(N / F) x 12 / m`

Positive carry means the later contract is cheaper. The holder gains if the
curve does not move.

- **Signal:** the simple average of carry over the last 12 decisions, including
  the current one. At least 10 of the 12 must exist, including the current one.
  Each past carry keeps the value it had on its own decision day.
- **Bonds only:** divide the signal by the market's volatility (section 4.4). If
  that is undefined or below 0.1%, there is no signal.
  Otherwise the ranking would mostly sort bonds by maturity. The paper
  adjusts bonds by duration for the same reason.

*Arithmetic example, invented numbers:* N = 80.00, F = 79.00, one month apart.
Carry = ln(80/79) x 12 = +15.1% a year.

### 4.4 Position sizes

**Market return history.** For sessions after E and up to X, a market's history
uses the contract picked at that decision. A daily return is
`close today / previous close - 1`, both from that contract. If a session has no
valid close, the last close is carried forward and the session counts as
missing with a zero return; the next valid close then gives a multi-day return
that is not missing. The first return after E starts from the last valid close on
or before E. If no contract was picked, every session in that month is missing with
a zero return. History starts with the first decision of 2008. For RTY,
nothing before 2017-07-10 is used.

1. **Volatility.** Sample standard deviation (divisor n - 1) of the 60 daily
   returns ending on D, times sqrt(252). Missing sessions stay in as zeros, and
   at least 50 must not be missing. The same treatment applies in step 6.
2. **Eligibility.** A market is eligible if it is on this month's list (section
   5), has a signal, has a volatility of at least 0.1%, and has at least 200
   non-missing returns in the last 252 sessions.
3. **Active class.** A class needs at least four eligible markets.
4. **Rank.** Rank signals from 1 (lowest) to n (highest); ties get average
   ranks. Score = rank - (n + 1) / 2. If all signals tie, the class is inactive.
5. **Scale by risk.** Raw weight = score / volatility.
6. **Scale the class.** Apply the raw weights to the last 252 daily returns.
   Class multiplier = 10% / (sample standard deviation x sqrt(252)). If that
   deviation is zero or not finite, the class is inactive.
7. **Cap.** If the scaled class exceeds 50 times capital in gross notional,
   shrink it to exactly 50. Log it.
8. **Combine.** Divide every weight by the number of active classes. With fewer
   than three active classes, all weights are zero.

**Why the cap is 50.** Two-year notes move so little that bonds need about 18
times capital in a typical month, and up to 47, to reach 10% volatility. CAC-1.0's
cap of 10 would have bound in 140 of 180 months and left bonds with less risk than
the other classes. Weights are then divided by about four. The new cap is only a
guard against bad data. No real account should copy this gearing.

**Net exposure.** Longs and shorts balance in risk units, so score sums to zero.
They do not balance in money: a class holding low-volatility longs is net long.
This is intended. Net and gross notional are reported and never used to decide.

### 4.5 Orders, returns and costs

The test is an order simulation, with an order, fill, price and cost recorded
for every leg.

- **Account.** Starts at 1.0. Positions are fractional contracts; whole-contract
  rounding is ignored because account size is not part of the question. Foreign
  prices are treated as if quoted in dollars, so currency gains are ignored. No
  interest is added: returns are in excess of cash.
- **Size.** On E, units = weight x account value before costs / close on E.
- **Orders.** Keeping a contract trades only the change in units. Changing
  contract is a full close and a full open. A sign change in one contract trades
  the whole difference.
- **Fill.** Every order fills at that contract's close on E. A missing close is a
  **stop**, not a skip (section 7, D4). A held price at or below zero is allowed
  when closing.
- **No volume on E.** The close is then a settlement nobody traded at. The leg
  still fills there, but at 10 times the normal cost, and is logged. This stands
  in for a poor fill; it is an assumption. If more than 0.5% of legs need it,
  stop.
- **Cost of a leg** = units traded x max(tick + 0.0001 x |price|,
  0.00015 x |price|). That is one tick plus 1 basis point, at least 1.5.
- **Thin markets.** Triple the cost of a leg whose contract traded 1 to 499 lots
  on E. This only charges more; it never chooses a trade.
- **Month j's return** = account value on X before that day's orders / account
  value on E before that day's orders - 1. Opening and rolling costs therefore
  fall in the month they start. The final month also pays to close everything.
- **Flat months** stay in the sample. The first one pays the cost of closing the
  old positions, so its return can be below zero.

**Ticks.** Use the outright tick in force on the trade date.

| Markets | Tick |
|---|---|
| CL, B, CT, ZL, SB, FGBL, FGBM, G | 0.01 |
| HO, RB, B6 | 0.0001 |
| NG | 0.001 |
| GC, PL, ZM, RTY, EW, MME, MFS | 0.1 |
| SI, FGBS | 0.005 |
| HG | 0.0005 |
| ZC, ZS, ZW, KE, ES, NQ | 0.25 |
| KC, OJ, PA | 0.05 |
| CC, FESX | 1 |
| LE, HE | 0.025 |
| US, UB | 1/32 |
| ZN | 1/64 |
| ZF | 1/128 |
| FGBX | 0.02 |
| FTUK | 0.5 |
| NKD | 5 |
| SEK, NOK | 0.00001 |

| Market | Old tick | New tick | First trade date of new tick |
|---|---:|---:|---|
| MP | 0.000025 | 0.00001 | 2014-07-14 |
| J1 | 0.000001 | 0.0000005 | 2015-06-22 |
| E6 | 0.0001 | 0.00005 | 2016-01-11 |
| AD | 0.0001 | 0.00005 | 2016-07-11 |
| ZT | 1/128 | 1/256 | 2019-01-14 |
| A6 | 0.0001 | 0.00005 | 2020-11-23 |
| N6 | 0.0001 | 0.00005 | 2021-08-16 |
| E1 | 0.0001 | 0.00005 | 2022-05-02 |

FESX traded in half points for part of 2021 and 2022. The plan keeps 1 point
throughout, which charges more. PA and MFS ticks may have been larger at times.

## 5. Markets

**Candidates (52), fixed.**

| Class | Candidates |
|---|---|
| Commodity (23) | CL B NG HO RB; GC SI HG PL PA; ZC ZS ZW KE ZL ZM; KC SB CC CT OJ; LE HE |
| Bond (10) | ZT ZF ZN US UB; FGBS FGBM FGBL FGBX; G |
| Currency (10) | E6 J1 B6 A6 AD E1 N6 MP SEK NOK |
| Equity index (9) | ES NQ RTY EW; FESX FTUK; NKD MME MFS |

**This month's list.** A candidate is listed at decision D if the median
activity-bar volume of its held contract over the last 12 decisions, including
D, is at least 5,000 lots. A decision without a held contract counts as zero. No
market is listed before it has 12 decisions, counted from January 2008.

This replaces CAC-1.0's fixed list of 40, which used coverage through 2025 to
choose markets for 2010. The old open-interest threshold for far contracts is
dropped: it had been set after seeing which markets it would admit.

**Left out by judgment, before any return:** YM duplicates ES. FDAX tracks a
total-return index, so its curve contains no dividend and is not comparable.
Feeder cattle (GF) was dropped at an early coverage check and stays out.

**Weak spots to keep in view**

- Equity has few markets, and most are American.
- Bonds are really two or three curves.
- The clock sometimes forces a quarterly contract before trading has moved into
  it. The triple cost exists for this reason.

## 6. The test

**Primary measure.** The mean of the 180 monthly net portfolio returns.

**Method.** Two-sided stationary bootstrap, fully specified:

1. `x` is the 180 returns in date order, `m` its mean, `y = x - m`.
2. Generator: NumPy `Generator(PCG64(20261231))`. Draw `starts =
   integers(0, 180, size=(20000, 180))`, then `u = random((20000, 180))`.
3. In each row, column 0 uses its start. Column k uses its start if `u < 1/6`;
   otherwise it uses the previous index plus one, wrapping 179 to 0. The mean
   block is six months.
4. `hits` counts rows where `|mean of resampled y| >= |m|`.
5. `p = (hits + 1) / 20001`.

So 249 hits pass at 0.0125 and 250 fail. Any non-finite return, or a count other
than 180, stops the analysis.

**Sharpe ratio** = mean / sample standard deviation x sqrt(12) of monthly net
returns. If the standard deviation is zero, any gate using it fails.

**Significance level: 0.0125,** a separate allocation for this lane. The four
older lanes keep their fixed slots, which are not borrowed, reduced or
reassigned. Across all five the error bound becomes 0.0625, and this must be
stated wherever the result is reported.

### What this test can detect

Approximate chance of reaching p <= 0.0125 with 15 years of independent
months:

| True net Sharpe | Chance of passing the primary test |
|---:|---:|
| 0.3 | 9% |
| 0.5 | 29% |
| 0.7 | 58% |
| 0.9 | 84% |
| 1.1 | 96% |

An 80% chance needs a true Sharpe of about 0.86. **If the real effect is half
the published one, this test will probably fail.** That is acceptable: a
long-only ETF version is likely to keep only part of the effect, so an effect
too small to show up here is probably too small to use. A failure would mean
"not strong enough for this project", not "carry does not exist".

### Pass gates: all four are required

| Gate | Requirement |
|---|---|
| G1 Primary | Mean net return above zero with p <= 0.0125 |
| G2 After the paper | Sharpe of at least 0.30 over the 154 decisions from October 2012 onward |
| G3 Cost stress | Sharpe of at least 0.40 with every leg's cost doubled |
| G4 Not one class | Mean net return above zero after removing each class in turn, all four times |

- **G2** is a slice of the same 180 returns. Nothing is restarted, so it overlaps
  G1 and is not independent evidence.
- **G3** reruns the ledger with the same weights and fills. Account value, and
  therefore units, reflect the higher costs.
- **G4** reruns the ledger without the class. The remaining active classes are
  divided by their own number, and at least two must be active instead of three.

G2 to G4 can only block a pass. They can never rescue a G1 failure.

### Reported but never used to decide

Return and Sharpe before costs, each class alone, turnover, gross exposure,
maximum drawdown, skewness, worst month, correlation with SPY, and calendar-year
returns. A good class inside a failed portfolio is not a finding.

## 7. Stop conditions

### Before the run: stop and fix, no look spent

| # | Stop if |
|---|---|
| D1 | The archive's SHA-256 differs from section 3 |
| D2 | Two independent builds disagree on any decision date, contract, carry, signal, monthly list, eligibility, weight or cap |
| D3 | Published date rules disagree with the vendor's last bars without a documented cause, or any held contract breaks a section 4.2 date rule |
| D4 | Any held contract lacks a finite close on its E or X, or more than 0.5% of entry and exit legs have no volume |
| D5 | Removing everything after D, and activity dated D, changes any choice, signal or weight for D |
| D6 | Synthetic tests fail: known curves must give known signs, ranks, weights, orders, costs, profit and p-values |
| D7 | Prices are not settlements or closes from the stated day |
| D8 | The owner decisions in section 9 are missing, or the frozen file's hash differs |

If a fix needs a **rule** change, that is allowed only before any outcome
exists. It produces a new version, review and freeze.

### When the look is spent

**An outcome exists the moment any process multiplies real-data weights by a
later real price change.** It does not matter whether the number is shown, saved,
logged or partial. **Before** that point CAC-2 must save a permanent receipt and
count the look in `docs/research/alpha-result.md`. From the receipt on, the look
is spent.

A failure before the receipt may be retried under the same frozen rules, and is
logged. A failure after it may not.

### After the receipt: one final verdict

| Verdict | Condition | Consequence |
|---|---|---|
| **PASS** | G1 to G4 all met | Stage 2 design may be proposed |
| **FAIL** | G1 not met, for any reason, including "positive but not significant" | Lane closes |
| **FAIL, FRAGILE** | G1 met but G2, G3 or G4 missed | Lane closes; the failed gate is recorded |
| **INVALID** | Crash, or a verified data or software defect that affects the result | Lane closes on this data. No rerun, no Stage 2 |

A defect found after a PASS turns it into INVALID. A defect found after a FAIL
is recorded, and the lane stays closed.

### What may not happen afterwards

No new lookback, class, market list, weighting, volatility rule, start date, cost
assumption or trend filter on this data. A new attempt needs a new owner
decision, a new preregistration, its own error budget, and data that starts after
2025-08-19, the last exit day here, and stays outside the project's protected
periods.

## 8. Milestones

| Step | Work | Finished when |
|---|---|---|
| CAC-0 | Review and freeze this plan | Independent review closed; owner decisions recorded; hash recorded |
| CAC-1 | Build the data loader, contract picker, signal, sizing and ledger code; test the ledger on synthetic prices; audit the real data without returns | D1 to D7 pass, including a second independent build |
| CAC-2 | One run and one analysis | Verdict recorded, whatever it is |
| CAC-3 | Only after PASS: write a separate plan for the ETF version | A new preregistration, not a trade |

The owner directed CAC-1 to start before the CAC-0 freeze. Its code follows this
draft, so any rule changed in review must be changed in the code before CAC-2.
CAC-2 needs its own explicit instruction from the owner.

**Return lock.** Until CAC-2 is authorized, code may calculate daily returns only
to measure volatility through D. It must not multiply weights by later returns on real
data. Accounting code is tested on synthetic prices only.

**CAC-3 would have to answer:** does a long-only, unlevered ETF portfolio using
this signal beat a static mix of the same ETFs at equal risk, after costs and
tax? A Stage 1 pass does not answer that question.

## 9. Owner decisions

On 2026-12-31 the owner wrote: "for the undecided matter i'll use your
recommendation". The recommendations adopted on that instruction are:

| Matter | Decision |
|---|---|
| Error budget | A separate 0.0125 for this lane. The older lanes' slots do not change. Five-lane bound: 0.0625 |
| Research exception | A simulated long-short futures test is allowed as research. `docs/operations/MANDATE.md` and all trading permissions stay as they are |
| Schedule | CAC-0 and CAC-1 now, alongside the other lanes. CAC-2 waits for a separate instruction |
| Review | The Codex and Claude same-branch cycle applies |
| Market list | Monthly list from past data, not the fixed 40 |
| Trading model | Order simulation with fractional contracts |
| Defect after the look | Final. No rerun |

The owner can overrule any of these before the freeze. Shared documents,
including `docs/ACTION_PLAN_2026-08-20.md`, are frozen for lane work and do not
show these decisions yet.

## 10. Earlier exposure and selection

- This idea was chosen on 2026-12-31 after two others were set aside:
  last-half-hour index momentum, and buying before earnings announcements.
  All three were screened without calculating strategy returns.
- The market volume rule and other CAC-1.1 changes were set after seeing coverage,
  volume and open interest, but no carry sign, rank or return.
- The author knows the published carry results and general market history
  through 2025. The rules cannot be called blind to that knowledge.
- The 12-month average was chosen over the paper's one-month signal before any
  return, because it handles seasonality, trades less and fits the available
  contracts. The paper reports both.
- **Departures from the paper:** fewer markets; carry taken from two listed
  contracts with no interpolated spot price; bond carry taken from futures, not
  yield curves; positions scaled by volatility inside each class; class scaling
  uses past data only, where the paper used full-sample volatility.
- The sample ends before 2026-09-01. It uses none of the project's protected
  validation or holdout periods.

## 11. Authority

This document grants none. It does not authorize a return calculation, a
QuantConnect job, a data purchase, an order, or paper or live trading.

## Sources

- [S1] R. Koijen, T. Moskowitz, L. Pedersen, E. Vrugt, "Carry", Journal of
  Financial Economics 127(2), 2018. Accepted manuscript read 2026-12-31:
  https://research-api.cbs.dk/ws/files/57294842/lasse_heje_pedersen_et_al_carry_acceptedmanuscript.pdf
  (sample dates, section 3.1; weights, equation 19; Sharpe ratios, Table 2;
  costs, Table 9).
- [S2] FirstRate Data futures readme, stored beside the archive.
- [S3] Exchange notices for contract dates and ticks: listed in section 3.2 of the
  lane record, as found by the independent review. Added here:
  [N6 tick](https://www.cmegroup.com/notices/clearing/2021/07/Chadv21-233.html),
  [MP tick](https://www.cmegroup.com/tools-information/lookups/advisories/ser/SER-7114R.pdf),
  [Coffee C dates](https://www.ice.com/products/15/Coffee-C-Futures/specs),
  [Cotton No. 2 dates](https://www.ice.com/products/254/cotton-no-2-futures/specs).
  The four added here were read through search summaries.
