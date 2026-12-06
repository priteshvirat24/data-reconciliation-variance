"""End-to-end reconciliation: validate -> match -> classify -> tie-out -> report."""
import time
from pathlib import Path

import pandas as pd

from . import matching, register, reporting, validation


class TieOutError(Exception):
    """The reconciliation itself lost or duplicated records."""


def tie_out(a: pd.DataFrame, b: pd.DataFrame, recon: pd.DataFrame) -> None:
    """Reconcile the reconciliation: every record appears exactly once and differences add up."""
    if len(recon) != len(set(a["txn_id"]) | set(b["txn_id"])):
        raise TieOutError("Key universe size is wrong")
    if recon["a_amount"].notna().sum() != len(a) or recon["b_amount"].notna().sum() != len(b):
        raise TieOutError("A record from A or B was lost or duplicated in the join")
    if round(recon["diff"].sum(), 2) != round(a["amount"].sum() - b["amount"].sum(), 2):
        raise TieOutError("Sum of individual differences does not equal the difference in control totals")


def run(data_dir: Path, out_dir: Path, tolerance: float = 1.00, run_date: str = "2026-02-02") -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()

    a = pd.read_csv(data_dir / "system_a_trades.csv", dtype={"txn_id": str, "account": str})
    b = pd.read_csv(data_dir / "system_b_ledger.csv", dtype={"txn_id": str, "account": str})
    controls = pd.concat([validation.validate(a, "A (trading)"), validation.validate(b, "B (ledger)")])
    totals = validation.control_totals(a, b)

    recon = matching.reconcile(a, b, tolerance)
    tie_out(a, b, recon)
    summary = matching.summary(recon)
    reg = register.build(recon, detected_on=run_date)
    elapsed = time.perf_counter() - t0

    recon.to_csv(out_dir / "recon_full.csv", index=False)
    reg.to_csv(out_dir / "exception_report.csv", index=False)
    summary.to_csv(out_dir / "summary.csv", index=False)
    totals.to_csv(out_dir / "control_totals.csv", index=False)
    controls.to_csv(out_dir / "input_controls.csv", index=False)
    (out_dir / "commentary.md").write_text(reporting.commentary(summary, totals, reg, tolerance))
    reporting.charts(summary, totals, out_dir / "breaks_and_bridge.png")
    reporting.excel_workbook(out_dir / "reconciliation_review.xlsx", summary, totals, reg, controls)

    matched = recon["status"].isin(matching.MATCHED).sum()
    return {"a_rows": len(a), "b_rows": len(b), "keys": len(recon), "matched": int(matched),
            "breaks": len(reg), "net_diff": round(recon["diff"].sum(), 2), "seconds": round(elapsed, 2),
            "by_status": summary.set_index("status")["count"].to_dict()}
