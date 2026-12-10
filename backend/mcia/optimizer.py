"""Retention action library and public MCIA ranking entry point."""
from .scoring import DEFAULT_WEIGHTS, LEGACY_WEIGHTS, rank_candidates, resolve_weights

ACTION_LIBRARY = [
    {"id":"billing_assistance","name":"Billing assistance","money":2,"time":2,"relation":4,"feasibility":5,"approval_required":True,"description":"Review billing friction and payment options."},
    {"id":"priority_support","name":"Priority technical support","money":2,"time":2,"relation":5,"feasibility":4,"approval_required":True,"description":"Escalate unresolved technical issues."},
    {"id":"onboarding","name":"Product onboarding","money":2,"time":3,"relation":4,"feasibility":4,"approval_required":True,"description":"Offer a guided product-use session."},
    {"id":"success_followup","name":"Customer-success follow-up","money":1,"time":1,"relation":4,"feasibility":5,"approval_required":True,"description":"Arrange a customer-success check-in."},
    {"id":"retention_discount","name":"Retention discount","money":5,"time":1,"relation":3,"feasibility":3,"approval_required":True,"description":"Offer a reviewed discount where policy permits."},
    {"id":"contract_review","name":"Contract review","money":1,"time":3,"relation":3,"feasibility":4,"approval_required":True,"description":"Review renewal timing and contract fit."},
]


def rank_actions(features: dict, weights: dict | None = None, *, diagnosis=None, prediction=None,
                 tenant_settings=None, last_executions=None, now=None) -> list[dict]:
    return rank_candidates(ACTION_LIBRARY, features, weights, diagnosis, prediction,
                           tenant_settings, last_executions, now)
