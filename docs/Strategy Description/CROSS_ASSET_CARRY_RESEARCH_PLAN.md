# Cross-Asset Carry: Stage 1 futures test plan

**CAC-1.0 | Prepared 2026-12-31 by Claude**

**Status: DRAFT, NOT FROZEN, INDEPENDENTLY UNREVIEWED. No carry return has
been computed.** The rules below become binding only when the owner freezes
this exact file by SHA-256 (section 9). Until then nobody may compute a
strategy return, a signal/return correlation, or a class or market profit.

## 1. Decision summary

**Question.** After realistic costs, did a long-short portfolio that buys
high-carry futures and sells low-carry futures earn a reliably positive return
between August 2010 and August 2025?

| Item | Fixed choice |
|---|---|
| Signal | 12-month average of annualized futures carry |
| Markets | 40 futures: 21 commodity, 7 bond, 7 currency, 5 equity index |
| Trading | Monthly, one session after the decision |
| Portfolio | Rank-weighted long-short inside each class; equal risk across classes |
| Sample | 180 monthly decisions, 2010-08-18 through 2025-07-18 |
| Primary test | Mean monthly net return differs from zero, two-sided p <= 0.0125, and is positive |
| Looks | One. One specification, one run, one verdict |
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
nine, 5 equity markets instead of 13, and 7 currencies instead of 20. Published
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
continuous futures series.

**Known limits**

1. The archive has no contracts expiring in 2026. Signals therefore stop in
   mid-2025, and the sample cannot be extended without a new archive.
2. Prices look like exchange settlements: they usually change on zero-volume
   days. The vendor does not state this, so CAC-1 must confirm it on a sample.
3. This is a present-day vendor file, not a record of what was visible each
   day. Settlement prices are rarely revised, but this remains an assumption.
4. The far bond contract often has no open interest at the decision date.
   Its price is then an exchange calculation, not a traded price.
5. Contract expiry is inferred from the last bar in each file. Real calendars
   are published in advance, so this is not look-ahead in principle. CAC-1
   must check the inference against exchange calendars.
6. The vendor chose "most active" markets with hindsight. Markets that faded
   may be missing, which could flatter the result.

## 4. Fixed rules

### 4.1 Decision clock

- **Decision day D:** the 10th-last NYSE session of each calendar month.
- **Signal inputs:** closes on or before D only.
- **Trade day E:** the next NYSE session. All trades fill at that day's close.
- **Holding period:** from E to the next month's trade day.
- If a contract has no bar on D, use the previous session's bar. If neither
  exists, that market has no carry observation for the month.

The 10th-last session keeps trades ahead of most first-notice dates and avoids
month-end crowding.

### 4.2 Which contracts are used

**Eligible months.** Financial futures use March, June, September and December.
Commodities use the months below. Letters are standard futures month codes.

| Market | Months | Market | Months |
|---|---|---|---|
| CL, B, NG, HO, RB | all | ZC, ZW, KE | H K N U Z |
| GC | G J M Q Z | ZS | F H K N X |
| SI, HG | H K N U Z | ZL, ZM | F H K N Z |
| PL | F J N V | KC, CC | H K N U Z |
| LE | G J M Q V Z | SB | H K N V |
| HE | G J M N Q V Z | CT | H K N Z |

**Held contract.** The nearest eligible contract that meets all three:

1. its delivery month is later than the calendar month of the next decision
   (for cocoa, CC, at least two months later);
2. its last trading day is at least five sessions after the next trade day; and
3. it shows positive volume and open interest on the observation date.

*Why cocoa differs:* for expiries through December 2021, its first notice day
came ten business days before the delivery month [S3]. That is one session
before this plan exits. The stricter rule avoids it and leaves cocoa without a
signal in one month, July 2025. Notice dates for the other physically delivered
markets still need checking under stop condition D3.

**Far contract.** The next eligible contract after the held one, or the one
after that if the first has no price, and no more than six months later.
Commodity far contracts must have positive open interest.

### 4.3 Carry signal

For held price `N`, far price `F`, and `m` months between delivery months:

`carry = ln(N / F) x 12 / m`

Positive carry means the later contract is cheaper. The holder gains if the
curve does not move.

- **Signal:** the simple average of carry over the last 12 decisions, including
  the current one. At least 10 of the 12 must exist, including the current one.
