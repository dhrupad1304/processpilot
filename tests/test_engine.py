import pytest

from app.engine import decide, load_process

GOOD = {"already_refunded": False, "final_sale": False, "reason": "damaged", "confidence": 0.9,
        "days_since_delivery": 5, "amount_inr": 1000, "refunds_last_90_days": 0}


@pytest.mark.parametrize("change, rule, outcome", [
    ({}, "R0", "auto_approve"),
    ({"already_refunded": True}, "R1", "reject"),
    ({"final_sale": True, "reason": "changed_mind"}, "R2", "reject"),
    ({"final_sale": True}, "R0", "auto_approve"),
    ({"confidence": 0.59}, "R3", "manual_review"),
    ({"confidence": 0.6}, "R0", "auto_approve"),
    ({"reason": "other"}, "R4", "manual_review"),
    ({"reason": "not_delivered"}, "R5", "manual_review"),
    ({"reason": "changed_mind", "days_since_delivery": 14}, "R0", "auto_approve"),
    ({"reason": "changed_mind", "days_since_delivery": 15}, "R6", "reject"),
    ({"days_since_delivery": 30}, "R0", "auto_approve"),
    ({"reason": "wrong_item", "days_since_delivery": 31}, "R7", "manual_review"),
    ({"amount_inr": 5000}, "R0", "auto_approve"),
    ({"amount_inr": 5001}, "R8", "manual_review"),
    ({"refunds_last_90_days": 2}, "R0", "auto_approve"),
    ({"refunds_last_90_days": 3}, "R9", "manual_review"),
])
def test_rules_and_limits(change, rule, outcome):
    result = decide(load_process(), {**GOOD, **change})
    assert (result["rule_id"], result["outcome"]) == (rule, outcome)


def test_bad_definition_is_refused(tmp_path):
    bad = tmp_path / "p.yaml"
    bad.write_text("rules: []\ndefault: {id: R0, outcome: pay_everyone, policy: '1', explain: x}")
    with pytest.raises(ValueError, match="unknown outcome"):
        load_process(bad)
