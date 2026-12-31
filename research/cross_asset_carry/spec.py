"""Fixed choices of plan CAC-1.1. Changing a value here changes the plan."""

from __future__ import annotations

from datetime import date

PLAN_VERSION = "CAC-1.1"
ARCHIVE_SHA256 = "85e9237822326f4b8e930d2d28de981b49b9b21395227af11d9c1432533c42f7"

MONTH_CODES = "FGHJKMNQUVXZ"
CLASSES = {
    "commodity": "CL B NG HO RB GC SI HG PL PA ZC ZS ZW KE ZL ZM KC SB CC CT OJ LE HE".split(),
    "bond": "ZT ZF ZN US UB FGBS FGBM FGBL FGBX G".split(),
    "currency": "E6 J1 B6 A6 AD E1 N6 MP SEK NOK".split(),
    "equity": "ES NQ RTY EW FESX FTUK NKD MME MFS".split(),
}
CLASS_OF = {root: name for name, roots in CLASSES.items() for root in roots}
ROOTS = tuple(CLASS_OF)

_ALL = MONTH_CODES
ELIGIBLE_MONTHS = {
    **{root: "HMUZ" for root in ROOTS},
    **dict.fromkeys(("CL", "B", "NG", "HO", "RB"), _ALL),
    **dict.fromkeys(("SI", "HG", "ZC", "ZW", "KE", "KC", "CC"), "HKNUZ"),
    **dict.fromkeys(("ZL", "ZM"), "FHKNZ"),
    "GC": "GJMQZ", "PL": "FJNV", "PA": "HMUZ", "ZS": "FHKNX", "SB": "HKNV",
    "CT": "HKNZ", "OJ": "FHKNUX", "LE": "GJMQVZ", "HE": "GJMNQVZ",
}
# The vendor joins the earlier ICE Russell contract to this root.
LISTED_FROM = {"RTY": date(2017, 7, 10)}

FIRST_HISTORY_MONTH = (2008, 1)
FIRST_DECISION = date(2010, 8, 18)
LAST_DECISION = date(2025, 7, 18)
DECISIONS = 180
DECISION_FROM_MONTH_END = 10

LAST_TRADE_BUFFER = 5
DEADLINE_BUFFER = 2
FAR_CANDIDATES = 2
FAR_MAX_MONTHS = 6

SIGNAL_MONTHS = 12
SIGNAL_MIN = 10
VOL_SESSIONS = 60
VOL_MIN = 50
CLASS_SESSIONS = 252
CLASS_MIN = 200
VOL_FLOOR = 0.001
LIST_MIN_VOLUME = 5_000
MIN_MARKETS = 4
MIN_CLASSES = 3
CLASS_VOL = 0.10
CLASS_GROSS_CAP = 50.0

BASIS_POINT = 0.0001
MIN_COST = 0.00015
THIN_LOTS = 500
THIN_MULTIPLE = 3.0
NO_VOLUME_MULTIPLE = 10.0
NO_VOLUME_MAX_SHARE = 0.005

_TICK = {
    **dict.fromkeys(("CL", "B", "CT", "ZL", "SB", "FGBL", "FGBM", "G"), 0.01),
    **dict.fromkeys(("HO", "RB", "B6"), 0.0001),
    **dict.fromkeys(("GC", "PL", "ZM", "RTY", "EW", "MME", "MFS"), 0.1),
    **dict.fromkeys(("SI", "FGBS"), 0.005),
    **dict.fromkeys(("ZC", "ZS", "ZW", "KE", "ES", "NQ"), 0.25),
    **dict.fromkeys(("KC", "OJ", "PA"), 0.05),
    **dict.fromkeys(("CC", "FESX"), 1.0),
    **dict.fromkeys(("LE", "HE"), 0.025),
    **dict.fromkeys(("US", "UB"), 1 / 32),
    **dict.fromkeys(("SEK", "NOK"), 0.00001),
    "NG": 0.001, "HG": 0.0005, "ZN": 1 / 64, "ZF": 1 / 128, "FGBX": 0.02,
    "FTUK": 0.5, "NKD": 5.0,
}
# root: (old tick, new tick, first trade date of the new tick)
TICK_CHANGES = {
    "MP": (0.000025, 0.00001, date(2014, 7, 14)),
    "J1": (0.000001, 0.0000005, date(2015, 6, 22)),
    "E6": (0.0001, 0.00005, date(2016, 1, 11)),
    "AD": (0.0001, 0.00005, date(2016, 7, 11)),
    "ZT": (1 / 128, 1 / 256, date(2019, 1, 14)),
    "A6": (0.0001, 0.00005, date(2020, 11, 23)),
    "N6": (0.0001, 0.00005, date(2021, 8, 16)),
    "E1": (0.0001, 0.00005, date(2022, 5, 2)),
}


def tick(root: str, on: date) -> float:
    """Outright tick in force for ``root`` on trade date ``on``."""
    if root in TICK_CHANGES:
        old, new, start = TICK_CHANGES[root]
        return new if on >= start else old
    return _TICK[root]


BOOTSTRAP_SEED = 20261231
BOOTSTRAP_DRAWS = 20_000
BOOTSTRAP_RESTART = 1 / 6
ALPHA = 0.0125
POST_SAMPLE_FROM = date(2012, 10, 1)
POST_SAMPLE_DECISIONS = 154
POST_SAMPLE_SHARPE = 0.30
STRESS_SHARPE = 0.40
STRESS_COST_MULTIPLE = 2.0
