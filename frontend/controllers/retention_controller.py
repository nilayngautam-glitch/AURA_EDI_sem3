"""Controller coordinating Retention Action Center (MCIA) queue, radar, and approvals."""
from dataclasses import dataclass, field
from typing import Any

from frontend.models.retention_models import (
    EnrichedProposal,
    InterventionItem,
    MCIAWeights,
    RecommendationItem,
)
from frontend.services.retention_service import RetentionService
from frontend.utils.exceptions import APIClientError, ForbiddenError, UnauthorizedError


def _rating_to_pct(value: float | None) -> int:
    """Convert a 1-5 MCIA dimension rating to a 0-100 display percentage."""
    if value is None:
        return 0
    clamped = max(0.0, min(5.0, float(value)))
    return int(round((clamped / 5.0) * 100))


@dataclass
class RetentionActionViewModel:
    health_ok: bool = False
    pending_notifications: int | None = None
    tenant_name: str = ""
    weights: MCIAWeights = field(default_factory=MCIAWeights)
    proposals: list[EnrichedProposal] = field(default_factory=list)
    total_customers: int = 0
    interventions: list[InterventionItem] = field(default_factory=list)

    # Computed summary metrics
    pending_count: int = 0
    critical_pending_count: int = 0
    approved_count: int = 0
    rejected_count: int = 0
    protected_mrr_at_stake: float = 0.0
    avg_mcia_score: float | None = None
    required_budget: float | None = None
    allocated_budget: float = 0.0
    contact_capacity_pct: float = 0.0

    error_message: str | None = None
    unauthorized: bool = False


