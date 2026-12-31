"""Independent rebuild of CROSS_ASSET_CARRY_RESEARCH_PLAN sections 4.1-4.4 and 5.

Structural output only.  Weights are only ever applied to returns dated on or
before their own decision day (the 4.4 step 6 class scaling).

Written from the plan text alone, without sight of the other modules, and it
imports none of them. Keep it that way: ``compare`` relies on that (D2).

usage: python -m research.cross_asset_carry.crosscheck FUTURES_ZIP SPY_ZIP OUTPUT_FOLDER
"""
import collections
import io
import math
import multiprocessing as mp
import os
import re
import sys
import time
import zipfile

import numpy as np
import pandas as pd

GROSS_CAP = 50.0

CLASSES = {
    "commodity": "CL B NG HO RB GC SI HG PL PA ZC ZS ZW KE ZL ZM KC SB CC CT OJ LE HE".split(),
    "bond": "ZT ZF ZN US UB FGBS FGBM FGBL FGBX G".split(),
    "currency": "E6 J1 B6 A6 AD E1 N6 MP SEK NOK".split(),
    "equity": "ES NQ RTY EW FESX FTUK NKD MME MFS".split(),
}
ROOTS = [r for v in CLASSES.values() for r in v]
CLASS_OF = {r: c for c, v in CLASSES.items() for r in v}

LETTERS = "FGHJKMNQUVXZ"
MONTHS = {}
for names, letters in [
    ("CL B NG HO RB", LETTERS), ("GC", "GJMQZ"), ("SI HG", "HKNUZ"), ("PL", "FJNV"),
    ("PA", "HMUZ"), ("LE", "GJMQVZ"), ("HE", "GJMNQVZ"), ("ZC ZW KE", "HKNUZ"),
    ("ZS", "FHKNX"), ("ZL ZM", "FHKNZ"), ("KC CC", "HKNUZ"), ("SB", "HKNV"),
    ("CT", "HKNZ"), ("OJ", "FHKNUX"),
]:
    for name in names.split():
        MONTHS[name] = letters
for name in ROOTS:
    MONTHS.setdefault(name, "HMUZ")

FIRST_DECISION = pd.Timestamp("2008-01-01")
FIRST_WEIGHT = pd.Timestamp("2010-08-18")
LAST_DECISION = pd.Timestamp("2025-07-18")
RTY_START = np.datetime64("2017-07-10")


# ---------------------------------------------------------------- calendars
def nyse_sessions(spy_zip):
    with zipfile.ZipFile(spy_zip) as z:
        name = [n for n in z.namelist() if n.split("/")[-1].startswith("SPY_")][0]
        frame = pd.read_csv(io.BytesIO(z.read(name)), header=None, usecols=[0])
    return pd.DatetimeIndex(pd.to_datetime(frame[0])).normalize().unique().sort_values()


def decision_table(sessions):
    """D = 10th-last session of the month, E = next session, X = next decision's E."""
    pos = pd.Series(np.arange(len(sessions)), index=sessions)
    last_month = sessions[-1].to_period("M")
    d = [int(g.iloc[-10]) for m, g in pos.groupby(sessions.to_period("M"))
         if len(g) >= 10 and m != last_month]
    rows = [(d[i], d[i] + 1, d[i + 1] + 1, d[i + 1]) for i in range(len(d) - 1)]
    return [r for r in rows if FIRST_DECISION <= sessions[r[0]] <= LAST_DECISION]


class RootCalendar:
    """Weekdays on which any contract of the root has a bar; plain weekdays outside
    the archive span (needed to date contracts listed before the first bar)."""

    def __init__(self, bar_days):
        days = pd.DatetimeIndex(np.unique(bar_days))
        days = days[days.dayofweek < 5]
        self.archive_end = days[-1]
        tail = pd.bdate_range(days[-1] + pd.Timedelta(days=1), "2027-12-31")
        head = pd.bdate_range("2006-01-02", days[0] - pd.Timedelta(days=1))
        self.days = head.append(days).append(tail)

    def month(self, year, month):
        year, month = year + (month - 1) // 12, (month - 1) % 12 + 1
        a = pd.Timestamp(year, month, 1)
        return self.days[(self.days >= a) & (self.days < a + pd.offsets.MonthBegin(1))]

    def before(self, date, n=1):
        """n-th root session strictly before date."""
        i = self.days.searchsorted(pd.Timestamp(date)) - n
        return self.days[i] if i >= 0 else pd.NaT

    def on_or_before(self, date):
        i = self.days.searchsorted(pd.Timestamp(date), side="right") - 1
        return self.days[i] if i >= 0 else pd.NaT

    def on_or_after(self, date):
        return self.days[self.days.searchsorted(pd.Timestamp(date))]

    def count_after(self, x, date):
        """Root sessions in (x, date]."""
        return (self.days.searchsorted(pd.Timestamp(date), side="right")
                - self.days.searchsorted(pd.Timestamp(x), side="right"))


