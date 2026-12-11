from datetime import UTC, datetime, timedelta

import pytest

from backend.mcia.optimizer import ACTION_LIBRARY, DEFAULT_WEIGHTS, rank_actions, resolve_weights
from backend.mcia.scoring import normalize_criteria

FEATURES = {
    "customer_segment": "Basic", "subscription_plan": "Basic", "tenure_months": 6,
    "contract_type": "Month-to-month", "days_to_renewal": 12, "satisfaction_score": 2,
    "payment_failures_90d": 4, "unresolved_tickets": 2, "login_frequency_30d": 4,
}


def by_id(ranked):
    return {action["id"]: action for action in ranked}


def test_report_defaults_utility_breakdown_and_evidence():
    items = rank_actions(FEATURES, prediction={"churn_probability": .8}, diagnosis={"items": [
        {"supporting_features": ["payment_failures_90d"], "relevant_events": ["recorded-event"]}
    ]})
    assert resolve_weights() == ("report-v2", DEFAULT_WEIGHTS)
    assert DEFAULT_WEIGHTS == {"retention_benefit": .40, "segment_fit": .25, "monetary_cost": .20, "turnaround_time": .15}
    for index, action in enumerate(items, 1):
        breakdown = action["breakdown"]
        v = breakdown["normalized"]
        utility = .40*v["retention_benefit"] + .25*v["segment_fit"] - .20*v["monetary_cost"] - .15*v["turnaround_time"]
        assert breakdown["utility"] == pytest.approx(utility)
        assert sum(breakdown["contributions"].values()) == pytest.approx(utility)
        assert action["mcia_score"] == round(utility, 4)
        assert breakdown["rank"] == index
        assert breakdown["eligibility"] == "eligible"
    billing = by_id(items)["billing_assistance"]["breakdown"]
    assert billing["evidence"][0]["event_ids"] == ["recorded-event"]
    assert billing["model_churn_probability"] == .8
    assert billing["cost_unit"] == "demo cost units"


@pytest.mark.parametrize("weights", [
    {}, DEFAULT_WEIGHTS | {"relation": 1}, dict.fromkeys(DEFAULT_WEIGHTS, 0),
    DEFAULT_WEIGHTS | {"monetary_cost": -1}, DEFAULT_WEIGHTS | {"retention_benefit": float("nan")},
    DEFAULT_WEIGHTS | {"turnaround_time": float("inf")},
])
def test_custom_weights_reject_invalid_sets(weights):
    with pytest.raises(ValueError):
        resolve_weights(weights)


def test_custom_weights_normalize_and_penalize_cost_and_turnaround():
    costs = dict.fromkeys(DEFAULT_WEIGHTS, 0) | {"monetary_cost": 5}
    time = dict.fromkeys(DEFAULT_WEIGHTS, 0) | {"turnaround_time": 1e308, "segment_fit": 1e308}
    assert sum(resolve_weights(time)[1].values()) == pytest.approx(1)
    ranked = rank_actions(FEATURES, costs)
    assert ranked[0]["id"] == "success_followup"
    assert ranked[-1]["id"] == "retention_discount"
    assert ranked[-1]["breakdown"]["contributions"]["monetary_cost"] == -1
    only_time = rank_actions(FEATURES, dict.fromkeys(DEFAULT_WEIGHTS, 0) | {"turnaround_time": 4})
    items = by_id(only_time)
    assert items["onboarding"]["mcia_score"] < items["billing_assistance"]["mcia_score"] < items["success_followup"]["mcia_score"]


def test_minmax_constant_criteria_and_single_eligible_action():
    assert normalize_criteria([{"R": 2, "F": 8}, {"R": 4, "F": 8}, {"R": 6, "F": 8}]) == [
        {"R": 0.0, "F": 0.0}, {"R": 0.5, "F": 0.0}, {"R": 1.0, "F": 0.0},
    ]
    settings = {"action_policy": {"excluded_action_ids": [item["id"] for item in ACTION_LIBRARY if item["id"] != "billing_assistance"]}}
    item, = rank_actions(FEATURES, tenant_settings=settings)
    assert item["id"] == "billing_assistance"
    assert item["mcia_score"] == 0
    assert all(value == 0 for value in item["breakdown"]["normalized"].values())


def test_budget_and_cooldown_prune_before_normalization():
    now = datetime(2026, 12, 10, tzinfo=UTC)
    settings = {"action_policy": {"max_action_cost": 22, "cooldown_days": 7}}
    ranked = rank_actions(FEATURES, tenant_settings=settings, now=now,
                          last_executions={"success_followup": now - timedelta(days=1)})
    assert [item["id"] for item in ranked] == ["billing_assistance"]
    assert ranked[0]["mcia_score"] == 0
    assert "success_followup" in by_id(rank_actions(
        FEATURES, tenant_settings=settings, now=now, last_executions={"success_followup": now - timedelta(days=7)},
    ))
    priced = settings | {"action_cost_assumptions": {"billing_assistance": 21, "onboarding": 23}, "cost_currency": "INR"}
    item, = rank_actions(FEATURES, tenant_settings=priced)
    assert item["breakdown"]["criteria"]["monetary_cost"] == 21
    assert item["breakdown"]["cost_unit"] == "INR"


def test_selection_preserves_customer_suitability_and_changes_ranking():
    billing = FEATURES | {"unresolved_tickets": 0, "login_frequency_30d": 24,
                          "days_to_renewal": 65, "satisfaction_score": 4}
    support = FEATURES | {"customer_segment": "Enterprise", "subscription_plan": "Enterprise",
                          "payment_failures_90d": 0, "unresolved_tickets": 4, "login_frequency_30d": 24,
                          "days_to_renewal": 65, "satisfaction_score": 4}
    assert rank_actions(billing)[0]["id"] == "billing_assistance"
    assert rank_actions(support)[0]["id"] == "priority_support"
    assert "billing_assistance" not in by_id(rank_actions(support))
    assert "priority_support" not in by_id(rank_actions(billing))
    assert "contract_review" not in by_id(rank_actions(billing))
    assert "retention_discount" not in by_id(rank_actions(billing))


def test_explicit_legacy_weights_keep_original_ratings_and_formula():
    weights = {"money": 3, "time": 2, "relation": 4, "feasibility": 1}
    legacy = rank_actions(FEATURES, weights)
    assert rank_actions(FEATURES)[0]["breakdown"]["mode"] == "report-v2"
    for action in legacy:
        expected = .4*action["relation"]/5 + .1*action["feasibility"]/5 - .3*action["money"]/5 - .2*action["time"]/5
        assert action["breakdown"]["mode"] == "legacy-v1"
        assert action["mcia_score"] == round(expected, 4)
        assert action["weights"]["relation"] == pytest.approx(.4)
