"""Controller coordinating Agent Control Center LangGraph telemetry and controls."""
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from frontend.models.agent_models import (
    AgentExecutionStep,
    AgentStatusItem,
    AnalysisRunDetail,
    AnalysisRunSummary,
    LLMGatewayStatus,
)
from frontend.services.agent_service import AgentService
from frontend.utils.exceptions import APIClientError, ForbiddenError, UnauthorizedError


def _parse_iso(ts: str | None) -> datetime | None:
    if not ts:
        return None
    try:
        dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except Exception:
        return None


def compute_duration_ms(started_at: str | None, completed_at: str | None) -> float | None:
    s = _parse_iso(started_at)
    e = _parse_iso(completed_at)
    if s is None or e is None:
        return None
    return max(0.0, (e - s).total_seconds() * 1000.0)


def format_duration_label(ms: float | None) -> str:
    if ms is None:
        return "—"
    if ms < 1000.0:
        return f"{int(round(ms))}ms"
    return f"{ms / 1000.0:.2f}s"


@dataclass
class AgentControlViewModel:
    health_ok: bool = False
    pending_notifications: int | None = None
    agents_status: list[AgentStatusItem] = field(default_factory=list)
    llm_gateway: LLMGatewayStatus = field(default_factory=LLMGatewayStatus)
    total_runs: int = 0
    runs: list[AnalysisRunSummary] = field(default_factory=list)
    selected_run: AnalysisRunDetail | None = None
    customer_options: list[dict[str, Any]] = field(default_factory=list)

    # Computed summary metrics
    paused_or_running_count: int = 0
    completed_count: int = 0
    failed_count: int = 0
    avg_latency_ms: float | None = None

    error_message: str | None = None
    unauthorized: bool = False


class AgentController:
    def __init__(self, service: AgentService):
        self.service = service

    def load_agent_view(self, *, selected_run_id: str | None = None) -> AgentControlViewModel:
        vm = AgentControlViewModel()

        try:
            health = self.service.get_health()
            vm.health_ok = health.get("status") == "ok"
        except APIClientError:
            vm.health_ok = False

        try:
            overview = self.service.get_dashboard_overview()
            vm.pending_notifications = overview.get("pending_recommendations")
        except APIClientError:
            vm.pending_notifications = None

        try:
            agents, llm = self.service.get_agents_status()
            vm.agents_status = agents
            vm.llm_gateway = llm
        except UnauthorizedError:
            vm.unauthorized = True
            return vm
        except APIClientError as exc:
            vm.error_message = str(exc)

        # Enrich daily_call_limit if user has OWNER/ADMIN access
        try:
            llm_full = self.service.get_llm_settings()
            vm.llm_gateway.daily_call_limit = llm_full.daily_call_limit
        except (ForbiddenError, APIClientError):
            pass

        try:
            total, runs = self.service.list_analyses(limit=50, offset=0)
            vm.total_runs = total
            vm.runs = runs
            self._compute_run_metrics(vm)

            target_run_id = selected_run_id
            run_ids = [r.run_id for r in runs]
            if target_run_id not in run_ids:
                target_run_id = run_ids[0] if run_ids else None

            if target_run_id:
                vm.selected_run = self.service.get_analysis_detail(target_run_id)
        except UnauthorizedError:
            vm.unauthorized = True
            return vm
        except APIClientError as exc:
            vm.error_message = str(exc)

        try:
            vm.customer_options = self.service.list_customers(limit=100, offset=0)
        except APIClientError:
            vm.customer_options = []

        return vm

    def _compute_run_metrics(self, vm: AgentControlViewModel) -> None:
        paused = 0
        completed = 0
        failed = 0
        durations: list[float] = []

        for r in vm.runs:
            st_val = (r.status or "").lower()
            if st_val in ("pending_approval", "running", "awaiting_approval"):
                paused += 1
            elif st_val.startswith("completed") or st_val == "approved":
                completed += 1
            elif st_val == "failed":
                failed += 1

            dur = compute_duration_ms(r.created_at, r.completed_at)
            if dur is not None:
                durations.append(dur)

        vm.paused_or_running_count = paused
        vm.completed_count = completed
        vm.failed_count = failed
        vm.avg_latency_ms = (sum(durations) / len(durations)) if durations else None

    def build_console_lines(self, run: AnalysisRunDetail | None) -> list[str]:
        if run is None:
            return ["[INFO] No workflow runs recorded yet. Trigger a diagnostic swarm to inspect telemetry."]

        lines: list[str] = []
        for step in run.agent_executions:
            ts_dt = _parse_iso(step.started_at)
            ts_str = ts_dt.strftime("%H:%M:%S UTC") if ts_dt else "--:--:-- UTC"
            dur = format_duration_label(compute_duration_label_ms := compute_duration_ms(step.started_at, step.completed_at))
            _ = compute_duration_label_ms
            summary = self._summarize_step_output(step)
            lines.append(f"[{ts_str}] [{step.agent}] {step.status.upper()} ({dur}): {summary}")

        if run.status in ("pending_approval", "running"):
            lines.append(
                f"[LangGraph] INTERRUPT: Execution paused at human approval checkpoint for {run.customer_id or 'customer'}."
            )
        elif run.error:
            lines.append(f"[LangGraph] ERROR: {run.error}")

        return lines or [f"[INFO] Run {run.run_id} ({run.status}) has no recorded agent step logs yet."]

    def _summarize_step_output(self, step: AgentExecutionStep) -> str:
        if step.error:
            return f"Error: {step.error}"
        out = step.output
        if isinstance(out, dict):
            if "signals" in out and isinstance(out["signals"], list):
                return f"Flagged {len(out['signals'])} behavioral/account signal(s)."
            if "items" in out and isinstance(out["items"], list):
                return f"Synthesized {len(out['items'])} diagnostic item(s)."
            if "churn_probability" in out:
                prob = float(out["churn_probability"]) * 100.0
                return f"Churn Prob: {prob:.1f}% · Risk: {out.get('risk_level', 'UNKNOWN')}."
            if "candidates" in out and isinstance(out["candidates"], list):
                scores = [round(float(c.get("mcia_score", 0.0)), 3) for c in out["candidates"][:3]]
                return f"Ranked {len(out['candidates'])} candidate(s). Top MCIA scores: {scores}"
            if "decision" in out:
                return f"Human decision recorded: {out['decision']}."
            if "simulated" in out or "action_name" in out:
                return f"Simulated execution {out.get('status', 'completed')} ({out.get('action_name', 'action')})."
            keys = ", ".join(list(out.keys())[:4])
            return f"Completed ({keys})" if keys else "Completed"
        if isinstance(out, list):
            return f"Produced {len(out)} output item(s)."
        return "Completed"

    def trigger_swarm(self, customer_id: str) -> tuple[bool, str, str | None]:
        try:
            res = self.service.trigger_customer_analysis(customer_id)
            run_id = res.get("run_id")
            status = res.get("status", "pending_approval")
            return True, f"5-agent LangGraph swarm started for {customer_id} (status: {status}).", run_id
        except (UnauthorizedError, ForbiddenError, APIClientError) as exc:
            return False, str(exc), None

    def update_llm_gateway(self, *, enabled: bool, daily_call_limit: int) -> tuple[bool, str]:
        try:
            self.service.update_llm_settings(enabled=enabled, daily_call_limit=daily_call_limit)
            return True, "LLM Gateway authorization updated."
        except (UnauthorizedError, ForbiddenError, APIClientError) as exc:
            return False, str(exc)
