"""Run the SQL match and attach root causes and owners."""
import sqlite3
from pathlib import Path

import pandas as pd

SQL = Path(__file__).resolve().parents[1] / "sql" / "reconcile.sql"

ROOT_CAUSE = {
    "TIMING":       ("Timing - booked on a different day/period", "Ops - Trade Support"),
    "MAPPING":      ("Mapping - static data / account code mismatch", "Reference Data"),
    "MISSING_IN_A": ("Missing record - in ledger, not in trading system", "Finance - GL team"),
    "MISSING_IN_B": ("Missing record - trade not posted to ledger", "Ops - Settlements"),
    "AMOUNT":       ("Amount break - value differs beyond tolerance", "Product Control"),
}
MATCHED = {"MATCHED", "MATCHED_WITHIN_TOL"}


def reconcile(a: pd.DataFrame, b: pd.DataFrame, tolerance: float = 1.00) -> pd.DataFrame:
    with sqlite3.connect(":memory:") as con:
        a.to_sql("a", con, index=False)
        b.to_sql("b", con, index=False)
        con.execute("CREATE INDEX ia ON a(txn_id)")          # makes the 50k-row joins near-instant
        con.execute("CREATE INDEX ib ON b(txn_id)")
        recon = pd.read_sql(SQL.read_text(), con, params={"tol": tolerance})
    recon["root_cause"] = recon["status"].map(lambda s: ROOT_CAUSE.get(s, ("", ""))[0])
    recon["owner"] = recon["status"].map(lambda s: ROOT_CAUSE.get(s, ("", ""))[1])
    return recon


def summary(recon: pd.DataFrame) -> pd.DataFrame:
    """Counts, NET and GROSS difference per status: net alone can hide offsetting breaks."""
    return (recon.groupby("status")
                 .agg(count=("txn_id", "size"), net_diff=("diff", "sum"),
                      gross_abs_diff=("diff", lambda s: s.abs().sum()))
                 .round(2).reset_index())