def nth_weekday(year, month, weekday, n):
    first = pd.Timestamp(year, month, 1)
    return first + pd.Timedelta(days=(weekday - first.dayofweek) % 7 + 7 * (n - 1))


# ------------------------------------------------- exchange date rules (4.2)
def last_trading_day(root, y, m, cal):
    first = pd.Timestamp(y, m, 1)
    prior = first - pd.offsets.MonthBegin(1)
    this = cal.month(y, m)
    if root == "CL":      # 3 bd before the 25th of the prior month; 4 if the 25th is not a bd
        d25 = prior + pd.Timedelta(days=24)
        return cal.before(d25, 3 if d25 in cal.days else 4)
    if root == "B":
        if (y, m) >= (2016, 3):   # last bd of second month before; not the bd before New Year
            end = prior
            last = cal.before(end)
            return cal.before(last) if end.month == 1 else last
        return cal.before(cal.on_or_before(first - pd.Timedelta(days=15)))
    if root == "NG":
        return cal.before(first, 3)
    if root in ("HO", "RB", "SB"):
        return cal.before(first)
    if root in ("GC", "SI", "HG", "PL", "PA"):
        return this[-3]
    if root in ("ZC", "ZS", "ZW", "KE", "ZL", "ZM"):
        return cal.before(pd.Timestamp(y, m, 15))
    if root == "KC":
        return this[-9]           # 8 bd before the last bd
    if root == "CC":
        return this[-12]          # 11 bd before the last bd
    if root == "CT":
        return this[-17]
    if root == "OJ":
        return this[-15]          # 14 bd before the last bd
    if root in ("LE", "ZT", "ZF"):
        return this[-1]
    if root == "HE":
        return this[9]
    if root in ("ZN", "US", "UB"):
        return this[-8]           # 7th bd before the last bd
    if root in ("FGBS", "FGBM", "FGBL", "FGBX"):
        return cal.before(cal.on_or_after(pd.Timestamp(y, m, 10)), 2)
    if root == "G":
        return this[-3]
    if root in ("E6", "J1", "B6", "A6", "E1", "N6", "MP", "SEK", "NOK"):
        return cal.before(nth_weekday(y, m, 2, 3), 2)
    if root == "AD":
        return cal.before(nth_weekday(y, m, 2, 3), 1)
    if root == "NKD":
        return cal.before(nth_weekday(y, m, 4, 2))
    return cal.on_or_before(nth_weekday(y, m, 4, 3))   # equity index: third Friday


def delivery_deadline(root, y, m, cal):
    first_bd = cal.on_or_after(pd.Timestamp(y, m, 1))
    if root == "KC":
        return cal.before(first_bd, 7)
    if root == "CC":
        return cal.before(first_bd, 5 if (y, m) >= (2022, 3) else 10)
    if root == "CT":
        return cal.before(first_bd, 5)
    if root in ("ZC ZS ZW KE ZL ZM ZT ZF ZN US UB GC SI HG PL PA LE").split():
        return cal.before(first_bd, 2)
    return None


# ------------------------------------------------------------- contract data
def load_root(futures_zip, root):
    pattern = re.compile(rf"{root}_([{LETTERS}])(\d\d)_1day\.txt")
    out, no_oi = {}, 0
    with zipfile.ZipFile(futures_zip) as z:
        for name in z.namelist():
            hit = pattern.fullmatch(name.split("/")[-1])
            if not hit:
                continue
            f = pd.read_csv(io.BytesIO(z.read(name)), header=None)
            no_oi += f.shape[1] < 7
            day = pd.to_datetime(f[0]).to_numpy().astype("datetime64[D]")
            order = np.argsort(day, kind="stable")
            oi = f[6].fillna(0).to_numpy(float) if f.shape[1] >= 7 else np.zeros(len(f))
            out[2000 + int(hit[2]), LETTERS.index(hit[1]) + 1] = dict(
                day=day[order], close=f[4].to_numpy(float)[order],
                volume=f[5].fillna(0).to_numpy(float)[order], oi=oi[order])
    return out, no_oi


def valid(x):
    return bool(np.isfinite(x) and x > 0)


def close_on(c, day):
    i = np.searchsorted(c["day"], day)
    if i < len(c["day"]) and c["day"][i] == day and valid(c["close"][i]):
        return float(c["close"][i])
    return math.nan


def activity(c, d, oldest):
    """(volume, open interest) of the last bar before d, not older than `oldest`."""
    i = np.searchsorted(c["day"], d) - 1
    if i < 0 or c["day"][i] < oldest:
        return 0.0, 0.0
    return float(c["volume"][i]), float(c["oi"][i])