- **Bonds only:** divide the signal by the market's volatility (section 4.4).
  Otherwise the ranking would mostly sort bonds by maturity. The paper
  adjusts bonds by duration for the same reason.

*Arithmetic example, invented numbers:* N = 80.00, F = 79.00, one month apart.
Carry = ln(80/79) x 12 = +15.1% a year.

### 4.4 Position sizes

1. **Volatility.** For each market, take the standard deviation of the last 60
   daily returns through D and multiply by sqrt(252). Each daily return uses
   the same contract on both days, so contract changes never create a return.
2. **Rank.** In each class rank signals from 1 (lowest) to n (highest), with
   ties given average ranks. Raw weight = rank - (n + 1) / 2.
3. **Scale by risk.** Divide each raw weight by the market's volatility.
4. **Scale the class.** Apply those weights to the class's last 252 sessions of
   returns and scale the class to 10% annual volatility. A market with fewer
   than 200 of those returns is excluded before ranking.
5. **Combine.** Give active classes equal weight.
6. **Cap.** Limit each class to 10 times capital in gross notional before the
   classes are averaged. Report every month in which the cap applies.

A class is active with at least four markets carrying a signal. The portfolio
needs at least three active classes; otherwise it holds nothing that month and
records zero return. Such months stay in the sample.

### 4.5 Returns and costs

- Return per market = weight x (exit close / entry close - 1), same contract.
- Returns are in excess of cash. No interest is added. Foreign contracts are
  measured in local currency; conversion of profits to dollars is ignored.
- **Cost per side = one tick / price + 1 basis point, minimum 1.5 basis points.**
- If the held contract traded fewer than 500 lots on D, triple the cost.
- Keeping the same contract is charged on the change from the drifted weight.
  Changing contract is charged as a full sale and a full purchase.
- Entry in the first month and exit in the last are both charged.

## 5. Markets

**Admission rule:** a signal in at least 95% of the 180 months, median
held-contract volume of at least 5,000 lots, and far-contract open interest in
at least 40% of months. These thresholds were chosen after seeing the coverage
data but without seeing any returns.

| Class | Admitted markets |
|---|---|
| Commodity (21) | CL B NG HO RB; GC SI HG PL; ZC ZS ZW KE ZL ZM; KC SB CC CT; LE HE |
| Bond (7) | ZT ZF ZN US; FGBS FGBM FGBL |
| Currency (7) | E6 J1 B6 A6 AD E1 MP |
| Equity index (5) | ES NQ RTY FESX FTUK |

**Excluded by the rule:** UB, FGBX, gilts (G), OJ, PA, EW, NKD, MME, MFS, N6,
NOK, SEK.

**Excluded by judgment, before any return:** YM duplicates ES. FDAX tracks a
total-return index, so its curve contains no dividend and is not comparable.
Feeder cattle (GF) was dropped at an early coverage check of a rejected
12-month-spread rule and was not re-tested. CAC-1 must not add it back.

**Weak spots to keep in view**

- Equity has five markets and three are American. It drops below four usable
  signals in 2 of 180 months.
- Bonds are really two curves, US and German.
- The clock sometimes forces a quarterly contract before trading has moved into
  it. Volume is under 500 lots in 21-32% of months for A6, AD, B6, E1, MP, FTUK
  and RTY. The triple cost exists for this reason.

**Tick sizes to use,** to be confirmed against exchange specifications in CAC-1:

| Markets | Tick |
|---|---|
| CL, B, CT, ZL, SB, FGBL, FGBM | 0.01 |
| HO, RB, B6 | 0.0001 |
| NG | 0.001 |
| GC, PL, ZM, RTY | 0.1 |
| SI, FGBS | 0.005 |
| HG | 0.0005 |
| ZC, ZS, ZW, KE, ES, NQ | 0.25 |
| KC | 0.05 |
| CC, FESX | 1 |
| LE, HE | 0.025 |
| US | 1/32 |
| ZN | 1/64 |
| ZF | 1/128 |
| ZT | 1/256 |
| FTUK | 0.5 |
| E6, A6, AD, E1 | 0.00005 |
| J1 | 0.0000005 |
| MP | 0.00001 |

The NQ and SI values come from general contract knowledge because the data-based
estimate looked wrong. The others match the spacing of prices in the archive.

## 6. The test

**Primary measure.** The mean of the 180 monthly net portfolio returns.

