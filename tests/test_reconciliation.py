import pandas as pd
import pytest

from reconciliation import data_gen, matching, pipeline, register, validation


def _sys(rows):
    return pd.DataFrame(rows, columns=["txn_id", "account", "currency", "trade_date", "amount"])


A = _sys([
    ("T1", "ACC-1", "USD", "2026-01-05", 100.00),   # exact match
    ("T2", "ACC-1", "USD", "2026-01-05", 100.00),   # diff exactly 1.00 -> within tolerance
    ("T3", "ACC-1", "USD", "2026-01-05", 100.00),   # diff 1.01 -> amount break
    ("T4", "ACC-1", "USD", "2026-01-05", 100.00),   # date differs -> timing
    ("T5", "ACC-1", "USD", "2026-01-05", 100.00),   # account AND amount differ -> mapping (+ amount flag)
    ("T6", "ACC-1", "USD", "2026-01-05", 250.00),   # only in A
])
B = _sys([
    ("T1", "ACC-1", "USD", "2026-01-05", 100.00),
    ("T2", "ACC-1", "USD", "2026-01-05", 99.00),
    ("T3", "ACC-1", "USD", "2026-01-05", 98.99),
    ("T4", "ACC-1", "USD", "2026-01-06", 100.00),
    ("T5", "OLD-1", "USD", "2026-01-05", 150.00),
    ("J1", "ACC-1", "USD", "2026-01-05", 40.00),    # only in B
])


def test_classification_tolerance_boundary_and_precedence():
    r = matching.reconcile(A, B, tolerance=1.00).set_index("txn_id")
    assert r["status"].to_dict() == {
        "T1": "MATCHED", "T2": "MATCHED_WITHIN_TOL", "T3": "AMOUNT", "T4": "TIMING",
        "T5": "MAPPING", "T6": "MISSING_IN_B", "J1": "MISSING_IN_A"}
    assert r.loc["T5", "flag_amount"] == 1                    # co-occurring break is not hidden
    assert r.loc["T6", "diff"] == 250.00 and r.loc["J1", "diff"] == -40.00


def test_tie_out_passes_and_detects_lost_records():
    r = matching.reconcile(A, B)
    pipeline.tie_out(A, B, r)
    with pytest.raises(pipeline.TieOutError):
        pipeline.tie_out(A, B, r.iloc[:-1])                  # drop one record -> must fail


def test_duplicate_keys_are_rejected_before_matching():
    with pytest.raises(validation.InputControlError):
        validation.validate(pd.concat([A, A.iloc[[0]]]), "A")


def test_maker_checker_is_enforced():
    reg = register.build(matching.reconcile(A, B), detected_on="2026-01-07")
    audit = []
    bid = reg["break_id"].iloc[0]
    with pytest.raises(register.ControlViolation):
        register.resolve(reg, audit, bid, maker="asha", action="rebooked", evidence_ref="JRN-1",
                         checker="ASHA", approved=True)          # same person
    with pytest.raises(register.ControlViolation):
        register.resolve(reg, audit, bid, maker="asha", action="rebooked", evidence_ref=" ",
                         checker="ravi", approved=True)          # no evidence
    register.resolve(reg, audit, bid, maker="asha", action="rebooked", evidence_ref="JRN-1",
                     checker="ravi", approved=True)
    assert reg.loc[reg["break_id"] == bid, "state"].item() == "CLOSED" and len(audit) == 1


def test_end_to_end_known_answers(tmp_path):
    data_gen.write(tmp_path)
    s = pipeline.run(tmp_path, tmp_path / "out")
    assert (s["a_rows"], s["b_rows"], s["keys"]) == (50_000, 49_985, 50_025)
    assert {k: s["by_status"][k] for k in ["TIMING", "MAPPING", "MISSING_IN_B", "AMOUNT", "MISSING_IN_A",
                                           "MATCHED_WITHIN_TOL"]} == {
        "TIMING": 120, "MAPPING": 80, "MISSING_IN_B": 40, "AMOUNT": 35, "MISSING_IN_A": 25,
        "MATCHED_WITHIN_TOL": 300}
    assert s["breaks"] == 300 and s["net_diff"] == 118_201.88
