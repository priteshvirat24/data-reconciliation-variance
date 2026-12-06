"""Generate two synthetic source systems with known, injected breaks.

System A = trading system (front office), System B = general ledger (back office).
Because every break is injected deliberately, the reconciliation can be tested against
known answers: 120 timing, 80 mapping, 35 amount, 300 rounding (within tolerance),
40 missing in B and 25 missing in A.
"""
from pathlib import Path

import numpy as np
import pandas as pd

N_TRADES = 50_000


def generate(seed: int = 7, n: int = N_TRADES) -> tuple[pd.DataFrame, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    accounts = ["ACC-1001", "ACC-1002", "ACC-2001", "ACC-2002", "ACC-3001"]
    dates = list(pd.bdate_range("2026-01-01", "2026-01-30").strftime("%Y-%m-%d"))
    sys_a = pd.DataFrame({
        "txn_id":     [f"T{100000 + i}" for i in range(n)],
        "account":    rng.choice(accounts, n),
        "currency":   rng.choice(["USD", "EUR", "GBP", "INR"], n, p=[0.55, 0.2, 0.15, 0.1]),
        "trade_date": rng.choice(dates, n),
        # base-currency (USD-equivalent) value so totals across currencies are comparable
        "amount":     np.round(rng.lognormal(mean=8, sigma=1.2, size=n), 2),
    })

    sys_b = sys_a.copy()
    idx = rng.permutation(n)
    i_timing, i_mapping, i_amount = idx[0:120], idx[120:200], idx[200:235]
    i_rounding, i_miss_b = idx[235:535], idx[535:575]

    next_day = dict(zip(dates[:-1], dates[1:]))
    next_day[dates[-1]] = "2026-02-02"
    sys_b.loc[i_timing, "trade_date"] = sys_b.loc[i_timing, "trade_date"].map(next_day)       # booked a day late
    sys_b.loc[i_mapping, "account"] = sys_b.loc[i_mapping, "account"].str.replace("ACC-", "OLD-")  # legacy code
    sys_b.loc[i_amount, "amount"] = (sys_b.loc[i_amount, "amount"] *
                                     rng.choice([0.9, 1.1, 1.05], len(i_amount))).round(2)       # wrong value
    sys_b.loc[i_rounding, "amount"] = (sys_b.loc[i_rounding, "amount"] +
                                       rng.choice([-0.01, 0.01, 0.02, -0.02], len(i_rounding))).round(2)
    sys_b = sys_b.drop(index=i_miss_b)                                                        # never posted

    manual = pd.DataFrame({                                                                   # journals with no trade
        "txn_id": [f"J{900000 + i}" for i in range(25)],
        "account": rng.choice(accounts, 25), "currency": "USD",
        "trade_date": rng.choice(dates, 25),
        "amount": np.round(rng.uniform(100, 5000, 25), 2),
    })
    sys_b = pd.concat([sys_b, manual], ignore_index=True)
    return sys_a, sys_b


def write(data_dir: Path, seed: int = 7) -> None:
    data_dir.mkdir(parents=True, exist_ok=True)
    a, b = generate(seed)
    a.to_csv(data_dir / "system_a_trades.csv", index=False)
    b.to_csv(data_dir / "system_b_ledger.csv", index=False)
