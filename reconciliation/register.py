"""Resolution register with an enforced maker-checker control and append-only audit trail."""
from datetime import datetime, timezone

import pandas as pd

from .matching import MATCHED


class ControlViolation(Exception):
    """A resolution was attempted that breaks the maker-checker rules."""


def build(recon: pd.DataFrame, detected_on: str) -> pd.DataFrame:
    breaks = recon[~recon["status"].isin(MATCHED)].copy()
    breaks["abs_diff"] = breaks["diff"].abs()
    breaks = breaks.sort_values(["status", "abs_diff"], ascending=[True, False])
    reg = breaks[["txn_id", "status", "root_cause", "owner", "a_amount", "b_amount", "diff"]].copy()
    reg.insert(0, "break_id", [f"BRK-{i:05d}" for i in range(1, len(reg) + 1)])
    reg["detected_on"] = detected_on
    for col in ["maker", "maker_action", "evidence_ref", "checker", "checker_decision", "closed_on"]:
        reg[col] = ""
    reg["state"] = "OPEN"
    return reg.reset_index(drop=True)


def resolve(register: pd.DataFrame, audit: list, break_id: str, *, maker: str, action: str,
            evidence_ref: str, checker: str, approved: bool) -> pd.DataFrame:
    """Close (or reject) one break. Rules enforced in code, not just written in the SOP:
    evidence is mandatory, and the checker must be a different person from the maker."""
    if not evidence_ref.strip():
        raise ControlViolation(f"{break_id}: evidence reference is required")
    if maker.strip().lower() == checker.strip().lower():
        raise ControlViolation(f"{break_id}: maker and checker must be different people")
    i = register.index[register["break_id"] == break_id]
    if len(i) != 1:
        raise KeyError(break_id)
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    register.loc[i, ["maker", "maker_action", "evidence_ref", "checker"]] = [maker, action, evidence_ref, checker]
    register.loc[i, "checker_decision"] = "APPROVED" if approved else "REJECTED"
    register.loc[i, "state"] = "CLOSED" if approved else "OPEN"
    register.loc[i, "closed_on"] = now if approved else ""
    audit.append({"timestamp": now, "break_id": break_id, "maker": maker, "action": action,
                  "evidence_ref": evidence_ref, "checker": checker,
                  "decision": "APPROVED" if approved else "REJECTED"})       # append-only history
    return register
