"""Input controls: run BEFORE matching (garbage in, garbage out)."""
import pandas as pd

REQUIRED = ["txn_id", "account", "currency", "trade_date", "amount"]


class InputControlError(Exception):
    """An input file failed a blocking control; the reconciliation must not run."""


def validate(df: pd.DataFrame, system: str) -> pd.DataFrame:
    """Return a control log for one system; raise if any blocking control fails."""
    log = []

    def control(name, passed, detail):
        log.append({"system": system, "control": name, "status": "PASS" if passed else "FAIL", "detail": detail})

    missing_cols = [c for c in REQUIRED if c not in df.columns]
    control("Required columns present", not missing_cols, f"missing: {missing_cols or 'none'}")
    if missing_cols:
        raise InputControlError(f"{system}: missing columns {missing_cols}")
    control("No null keys", df["txn_id"].notna().all(), f"{int(df['txn_id'].isna().sum())} null")
    control("Unique keys", not df["txn_id"].duplicated().any(), f"{int(df['txn_id'].duplicated().sum())} duplicates")
    amounts = pd.to_numeric(df["amount"], errors="coerce")
    control("Numeric, non-null amounts", amounts.notna().all(), f"{int(amounts.isna().sum())} invalid")
    dates = pd.to_datetime(df["trade_date"], format="%Y-%m-%d", errors="coerce")
    control("Valid ISO dates", dates.notna().all(), f"{int(dates.isna().sum())} invalid")
    log_df = pd.DataFrame(log)
    if (log_df["status"] == "FAIL").any():
        raise InputControlError(f"{system} failed input controls:\n{log_df.to_string(index=False)}")
    return log_df


def control_totals(a: pd.DataFrame, b: pd.DataFrame) -> pd.DataFrame:
    """Row counts and amount totals captured before matching; used later to prove completeness."""
    return pd.DataFrame({
        "system": ["A (trading)", "B (ledger)"],
        "row_count": [len(a), len(b)],
        "total_amount": [round(a["amount"].sum(), 2), round(b["amount"].sum(), 2)],
    })