class RetentionController:
    def __init__(self, service: RetentionService):
        self.service = service

    def load_retention_view(self) -> RetentionActionViewModel:
        vm = RetentionActionViewModel()

        try:
            health = self.service.get_health()
            vm.health_ok = health.get("status") == "ok"
        except APIClientError:
            vm.health_ok = False

        try:
            overview = self.service.get_dashboard_overview()
            vm.pending_notifications = overview.get("pending_recommendations")
            vm.total_customers = int(overview.get("total_customers") or 0)
        except APIClientError:
            vm.pending_notifications = None

        try:
            settings_data = self.service.get_settings()
            vm.tenant_name = (settings_data.get("tenant") or {}).get("name", "")
            raw_weights = settings_data.get("mcia_weights") or {}
            vm.weights = MCIAWeights.model_validate(raw_weights)
        except UnauthorizedError:
            vm.unauthorized = True
            return vm
        except APIClientError as exc:
            vm.error_message = str(exc)

        try:
            _, recs = self.service.list_recommendations(limit=200, offset=0)
            customers = self.service.list_customers(limit=200, offset=0)
            customer_map: dict[str, dict[str, Any]] = {
                str(c["customer_id"]): c for c in customers if c.get("customer_id")
            }
            if not vm.total_customers:
                vm.total_customers = len(customers)

            try:
                vm.interventions = self.service.list_interventions(limit=200, offset=0)
            except APIClientError:
                vm.interventions = []

            outcomes_by_rec: dict[str, list[dict[str, Any]]] = {
                iv.recommendation_id: iv.outcomes for iv in vm.interventions
            }

            vm.proposals = [
                self._enrich_proposal(rec, customer_map, outcomes_by_rec)
                for rec in recs
            ]
            self._compute_metrics(vm)
        except UnauthorizedError:
            vm.unauthorized = True
        except APIClientError as exc:
            vm.error_message = str(exc)

        return vm

    def _enrich_proposal(
        self,
        rec: RecommendationItem,
        customer_map: dict[str, dict[str, Any]],
        outcomes_by_rec: dict[str, list[dict[str, Any]]],
    ) -> EnrichedProposal:
        cid = rec.customer_id or "Unknown"
        cust = customer_map.get(cid, {})
        features = cust.get("features") or {}
        monthly_raw = features.get("monthly_charges")
        monthly_charges = float(monthly_raw) if monthly_raw is not None else None

        mcia = rec.mcia
        elig = rec.eligibility
        if isinstance(elig, dict):
            provenance = str(elig.get("rationale_provenance") or "deterministic MCIA and eligibility rules")
        elif isinstance(elig, str) and elig.strip():
            provenance = elig.strip()
        else:
            provenance = "deterministic MCIA and eligibility rules"

        return EnrichedProposal(
            id=rec.id,
            customer_id=cid,
            segment=str(cust.get("segment") or features.get("customer_segment") or "Unspecified"),
            contract_type=str(features.get("contract_type") or "Unknown"),
            monthly_charges=monthly_charges,
            risk_level=rec.risk_level or "NOT_ANALYZED",
            churn_probability=rec.churn_probability,
            analysis_run_id=rec.analysis_run_id,
            action_id=rec.action_id,
            action_name=rec.action_name,
            rationale=rec.rationale or "Selected from configured M/T/R/F utility ratings.",
            rationale_provenance=provenance,
            mcia_score=float(mcia.mcia_score or 0.0),
            money_rating=float(mcia.money or 0.0),
            time_rating=float(mcia.time or 0.0),
            relation_rating=float(mcia.relation or 0.0),
            feasibility_rating=float(mcia.feasibility or 0.0),
            money_pct=_rating_to_pct(mcia.money),
            time_pct=_rating_to_pct(mcia.time),
            relation_pct=_rating_to_pct(mcia.relation),
            feasibility_pct=_rating_to_pct(mcia.feasibility),
            estimated_cost=float(mcia.estimated_cost) if mcia.estimated_cost is not None else None,
            cost_currency=mcia.cost_currency or "USD",
            weights=mcia.weights or {},
            status=rec.status,
            created_at=rec.created_at,
            outcomes=outcomes_by_rec.get(rec.id, []),
        )

    def _compute_metrics(self, vm: RetentionActionViewModel) -> None:
        pending = [p for p in vm.proposals if p.status == "pending_approval"]
        approved = [p for p in vm.proposals if p.status in ("approved", "executed")]
        rejected = [p for p in vm.proposals if p.status in ("rejected", "execution_failed")]

        vm.pending_count = len(pending)
        vm.critical_pending_count = sum(1 for p in pending if p.risk_level in ("CRITICAL", "HIGH"))
        vm.approved_count = len(approved)
        vm.rejected_count = len(rejected)

        seen_customers: set[str] = set()
        mrr_total = 0.0
        for p in pending:
            if p.customer_id not in seen_customers and p.monthly_charges is not None:
                seen_customers.add(p.customer_id)
                mrr_total += p.monthly_charges
        vm.protected_mrr_at_stake = mrr_total

        if pending:
            vm.avg_mcia_score = sum(p.mcia_score for p in pending) / len(pending)
        elif vm.proposals:
            vm.avg_mcia_score = sum(p.mcia_score for p in vm.proposals) / len(vm.proposals)
        else:
            vm.avg_mcia_score = None

        pending_costs = [p.estimated_cost for p in pending if p.estimated_cost is not None]
        vm.required_budget = sum(pending_costs) if pending_costs else None

        approved_costs = [p.estimated_cost for p in approved if p.estimated_cost is not None]
        vm.allocated_budget = sum(approved_costs) if approved_costs else 0.0

        active_customers = {p.customer_id for p in (*pending, *approved)}
        if vm.total_customers > 0:
            vm.contact_capacity_pct = min(100.0, (len(active_customers) / vm.total_customers) * 100.0)
        else:
            vm.contact_capacity_pct = 0.0

    def filter_and_sort_proposals(
        self,
        proposals: list[EnrichedProposal],
        *,
        tab: str = "all_pending",
        search: str = "",
        sort_by: str = "score_desc",
        min_score: float | None = None,
    ) -> list[EnrichedProposal]:
        filtered = list(proposals)

        if tab == "all_pending":
            filtered = [p for p in filtered if p.status == "pending_approval"]
        elif tab == "critical":
            filtered = [p for p in filtered if p.status == "pending_approval" and p.risk_level in ("CRITICAL", "HIGH")]
        elif tab == "approved":
            filtered = [p for p in filtered if p.status in ("approved", "executed")]
        elif tab == "rejected":
            filtered = [p for p in filtered if p.status in ("rejected", "execution_failed")]

        if min_score is not None:
            filtered = [p for p in filtered if p.mcia_score >= min_score]

        q = (search or "").strip().lower()
        if q:
            filtered = [
                p
                for p in filtered
                if q in p.customer_id.lower()
                or q in p.action_name.lower()
                or q in p.rationale.lower()
                or q in p.segment.lower()
            ]

        if sort_by == "score_desc":
            filtered.sort(key=lambda p: p.mcia_score, reverse=True)
        elif sort_by == "risk_desc":
            filtered.sort(key=lambda p: (p.churn_probability or 0.0), reverse=True)
        elif sort_by == "cost_asc":
            filtered.sort(key=lambda p: (p.estimated_cost if p.estimated_cost is not None else float("inf")))
        elif sort_by == "newest":
            filtered.sort(key=lambda p: p.created_at, reverse=True)

        return filtered

    def approve_proposal(self, recommendation_id: str, note: str | None = None) -> tuple[bool, str]:
        try:
            res = self.service.approve_recommendation(recommendation_id, note=note or "Approved in MCIA Action Center")
            msg = res.get("message") or "Recommendation approved and LangGraph workflow resumed."
            return True, msg
        except (UnauthorizedError, ForbiddenError, APIClientError) as exc:
            return False, str(exc)

    def reject_proposal(self, recommendation_id: str, note: str | None = None) -> tuple[bool, str]:
        try:
            res = self.service.reject_recommendation(recommendation_id, note=note or "Rejected in MCIA Action Center")
            msg = res.get("message") or "Recommendation rejected; no execution occurred."
            return True, msg
        except (UnauthorizedError, ForbiddenError, APIClientError) as exc:
            return False, str(exc)

    def batch_approve(self, recommendation_ids: list[str], note: str | None = None) -> tuple[int, int, list[str]]:
        ok_count = 0
        fail_count = 0
        errors: list[str] = []
        for rec_id in recommendation_ids:
            ok, msg = self.approve_proposal(rec_id, note=note)
            if ok:
                ok_count += 1
            else:
                fail_count += 1
                errors.append(f"{rec_id}: {msg}")
        return ok_count, fail_count, errors

    def update_weights(self, money: float, time: float, relation: float, feasibility: float) -> tuple[bool, str]:
        if money < 0 or time < 0 or relation < 0 or feasibility < 0:
            return False, "Weights must be non-negative."
        total = money + time + relation + feasibility
        if total <= 0:
            return False, "At least one MCIA weight must be positive."
        normalized = {
            "money": round(money / total, 4),
            "time": round(time / total, 4),
            "relation": round(relation / total, 4),
            "feasibility": round(feasibility / total, 4),
        }
        try:
            res = self.service.update_mcia_weights(normalized)
            return True, res.get("note") or "Tenant MCIA weights updated."
        except (UnauthorizedError, ForbiddenError, APIClientError) as exc:
            return False, str(exc)

    def record_outcome(
        self,
        recommendation_id: str,
        *,
        outcome_status: str,
        notes: str | None = None,
    ) -> tuple[bool, str]:
        try:
            res = self.service.record_outcome(
                recommendation_id,
                outcome_status=outcome_status,
                notes=notes,
            )
            return True, res.get("note") or f"Recorded outcome: {outcome_status}"
        except (UnauthorizedError, ForbiddenError, APIClientError) as exc:
            return False, str(exc)