**Method.** Stationary bootstrap of the monthly returns, mean block length six
months, 20,000 draws, seed 20261231, recentered on zero, two-sided.

**Significance level: 0.0125.** This matches the maximum given to each existing
lane. Those four slots already use the project's full 0.05 budget, so **this
lane has no allocation today.** The owner must grant one (section 9).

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
| G2 After the paper | Net Sharpe of at least 0.30 over the 154 decisions from October 2012 onward |
| G3 Cost stress | Net Sharpe of at least 0.40 with every cost doubled |
| G4 Not one class | Net mean above zero after removing each class in turn, all four times |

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
| D2 | An independent rebuild does not give 180 decisions, the 40 markets, and matching contract choices |
| D3 | Exchange calendars show a held contract past its last trading day, or past first notice, before its exit |
| D4 | Any held contract lacks a close on its entry or exit day |
| D5 | Removing all data after D changes any signal, contract or weight for D |
| D6 | Synthetic tests fail: known curves must give known signs, ranks, weights, costs and profit |
| D7 | Prices are not settlements or closes from the stated day |
| D8 | The owner decisions in section 9 are missing, or the frozen file's hash differs |

If fixing D2, D3, D4 or D7 needs a **rule** change, that is allowed only before
any return exists. It produces version CAC-1.1 and a new freeze.

### After the run: one verdict

| Verdict | Condition | Consequence |
|---|---|---|
| **PASS** | G1 to G4 all met | Stage 2 design may be proposed |
| **FAIL** | G1 not met, for any reason, including "positive but not significant" | Lane closes |
| **FAIL, FRAGILE** | G1 met but G2, G3 or G4 missed | Lane closes; the failed gate is recorded |
| **INVALID** | A verified data or software defect affects the result | See below |

### What may not happen after a FAIL

No new lookback, class, market list, weighting, volatility rule, start date, cost
assumption or trend filter on this data. Reopening needs a new owner decision, a
new preregistration, and data not used here.

### If a defect is found after the result is known

1. Write up the defect and its fix before rerunning. An independent reviewer
   must confirm that it is a real error against this plan, not a preference.
2. The rerun counts as a second look. Both results stay on record.
3. A rerun that changes FAIL to PASS is **provisional**. It needs confirmation on
   data after July 2025 before Stage 2.

A crash that shows no return may be fixed and rerun without this process. It is
still logged.

## 8. Milestones

| Step | Work | Finished when |
|---|---|---|
| CAC-0 | Review and freeze this plan | Independent review closed; owner decisions recorded; hash recorded |
| CAC-1 | Build the data loader, contract picker, signal and accounting code on synthetic data; audit the real data without returns | D1 to D7 pass, with a second independent implementation of contracts and signals |
| CAC-2 | One run and one analysis | Verdict recorded, whatever it is |
| CAC-3 | Only after PASS: write a separate plan for the ETF version | A new preregistration, not a trade |

**Return lock.** Until CAC-2 is authorized, code may calculate daily returns only
to measure volatility. It must not multiply weights by later returns on real
data. Accounting code is tested on synthetic prices only.

**CAC-3 would have to answer:** does a long-only, unlevered ETF portfolio using
this signal beat a static mix of the same ETFs at equal risk, after costs and
tax? A Stage 1 pass does not answer that question.

## 9. Owner decisions needed before freezing

1. **Error budget.** Give this lane its own 0.0125, or set another value. A
   fifth slot raises the project-wide error limit from 0.05 to 0.0625 unless
   another slot is reduced.
2. **Research exception.** `docs/operations/MANDATE.md` permits only long
   equities and ETFs, and it shelved a long-short cross-asset trend sleeve.
   Confirm that a simulated futures test is allowed as research. Trading
   permissions do not change.
3. **Schedule.** `docs/ACTION_PLAN_2026-08-20.md` decides what is worked on
   next. It does not list this lane.
4. **Review.** Confirm that the same Codex and Claude same-branch review cycle
   used by the other lanes applies here.

## 10. Earlier exposure and selection

- This idea was chosen on 2026-12-31 after two others were set aside:
  last-half-hour index momentum, and buying before earnings announcements.
  All three were screened without calculating strategy returns.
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
- [S3] ICE Cocoa futures specification, https://www.ice.com/products/7, seen
  through a search summary on 2026-12-31. CAC-1 must confirm it at the source.
