"""Eligibility, customer affinity, and additive utility for MCIA."""
import math
from datetime import UTC, datetime, timedelta

LEGACY_WEIGHTS = dict.fromkeys(("money", "time", "relation", "feasibility"), 0.25)
DEFAULT_WEIGHTS = {"retention_benefit": 0.40, "segment_fit": 0.25, "monetary_cost": 0.20, "turnaround_time": 0.15}
WEIGHT_ALIASES = dict(zip(LEGACY_WEIGHTS, ("monetary_cost", "turnaround_time", "retention_benefit", "segment_fit")))
DEMO_COSTS = dict(billing_assistance=20, priority_support=35, onboarding=25, success_followup=10,
                  retention_discount=80, contract_review=30)
TURNAROUND_DAYS = dict(billing_assistance=2, priority_support=2, onboarding=3, success_followup=1,
                       retention_discount=1, contract_review=3)
NEED_RULES = {
    "billing_assistance": (("payment_failures_90d", 3), ("days_payment_overdue", 30), ("billing_disputes", 3)),
    "priority_support": (("support_tickets_30d", 8), ("unresolved_tickets", 3),
                         ("service_downtime_hours", 12), ("api_error_rate", 15)),
    "onboarding": (("login_frequency_30d", -15), ("last_activity_days", 30), ("feature_usage_rate", -60)),
    "success_followup": (("satisfaction_score", -5), ("last_activity_days", 45), ("unresolved_tickets", 6)),
    "retention_discount": (("satisfaction_score", -5), ("days_to_renewal", -45), ("payment_failures_90d", 6)),
    "contract_review": (("days_to_renewal", -45),),
}
TIERS = ("Basic", "Standard", "Premium", "Enterprise")
# Higher-tier affinity, plus newer-customer affinity where tenure applies.
FIT_RULES = {
    "billing_assistance": (False, None), "priority_support": (True, None),
    "onboarding": (False, True), "success_followup": (True, None),
    "retention_discount": (False, None), "contract_review": (True, False),
}


def _number(value):
    try:
        parsed = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return parsed if math.isfinite(parsed) else None


def resolve_weights(weights: dict | None = None) -> tuple[str, dict]:
    if weights is None:
        return "report-v2", dict(DEFAULT_WEIGHTS)
    if set(weights) == set(LEGACY_WEIGHTS):
        mode, keys = "legacy-v1", LEGACY_WEIGHTS
    elif set(weights) == set(DEFAULT_WEIGHTS):
        mode, keys = "report-v2", DEFAULT_WEIGHTS
    else:
        raise ValueError("Provide one complete set of MCIA criteria")
    parsed = {key: _number(weights[key]) for key in keys}
    if any(value is None or value < 0 for value in parsed.values()):
        raise ValueError("MCIA weights must be finite and non-negative")
    scale = max(parsed.values())
    if not scale:
        raise ValueError("At least one MCIA weight must be positive")
    scaled = {key: value / scale for key, value in parsed.items()}
    total = math.fsum(scaled.values())
    return mode, {key: value / total for key, value in scaled.items()}


def normalize_criteria(values: list[dict]) -> list[dict]:
    if not values:
        return []
    bounds = {key: (min(row[key] for row in values), max(row[key] for row in values)) for key in values[0]}
    return [{key: (row[key] - low) / (high - low) if high > low else 0.0
             for key, (low, high) in bounds.items()} for row in values]


def _eligible(action, features, policy, budget, cost, last_execution, now):
    if action["id"] in policy.get("excluded_action_ids", []):
        return False
    if action["money"] > int(policy.get("max_money_rating", 5)):
        return False
    if budget is not None and (cost is None or cost > budget):
        return False
    cooldown = int(policy.get("cooldown_days", 0))
    if cooldown > 0 and last_execution:
        last_execution = last_execution.replace(tzinfo=UTC) if last_execution.tzinfo is None else last_execution
        if now - last_execution < timedelta(days=cooldown):
            return False
    if not features:
        return True
    action_id = action["id"]
    if action_id in {"billing_assistance", "priority_support"}:
        return any((_number(features.get(field)) or 0) > 0 for field, _ in NEED_RULES[action_id])
    if action_id == "onboarding":
        login, usage = _number(features.get("login_frequency_30d")), _number(features.get("feature_usage_rate"))
        return (login is not None and login <= 5) or (usage is not None and usage <= 30)
    if action_id == "retention_discount":
        satisfaction = _number(features.get("satisfaction_score"))
        return features.get("contract_type") == "Month-to-month" and satisfaction is not None and satisfaction <= 3
    if action_id == "contract_review":
        renewal = _number(features.get("days_to_renewal"))
        return renewal is not None and 0 <= renewal <= int(policy.get("contract_review_days", 45))
    return True


