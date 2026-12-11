"""Controller coordinating Churn History & Activity Ledger, inspection, and outcome recording."""
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any

from frontend.models.churn_models import (
    AnalysisListResponse,
    AuditListResponse,
    InterventionListResponse,
    LedgerEntry,
    OutcomeCreateRequest,
    OutcomeCreateResponse,
    RecommendationListResponse,
    ReportsOverview,
)
from frontend.services.churn_service import ChurnService
from frontend.utils.exceptions import APIClientError, ForbiddenError, UnauthorizedError


def _parse_iso(ts: str | None) -> datetime | None:
    if not ts:
        return None
    try:
        cleaned = ts.replace("Z", "+00:00")
        dt = datetime.fromisoformat(cleaned)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except Exception:
        return None


def _categorize_audit_action(action: str) -> tuple[str, str]:
    act = (action or "").lower()
    if "rejected" in act:
        return "Rejection", "REJECTED"
    if "approved" in act:
        return "Human Approval", "APPROVED"
    if "execution" in act:
        return "Action Dispatch", "EXECUTED"
    if "outcome" in act:
        return "Outcome Observed", "RECORDED"
    if "analysis" in act or "workflow" in act:
        return "Workflow Run", "LOGGED"
    return "Audit & System", "RECORDED"


def _categorize_recommendation_status(status: str) -> str:
    st_lower = (status or "").lower()
    if st_lower == "rejected":
        return "Rejection"
    if st_lower in ("approved", "executed"):
        return "Human Approval"
    if st_lower == "pending_approval":
        return "Workflow Run"
    return "Audit & System"


@dataclass
class ChurnHistoryViewModel:
    health_ok: bool = False
    overview: ReportsOverview | None = None
    audit_page: AuditListResponse = field(default_factory=AuditListResponse)
    analyses_page: AnalysisListResponse = field(default_factory=AnalysisListResponse)
    recommendations_page: RecommendationListResponse = field(default_factory=RecommendationListResponse)
    interventions_page: InterventionListResponse = field(default_factory=InterventionListResponse)
    entries: list[LedgerEntry] = field(default_factory=list)
    selected_entry: LedgerEntry | None = None
    inspected_workflow_detail: dict[str, Any] | None = None
    inspected_recommendation_detail: dict[str, Any] | None = None
    error_message: str | None = None
    unauthorized: bool = False


