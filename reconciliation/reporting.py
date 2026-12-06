"""Exception report, variance commentary, charts and the Excel review workbook."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

BREAK_ORDER = ["MISSING_IN_B", "MISSING_IN_A", "AMOUNT", "TIMING", "MAPPING"]
LABEL = {"MISSING_IN_B": "trades not posted to the ledger", "MISSING_IN_A": "ledger entries with no trade",
         "AMOUNT": "amount breaks", "TIMING": "timing breaks", "MAPPING": "mapping breaks"}


def commentary(summary: pd.DataFrame, totals: pd.DataFrame, breaks: pd.DataFrame, tolerance: float) -> str:
    s = summary.set_index("status")
    n_keys = int(s["count"].sum())
    matched = int(s.reindex(["MATCHED", "MATCHED_WITHIN_TOL"])["count"].fillna(0).sum())
    within = s.loc["MATCHED_WITHIN_TOL"] if "MATCHED_WITHIN_TOL" in s.index else None
    net = totals["total_amount"].iloc[0] - totals["total_amount"].iloc[1]
    lines = [
        "# Trade-to-Ledger Reconciliation - variance commentary", "",
        f"{n_keys:,} transaction IDs compared; **{matched:,} ({matched / n_keys:.1%}) matched**"
        + (f", including {int(within['count'])} within the ${tolerance:.2f} tolerance (gross ${within['gross_abs_diff']:,.2f})" if within is not None else "")
        + f". **{len(breaks)} open breaks.** System A exceeds System B by **${net:,.2f}**, explained as follows:", "",
    ]
    for status in BREAK_ORDER:
        if status not in s.index:
            continue
        r = s.loc[status]
        sub = breaks[breaks["status"] == status]
        top = sub.reindex(sub["diff"].abs().sort_values(ascending=False).index).iloc[0]
        owner = sub["owner"].iloc[0]
        if r["gross_abs_diff"] == 0:
            lines.append(f"- **{int(r['count'])} {LABEL[status]}, $0 net**: "
                         f"{sub['root_cause'].iloc[0].split(' - ')[1]}. Owner: {owner}.")
        else:
            lines.append(f"- **{r['net_diff']:+,.2f} net (gross {r['gross_abs_diff']:,.2f}): {int(r['count'])} "
                         f"{LABEL[status]}**. Owner: {owner}; largest item {top['txn_id']} "
                         f"({top['diff']:+,.2f}).")
    lines += ["", "Net differences hide offsetting items, so counts, net and gross are all reported. "
                  "All breaks are logged in the resolution register with an owner; closure requires evidence "
                  "and an independent checker."]
    return "\n".join(lines) + "\n"


def charts(summary: pd.DataFrame, totals: pd.DataFrame, path: Path) -> None:
    plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False})
    s = summary.set_index("status")
    brk = s.reindex([x for x in BREAK_ORDER if x in s.index]).sort_values("count", ascending=False)
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.2))
    ax = axes[0]
    ax.bar(brk.index, brk["count"], color="#4e79a7")
    for i, v in enumerate(brk["count"]):
        ax.text(i, v + 2, str(int(v)), ha="center")
    ax.set_title(f"Breaks by root cause (count) - {int(brk['count'].sum())} breaks", loc="left")
    ax.tick_params(axis="x", rotation=15)

    ax = axes[1]
    a_tot, b_tot = totals["total_amount"].iloc[0], totals["total_amount"].iloc[1]
    steps = [(k, -s.loc[k, "net_diff"]) for k in ["MISSING_IN_B", "MISSING_IN_A", "AMOUNT", "MATCHED_WITHIN_TOL"] if k in s.index]
    labels = ["System A total"] + [k for k, _ in steps] + ["System B total"]
    running, bottoms, heights = a_tot, [0], [a_tot]
    for _, v in steps:
        bottoms.append(min(running, running + v)); heights.append(abs(v)); running += v
    bottoms.append(0); heights.append(b_tot)
    colours = ["#4e79a7"] + ["#e15759" if v < 0 else "#59a14f" for _, v in steps] + ["#4e79a7"]
    ax.bar(range(len(labels)), [h / 1e6 for h in heights], bottom=[b / 1e6 for b in bottoms], color=colours)
    lo, hi = min(a_tot, b_tot) / 1e6, max(a_tot, b_tot) / 1e6
    pad = max(hi - lo, 0.01) * 0.6
    ax.set_ylim(lo - pad, hi + pad)
    ax.set_xticks(range(len(labels)), labels, rotation=20)
    for i, v in enumerate([a_tot] + [v for _, v in steps] + [b_tot]):
        txt = f"USD {v / 1e6:,.3f}m" if i in (0, len(labels) - 1) else f"{v:+,.2f}"
        ax.text(i, min((bottoms[i] + heights[i]) / 1e6, hi + pad * 0.85) + pad * 0.03, txt, ha="center", fontsize=8)
    ax.set_title("Variance bridge: System A total -> System B total (USD m)", loc="left")
    fig.tight_layout(); fig.savefig(path, dpi=140); plt.close(fig)


def excel_workbook(path: Path, summary: pd.DataFrame, totals: pd.DataFrame, register: pd.DataFrame,
                   controls: pd.DataFrame) -> None:
    """Review workbook for the checker: summary, control totals, exceptions and live Excel formulas."""
    with pd.ExcelWriter(path, engine="openpyxl") as xw:
        summary.to_excel(xw, sheet_name="Summary", index=False)
        totals.to_excel(xw, sheet_name="Control Totals", index=False)
        controls.to_excel(xw, sheet_name="Input Controls", index=False)
        register.to_excel(xw, sheet_name="Exceptions", index=False)
        n = len(register) + 1
        checks = pd.DataFrame({"check": ["Open breaks", "Timing breaks", "Missing in B (net)",
                                         "Amount breaks (gross)", "Largest absolute break"],
                               "formula": ["", "", "", "", ""]})
        checks.to_excel(xw, sheet_name="Checks", index=False)
        ws = xw.sheets["Checks"]                                  # live formulas the reviewer can audit
        from openpyxl.utils import get_column_letter
        col = {c: get_column_letter(register.columns.get_loc(c) + 1) for c in ["status", "diff", "state"]}
        st, df_, sa = (f"Exceptions!${col[c]}$2:${col[c]}${n}" for c in ["status", "diff", "state"])
        ws["B2"] = f'=COUNTIFS({sa},"OPEN")'
        ws["B3"] = f'=COUNTIFS({st},"TIMING")'
        ws["B4"] = f'=SUMIFS({df_},{st},"MISSING_IN_B")'
        ws["B5"] = f'=SUMPRODUCT(({st}="AMOUNT")*ABS({df_}))'
        ws["B6"] = f'=SUMPRODUCT(MAX(ABS({df_})))'
        for w in xw.sheets.values():
            for col in w.columns:
                w.column_dimensions[col[0].column_letter].width = max(12, min(45, max(len(str(c.value or "")) for c in col) + 2))