def _profile(action_id, features, diagnostic_refs, risk):
    needs, fit_values, evidence = [], [], []
    for field, scale in NEED_RULES[action_id]:
        value = _number(features.get(field))
        if value is None:
            continue
        signal = min(1.0, max(0.0, value / abs(scale)))
        if scale < 0:
            signal = 1 - signal
        matched = field in diagnostic_refs
        if signal > 0 and matched:
            signal = min(1.0, signal + 0.1)
        needs.append(signal)
        evidence.append({"feature": field, "value": value, "criterion": "retention_benefit", "signal": signal,
                         "diagnostic_match": matched, "event_ids": diagnostic_refs.get(field, [])})
    high_tier, newer_customer = FIT_RULES[action_id]
    for field in ("customer_segment", "subscription_plan"):
        value = features.get(field)
        if value in TIERS:
            score = TIERS.index(value) / (len(TIERS) - 1)
            fit_values.append(score if high_tier else 1 - score)
            evidence.append({"feature": field, "value": value, "criterion": "segment_fit"})
    tenure = _number(features.get("tenure_months"))
    if newer_customer is not None and tenure is not None:
        score = min(1.0, max(0.0, tenure / 24))
        fit_values.append(1 - score if newer_customer else score)
        evidence.append({"feature": "tenure_months", "value": tenure, "criterion": "segment_fit"})
    fit = sum(fit_values) / len(fit_values) if fit_values else 0.5
    benefit = (risk if risk is not None else 1.0) * (0.85 * max(needs, default=0.0) + 0.15 * fit)
    return benefit, fit, evidence


def rank_candidates(actions, features, weights, diagnosis, prediction, tenant_settings, last_executions, now):
    mode, configured = resolve_weights(weights)
    settings = tenant_settings or {}
    policy = settings.get("action_policy", {})
    budget = _number(policy.get("max_action_cost"))
    assumptions = {key: amount for key, value in settings.get("action_cost_assumptions", {}).items()
                   if key in DEMO_COSTS and (amount := _number(value)) is not None and amount >= 0}
    tenant_costs = bool(assumptions) and (budget is not None or len(assumptions) == len(actions))
    costs = assumptions if tenant_costs else DEMO_COSTS
    cost_unit = (settings.get("cost_currency") or "configured cost units") if tenant_costs else "demo cost units"
    diagnostic_refs = {}
    for item in (diagnosis or {}).get("items", []):
        for field in item.get("supporting_features", []):
            ids = diagnostic_refs.setdefault(field, [])
            for event_id in item.get("relevant_events", []):
                if event_id not in ids and len(ids) < 5:
                    ids.append(event_id)
    risk = _number((prediction or {}).get("churn_probability"))
    if risk is not None:
        risk = min(1.0, max(0.0, risk))
    now = now or datetime.now(UTC)
    candidates, raw = [], []
    legacy = mode == "legacy-v1"
    for action in actions:
        action_id = action["id"]
        if not _eligible(action, features, policy, budget, costs.get(action_id), (last_executions or {}).get(action_id), now):
            continue
        if legacy:
            criteria, evidence = {key: action[key] for key in configured}, []
            rationale = "Ranked using this tenant's explicit legacy ratings and weights."
        else:
            benefit, fit, evidence = _profile(action_id, features, diagnostic_refs, risk)
            criteria = {"retention_benefit": benefit, "segment_fit": fit,
                        "monetary_cost": costs[action_id], "turnaround_time": TURNAROUND_DAYS[action_id]}
            strongest = max((item for item in evidence if item["criterion"] == "retention_benefit"),
                            key=lambda item: item["signal"], default=None)
            supporting = f" Strongest observed input: {strongest['feature']}={strongest['value']:g}." if strongest else ""
            rationale = f"{action['description']}{supporting} Estimated cost and turnaround reduce utility."
        raw.append(criteria)
        candidates.append({
            **action, "eligibility": "eligible" if features else "unassessed", "eligible": True,
            "eligibility_reason": "Eligible under available feature evidence and tenant policy" if features else "Catalog preview",
            "estimated_cost": assumptions.get(action_id), "cost_currency": settings.get("cost_currency"),
            "score_interpretation": "relative action utility; not retention probability",
            "rationale": rationale, "evidence": evidence,
        })
    normalized = [{key: value / 5 for key, value in row.items()} for row in raw] if legacy else normalize_criteria(raw)
    penalties = {"money", "time", "monetary_cost", "turnaround_time"}
    for action, criteria, scaled in zip(candidates, raw, normalized):
        contributions = {key: (-1 if key in penalties else 1) * configured[key] * scaled[key] for key in configured}
        utility = math.fsum(contributions.values())
        action["mcia_score"] = round(utility, 4)
        action["weights"] = configured if legacy else {key: configured[alias] for key, alias in WEIGHT_ALIASES.items()}
        action["breakdown"] = {
            "mode": mode, "criteria": criteria, "normalized": scaled, "weights": configured,
            "contributions": contributions, "utility": utility, "evidence": action.pop("evidence"),
            "cost_basis": "legacy_rating" if legacy else ("tenant_estimate" if tenant_costs else "demo_estimate"),
            "cost_unit": "rating" if legacy else cost_unit,
            "turnaround_unit": "rating" if legacy else "estimated business days",
            "model_churn_probability": risk, "eligibility": action["eligibility"], "eligibility_reason": action["eligibility_reason"],
        }
    if legacy:
        candidates.sort(key=lambda action: -action["mcia_score"])
    else:
        candidates.sort(key=lambda action: (-action["breakdown"]["utility"], action["id"]))
    for rank, action in enumerate(candidates, 1):
        action["breakdown"]["rank"] = rank
    return candidates