class ChurnController:
    def __init__(self, service: ChurnService):
        self.service = service

    def load_history_view(
        self,
        *,
        audit_action: str | None = None,
        fetch_limit: int = 200,
    ) -> ChurnHistoryViewModel:
        vm = ChurnHistoryViewModel()

        try:
            health = self.service.get_health()
            vm.health_ok = health.get("status") == "ok"
        except APIClientError:
            vm.health_ok = False

        try:
            vm.overview = self.service.get_reports_overview()
            vm.audit_page = self.service.list_audit(limit=fetch_limit, offset=0, action=audit_action)
            vm.analyses_page = self.service.list_analyses(limit=fetch_limit, offset=0)
            vm.recommendations_page = self.service.list_recommendations(limit=fetch_limit, offset=0)
            vm.interventions_page = self.service.list_interventions(limit=fetch_limit, offset=0)
            vm.entries = self._build_ledger_entries(vm)
        except UnauthorizedError as exc:
            vm.unauthorized = True
            vm.error_message = str(exc)
        except APIClientError as exc:
            vm.error_message = str(exc)

        return vm

    def _build_ledger_entries(self, vm: ChurnHistoryViewModel) -> list[LedgerEntry]:
        entries: list[LedgerEntry] = []

        rec_by_id = {rec.id: rec for rec in vm.recommendations_page.items}

        for item in vm.interventions_page.items:
            rec = rec_by_id.get(item.recommendation_id)
            entries.append(
                LedgerEntry(
                    entry_id=f"exec:{item.execution_id}",
                    source_type="intervention",
                    category="Action Dispatch",
                    title="SIMULATED ACTION DISPATCH",
                    status=item.status.upper(),
                    customer_id=item.customer_id,
                    workflow_id=rec.analysis_run_id if rec else None,
                    recommendation_id=item.recommendation_id,
                    execution_id=item.execution_id,
                    timestamp=item.executed_at,
                    actor=None,
                    event_hash=None,
                    summary=f"{item.action_name or 'Retention Action'} · Simulated={item.simulated}",
                    payload=item.model_dump(),
                )
            )
            for idx, outcome in enumerate(item.outcomes):
                note_part = f" · Notes: {outcome.notes}" if outcome.notes else ""
                entries.append(
                    LedgerEntry(
                        entry_id=f"outcome:{item.execution_id}:{idx}",
                        source_type="outcome",
                        category="Outcome Observed",
                        title="OBSERVED OUTCOME RECORDED",
                        status=outcome.status.upper(),
                        customer_id=item.customer_id,
                        workflow_id=rec.analysis_run_id if rec else None,
                        recommendation_id=item.recommendation_id,
                        execution_id=item.execution_id,
                        timestamp=outcome.feedback_at,
                        actor=None,
                        event_hash=None,
                        summary=f"{item.action_name or 'Intervention'} · Outcome: {outcome.status}{note_part}",
                        payload={
                            "execution_id": item.execution_id,
                            "recommendation_id": item.recommendation_id,
                            "customer_id": item.customer_id,
                            "action_name": item.action_name,
                            **outcome.model_dump(),
                        },
                    )
                )

        for rec in vm.recommendations_page.items:
            category = _categorize_recommendation_status(rec.status)
            prob_txt = (
                f"{rec.churn_probability * 100:.1f}%"
                if rec.churn_probability is not None
                else "Unscored"
            )
            mcia_score = rec.mcia.get("mcia_score") if isinstance(rec.mcia, dict) else None
            score_txt = f" · MCIA: {mcia_score}" if mcia_score is not None else ""
            entries.append(
                LedgerEntry(
                    entry_id=f"rec:{rec.id}",
                    source_type="recommendation",
                    category=category,
                    title=f"RECOMMENDATION · {rec.action_name.upper()}",
                    status=rec.status.upper(),
                    customer_id=rec.customer_id,
                    workflow_id=rec.analysis_run_id,
                    recommendation_id=rec.id,
                    execution_id=None,
                    timestamp=rec.created_at,
                    actor=None,
                    event_hash=None,
                    summary=f"Risk: {rec.risk_level} ({prob_txt}){score_txt} · {rec.rationale}",
                    payload=rec.model_dump(),
                )
            )

        for run in vm.analyses_page.items:
            entries.append(
                LedgerEntry(
                    entry_id=f"run:{run.run_id}",
                    source_type="analysis",
                    category="Workflow Run",
                    title="5-AGENT WORKFLOW RUN",
                    status=run.status.upper(),
                    customer_id=run.customer_id,
                    workflow_id=run.run_id,
                    recommendation_id=None,
                    execution_id=None,
                    timestamp=run.created_at,
                    actor=None,
                    event_hash=None,
                    summary=f"Run {run.run_id[:8]} · Status: {run.status}"
                    + (f" · Completed: {run.completed_at}" if run.completed_at else ""),
                    payload=run.model_dump(),
                )
            )

        for audit in vm.audit_page.items:
            category, default_status = _categorize_audit_action(audit.action)
            details = audit.details if isinstance(audit.details, dict) else {}
            customer_id = details.get("customer_id") or (
                audit.resource_id if audit.resource_type == "customer" else None
            )
            workflow_id = details.get("analysis_run_id") or (
                audit.resource_id if audit.resource_type == "analysis_run" else None
            )
            recommendation_id = audit.resource_id if audit.resource_type == "recommendation" else None
            status_val = str(details.get("outcome_status") or default_status).upper()
            entries.append(
                LedgerEntry(
                    entry_id=f"audit:{audit.id}",
                    source_type="audit",
                    category=category,
                    title=f"AUDIT · {audit.action.upper()}",
                    status=status_val,
                    customer_id=customer_id,
                    workflow_id=workflow_id,
                    recommendation_id=recommendation_id,
                    execution_id=None,
                    timestamp=audit.created_at,
                    actor=None,
                    event_hash=None,
                    summary=f"{audit.resource_type} ({audit.resource_id or 'N/A'})",
                    payload=audit.model_dump(),
                )
            )

        entries.sort(
            key=lambda item: _parse_iso(item.timestamp) or datetime.min.replace(tzinfo=timezone.utc),
            reverse=True,
        )
        return entries

    def filter_entries(
        self,
        entries: list[LedgerEntry],
        *,
        search: str = "",
        category: str = "All Events",
        outcome_filter: str = "All Outcomes",
        horizon: str = "All Time",
    ) -> list[LedgerEntry]:
        now = datetime.now(timezone.utc)
        cutoff: datetime | None = None
        if horizon == "Today":
            cutoff = now.replace(hour=0, minute=0, second=0, microsecond=0)
        elif horizon == "7D":
            cutoff = now - timedelta(days=7)
        elif horizon == "30D":
            cutoff = now - timedelta(days=30)
        elif horizon == "90D":
            cutoff = now - timedelta(days=90)

        q = (search or "").strip().lower()
        filtered: list[LedgerEntry] = []

        for entry in entries:
            if category != "All Events" and entry.category != category:
                continue

            if outcome_filter != "All Outcomes":
                target = outcome_filter.upper().replace(" ", "_")
                st_val = entry.status.upper()
                if target == "EXECUTED_/_SUCCESS":
                    if st_val not in ("EXECUTED", "SIMULATED", "COMPLETED", "SUCCESS"):
                        continue
                elif target == "PENDING_APPROVAL":
                    if st_val not in ("PENDING_APPROVAL", "PENDING", "RUNNING"):
                        continue
                elif st_val != target:
                    continue

            if cutoff is not None:
                dt = _parse_iso(entry.timestamp)
                if dt is None or dt < cutoff:
                    continue

            if q:
                haystack = " ".join(
                    [
                        entry.entry_id or "",
                        entry.title or "",
                        entry.category or "",
                        entry.status or "",
                        entry.customer_id or "",
                        entry.workflow_id or "",
                        entry.recommendation_id or "",
                        entry.execution_id or "",
                        entry.summary or "",
                    ]
                ).lower()
                if q not in haystack:
                    continue

            filtered.append(entry)

        return filtered

    def inspect_entry_details(self, entry: LedgerEntry) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
        """Fetch deeper workflow/recommendation metadata only when backend supports those IDs."""
        workflow_detail = None
        rec_detail = None
        if entry.workflow_id:
            try:
                workflow_detail = self.service.get_analysis_detail(entry.workflow_id)
            except APIClientError:
                workflow_detail = None
        if entry.recommendation_id:
            try:
                rec_detail = self.service.get_recommendation_detail(entry.recommendation_id)
            except APIClientError:
                rec_detail = None
        return workflow_detail, rec_detail

    def record_outcome(
        self,
        *,
        intervention_id: str,
        outcome_status: str,
        customer_response: str | None = None,
        notes: str | None = None,
        follow_up_status: str | None = None,
    ) -> tuple[bool, str]:
        try:
            payload = OutcomeCreateRequest(
                outcome_status=outcome_status,  # type: ignore[arg-type]
                customer_response=(customer_response or "").strip() or None,
                notes=(notes or "").strip() or None,
                follow_up_status=(follow_up_status or "").strip() or None,
            )
            res: OutcomeCreateResponse = self.service.record_outcome(intervention_id, payload)
            note_suffix = f" — {res.note}" if res.note else ""
            return True, f"Outcome '{res.outcome_status}' recorded ({res.outcome_id[:8]}){note_suffix}"
        except ForbiddenError as exc:
            return False, f"Permission denied: {exc}"
        except APIClientError as exc:
            return False, f"Failed to record outcome: {exc}"
        except Exception as exc:
            return False, f"Invalid outcome request: {exc}"