def code(root, ym):
    return f"{root}{LETTERS[ym[1] - 1]}{ym[0] % 100:02d}"


def work(args):
    futures_zip, root, sessions, table = args
    contracts, no_oi = load_root(futures_zip, root)
    cal = RootCalendar(np.concatenate([c["day"] for c in contracts.values()]))
    s = sessions.to_numpy().astype("datetime64[D]")
    letters = MONTHS[root]
    ts = pd.Timestamp

    # Rule check: every expired contract in an eligible month.
    diffs, checked = [], 0
    for ym, c in sorted(contracts.items()):
        rule = last_trading_day(root, *ym, cal) if LETTERS[ym[1] - 1] in letters else pd.NaT
        if pd.isna(rule) or rule > cal.archive_end:
            continue
        checked += 1
        last = ts(c["day"][-1])
        if last != rule:
            gap = cal.count_after(rule, last) if last > rule else -cal.count_after(last, rule)
            diffs.append((code(root, ym), rule.date().isoformat(), last.date().isoformat(), int(gap)))
    if root == "RTY":             # only the CME contract
        for c in contracts.values():
            keep = c["day"] >= RTY_START
            for k in c:
                c[k] = c[k][keep]

    dates = {}
    def rule_dates(ym):
        if ym not in dates:
            dates[ym] = last_trading_day(root, *ym, cal), delivery_deadline(root, *ym, cal)
        return dates[ym]

    picks = []
    returns, present = np.zeros(len(s)), np.zeros(len(s), bool)
    for d, e, x, next_d in table:
        month = sessions[next_d].year * 12 + sessions[next_d].month - 1
        chain = [((k // 12), k % 12 + 1) for k in range(month + 1, month + 40)
                 if LETTERS[k % 12] in letters]
        # Nearest eligible month by the date rules alone; never moves further out.
        held = None
        for i, ym in enumerate(chain):
            ltd, deadline = rule_dates(ym)
            if cal.count_after(sessions[x], ltd) >= 5 and (
                    deadline is None or cal.count_after(sessions[x], deadline) >= 2):
                held = i
                break
        c = contracts.get(chain[held])
        if c is None:
            held = None
        else:
            volume, oi = activity(c, s[d], s[d - 2])
            if not (volume > 0 and oi > 0 and (valid(close_on(c, s[d]))
                                               or valid(close_on(c, s[d - 1])))):
                held = None
        row = dict(decision=sessions[d], root=root, held="", far="", price_date="",
                   carry=math.nan, activity_volume=0.0)
        if held is not None:
            ym = chain[held]
            row.update(held=code(root, ym), activity_volume=volume)
            for p in (d, d - 1):
                near = close_on(c, s[p])
                if not valid(near):
                    continue
                for far in chain[held + 1:held + 3]:
                    gap = (far[0] - ym[0]) * 12 + far[1] - ym[1]
                    f = contracts.get(far)
                    if gap > 6 or f is None:
                        continue
                    if CLASS_OF[root] == "commodity" and not activity(f, s[d], s[d - 2])[1] > 0:
                        continue
                    price = close_on(f, s[p])
                    if valid(price):
                        row.update(far=code(root, far), price_date=str(s[p]),
                                   carry=math.log(near / price) * 12 / gap)
                        break
                if row["far"]:
                    break
            # Return history of sessions (E, X], from this contract only; a missing
            # session carries the last valid close (zero return).
            if s[x] <= s[table[-1][0]]:
                hi = x
            else:
                hi = table[-1][0]          # nothing after the final decision day is needed
            i = np.searchsorted(c["day"], s[e], side="right") - 1
            while i >= 0 and not valid(c["close"][i]):
                i -= 1
            last = float(c["close"][i]) if i >= 0 else math.nan
            for t in range(e + 1, hi + 1):
                now = close_on(c, s[t])
                if valid(now):
                    if valid(last):
                        returns[t], present[t] = now / last - 1, True
                    last = now
        picks.append(row)
    return dict(root=root, checked=checked, diffs=diffs, no_oi=no_oi, picks=picks,
                returns=returns, present=present)


# ------------------------------------------------------ signal and weights
def build(results, sessions, table):
    n = len(table)
    first_hist = table[0][1] + 1             # first session after the first E
    signal, vol, listed, eligible = {}, {}, {}, {}
    for r in results:
        root = r["root"]
        carry = np.array([p["carry"] for p in r["picks"]])
        volume = np.array([p["activity_volume"] for p in r["picks"]])
        listed[root], signal[root] = np.zeros(n, bool), np.full(n, math.nan)
        vol[root], eligible[root] = np.full(n, math.nan), np.zeros(n, bool)
        for j, (d, *_) in enumerate(table):
            if j >= 11:
                listed[root][j] = np.median(volume[j - 11:j + 1]) >= 5000
            window = carry[max(0, j - 11):j + 1]
            have = window[np.isfinite(window)]
            if d - 59 >= first_hist and r["present"][d - 59:d + 1].sum() >= 50:
                vol[root][j] = np.std(r["returns"][d - 59:d + 1], ddof=1) * math.sqrt(252)
            if np.isfinite(carry[j]) and len(have) >= 10:
                value = math.fsum(have) / len(have)
                if CLASS_OF[root] == "bond":
                    value = value / vol[root][j] if vol[root][j] > 0 else math.nan
                signal[root][j] = value
            count = r["present"][max(first_hist, d - 251):d + 1].sum()
            eligible[root][j] = (listed[root][j] and np.isfinite(signal[root][j])
                                 and vol[root][j] >= 0.001 and count >= 200)

    trailing = {r["root"]: r["returns"] for r in results}
    rows = []
    for j, (d, *_) in enumerate(table):
        if sessions[d] < FIRST_WEIGHT:
            continue
        weight, active, capped = {}, {}, {}
        for cls, members in CLASSES.items():
            active[cls] = capped[cls] = False
            names = [m for m in members if eligible[m][j]]
            if len(names) < 4:
                continue
            sig = pd.Series([signal[m][j] for m in names])
            if sig.nunique() == 1:
                continue
            score = sig.rank(method="average").to_numpy() - (len(names) + 1) / 2
            raw = score / np.array([vol[m][j] for m in names])
            history = np.column_stack([trailing[m][d - 251:d + 1] for m in names]) @ raw
            sd = np.std(history, ddof=1)
            if not (np.isfinite(sd) and sd > 0):
                continue
            w = raw * (0.10 / (sd * math.sqrt(252)))
            gross = np.abs(w).sum()
            if gross > GROSS_CAP:
                w, capped[cls] = w * (GROSS_CAP / gross), True
            active[cls] = True
            weight.update(zip(names, w))
        k = sum(active.values())
        for root in ROOTS:
            cls = CLASS_OF[root]
            rows.append(dict(decision=sessions[d], root=root, signal=signal[root][j],
                             vol=vol[root][j], eligible=int(eligible[root][j]),
                             class_active=int(active[cls]), capped=int(capped[cls]),
                             weight=weight.get(root, 0.0) / k if k >= 3 else 0.0))
    return rows, listed


def main():
    start = time.time()
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    futures_zip, spy_zip, out_folder = sys.argv[1:]
    sessions = nyse_sessions(spy_zip)
    table = decision_table(sessions)
    print("decisions", len(table), sessions[table[0][0]].date(), sessions[table[-1][0]].date(),
          "final X", sessions[table[-1][2]].date())
    with mp.Pool(4) as pool:
        results = pool.map(work, [(futures_zip, r, sessions, table) for r in ROOTS], chunksize=1)

    print("last-trading-day check: root checked disagreements {bar minus rule, in root sessions: count}")
    for r in results:
        gaps = dict(sorted(collections.Counter(g for *_, g in r["diffs"]).items()))
        print(r["root"], r["checked"], len(r["diffs"]), gaps, "files without OI:", r["no_oi"],
              r["diffs"][:5])

    weights, listed = build(results, sessions, table)
    picks = pd.DataFrame([dict(p, listed=int(listed[r["root"]][j]))
                          for r in results for j, p in enumerate(r["picks"])])
    weights = pd.DataFrame(weights)
    order = {r: i for i, r in enumerate(ROOTS)}
    for frame, name in ((picks, "picks.csv"), (weights, "weights.csv")):
        frame = frame.sort_values(["decision", "root"],
                                  key=lambda c: c.map(order) if c.name == "root" else c)
        frame["decision"] = frame["decision"].dt.strftime("%Y-%m-%d")
        frame.to_csv(os.path.join(out_folder, name), index=False, float_format="%.17g")
    print("picks rows", len(picks), "held", int((picks.held != "").sum()),
          "carry", int(picks.carry.notna().sum()),
          "priced on session before D", int(((picks.price_date != "") & (picks.price_date
          != picks.decision.dt.strftime("%Y-%m-%d"))).sum()), "listed", int(picks.listed.sum()))
    print("weights rows", len(weights), "decisions", weights.decision.nunique(),
          "eligible", int(weights.eligible.sum()), "nonzero", int((weights.weight != 0).sum()))
    by = weights.assign(cls=weights.root.map(CLASS_OF)).groupby(["decision", "cls"])[
        ["class_active", "capped"]].max().groupby("cls").sum()
    print("decisions active / capped by class:", by.to_dict())
    print("seconds", round(time.time() - start, 1))


if __name__ == "__main__":
    main()
