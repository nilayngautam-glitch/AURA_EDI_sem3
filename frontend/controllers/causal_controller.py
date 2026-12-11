"""Controller coordinating Causal Explorer observational NetworkX graph, centrality, and workflow triggers."""
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import json
import math
from typing import Any

import networkx as nx

from frontend.models.causal_models import (
    CustomerGraphResponse,
    GraphTopologySummary,
    NodeMetrics,
    SimulatedEventItem,
)
from frontend.services.causal_service import CausalService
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


def _node_display_label(node_id: str, attrs: dict[str, Any]) -> str:
    kind = attrs.get("kind", "")
    if kind == "customer":
        return node_id
    if kind == "event":
        ev_type = attrs.get("event_type") or "event"
        suffix = node_id.rsplit("-", 1)[-1] if "-" in node_id else ""
        return f"{ev_type} #{suffix}" if suffix else ev_type
    if kind == "indicator":
        return node_id.replace("indicator:", "")
    return node_id


@dataclass
class CausalExplorerViewModel:
    health_ok: bool = False
    pending_notifications: int | None = None
    customer_options: list[dict[str, Any]] = field(default_factory=list)
    selected_customer_id: str | None = None
    customer_detail: dict[str, Any] | None = None
    raw_graph: CustomerGraphResponse | None = None
    events: list[SimulatedEventItem] = field(default_factory=list)
    events_provenance: str = ""
    actions: list[dict[str, Any]] = field(default_factory=list)
    error_message: str | None = None
    unauthorized: bool = False


class CausalController:
    def __init__(self, service: CausalService):
        self.service = service

    def load_causal_view(
        self,
        *,
        selected_customer_id: str | None = None,
        seed: int = 42,
    ) -> CausalExplorerViewModel:
        vm = CausalExplorerViewModel()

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
            cust_resp = self.service.list_customers(
                limit=100,
                offset=0,
                sort_by="churn_probability",
                descending=True,
            )
            vm.customer_options = cust_resp.get("items", [])

            target_id = selected_customer_id
            option_ids = [c.get("customer_id") for c in vm.customer_options if c.get("customer_id")]
            if target_id and target_id not in option_ids:
                try:
                    extra = self.service.get_customer_detail(target_id)
                    if extra and extra.get("customer_id"):
                        vm.customer_options.insert(0, extra)
                        option_ids.insert(0, extra["customer_id"])
                except APIClientError:
                    target_id = None

            if not target_id and option_ids:
                target_id = option_ids[0]

            vm.selected_customer_id = target_id
            if target_id:
                vm.customer_detail = self.service.get_customer_detail(target_id)
                vm.raw_graph = self.service.get_customer_graph(target_id, seed=seed)
                events_resp = self.service.get_customer_events(target_id, seed=seed)
                vm.events = events_resp.items
                vm.events_provenance = events_resp.provenance
                try:
                    vm.actions = self.service.get_ranked_actions(target_id)
                except APIClientError:
                    vm.actions = []

        except UnauthorizedError as exc:
            vm.unauthorized = True
            vm.error_message = str(exc)
        except APIClientError as exc:
            vm.error_message = str(exc)

        return vm

    def build_filtered_graph(
        self,
        raw_graph: CustomerGraphResponse | None,
        *,
        customer_detail: dict[str, Any] | None = None,
        horizon: str = "All Simulated (30D)",
        relation_filter: str = "All Relations",
        search: str = "",
    ) -> tuple[nx.Graph, GraphTopologySummary, dict[str, NodeMetrics]]:
        graph = nx.Graph()
        if raw_graph is None or not raw_graph.nodes:
            summary = GraphTopologySummary(networkx_version=nx.__version__)
            return graph, summary, {}

        # Determine event time cutoff relative to latest simulated event timestamp
        event_times = [
            _parse_iso(n.timestamp)
            for n in raw_graph.nodes
            if n.kind == "event" and _parse_iso(n.timestamp) is not None
        ]
        max_dt = max(event_times) if event_times else None
        cutoff: datetime | None = None
        if max_dt is not None:
            if horizon == "Last 14 Days":
                cutoff = max_dt - timedelta(days=14)
            elif horizon == "Last 7 Days":
                cutoff = max_dt - timedelta(days=7)

        allowed_events: set[str] = set()
        for n in raw_graph.nodes:
            if n.kind == "event":
                if cutoff is None:
                    allowed_events.add(n.id)
                else:
                    dt = _parse_iso(n.timestamp)
                    if dt is not None and dt >= cutoff:
                        allowed_events.add(n.id)

        node_by_id = {n.id: n for n in raw_graph.nodes}

        # Add customer and filtered events first
        for n in raw_graph.nodes:
            if n.kind == "customer" or (n.kind == "event" and n.id in allowed_events):
                graph.add_node(
                    n.id,
                    kind=n.kind,
                    provenance=n.provenance or "",
                    event_type=n.event_type or "",
                    timestamp=n.timestamp or "",
                )

        # Add edges matching horizon & relation filter
        for edge in raw_graph.edges:
            if relation_filter == "has_event (Customer → Events)" and edge.relation != "has_event":
                continue
            if relation_filter == "illustrates (Events → Indicators)" and edge.relation != "illustrates":
                continue

            src = node_by_id.get(edge.source)
            dst = node_by_id.get(edge.target)
            if src is None or dst is None:
                continue
            if src.kind == "event" and src.id not in allowed_events:
                continue
            if dst.kind == "event" and dst.id not in allowed_events:
                continue

            for node_obj in (src, dst):
                if node_obj.id not in graph:
                    graph.add_node(
                        node_obj.id,
                        kind=node_obj.kind,
                        provenance=node_obj.provenance or "",
                        event_type=node_obj.event_type or "",
                        timestamp=node_obj.timestamp or "",
                    )
            graph.add_edge(edge.source, edge.target, relation=edge.relation)

        # Optional subgraph filter for Hubs Only (degree >= 2)
        if relation_filter == "Hubs Only (Degree ≥ 2)" and graph.number_of_nodes() > 0:
            keep = {
                n for n, deg in graph.degree()
                if deg >= 2 or graph.nodes[n].get("kind") == "customer"
            }
            graph = graph.subgraph(keep).copy()

        # Optional text search isolation (keeps matching nodes and their immediate neighbors)
        q = (search or "").strip().lower()
        if q and graph.number_of_nodes() > 0:
            matches = {
                n for n, d in graph.nodes(data=True)
                if q in n.lower()
                or q in str(d.get("event_type", "")).lower()
                or q in str(d.get("kind", "")).lower()
            }
            if matches:
                expanded = set(matches)
                for m in matches:
                    expanded.update(graph.neighbors(m))
                graph = graph.subgraph(expanded).copy()

        # Compute real NetworkX metrics
        deg_cent = nx.degree_centrality(graph) if graph.number_of_nodes() > 0 else {}
        btw_cent = nx.betweenness_centrality(graph) if graph.number_of_nodes() > 1 else {n: 0.0 for n in graph.nodes()}
        density = float(nx.density(graph)) if graph.number_of_nodes() > 1 else 0.0

        features = (customer_detail or {}).get("features") or {}
        metrics_map: dict[str, NodeMetrics] = {}
        event_count = 0
        indicator_count = 0
        top_ind_id = None
        top_ind_label = None
        top_ind_deg = -1.0

        for n, attrs in graph.nodes(data=True):
            kind = attrs.get("kind", "")
            if kind == "event":
                event_count += 1
            elif kind == "indicator":
                indicator_count += 1

            dc = float(deg_cent.get(n, 0.0))
            bc = float(btw_cent.get(n, 0.0))
            label = _node_display_label(n, attrs)
            ind_feat = n.replace("indicator:", "") if kind == "indicator" else None
            feat_val = features.get(ind_feat) if ind_feat else None

            if kind == "indicator" and dc > top_ind_deg:
                top_ind_deg = dc
                top_ind_id = n
                top_ind_label = label

            metrics_map[n] = NodeMetrics(
                node_id=n,
                label=label,
                kind=kind,
                degree=int(graph.degree(n)),
                degree_centrality=round(dc, 4),
                betweenness_centrality=round(bc, 4),
                neighbors=sorted(list(graph.neighbors(n))),
                provenance=attrs.get("provenance"),
                event_type=attrs.get("event_type") or None,
                timestamp=attrs.get("timestamp") or None,
                indicator_feature=ind_feat,
                feature_value=feat_val,
            )

        summary = GraphTopologySummary(
            node_count=graph.number_of_nodes(),
            edge_count=graph.number_of_edges(),
            event_count=event_count,
            indicator_count=indicator_count,
            density=round(density, 4),
            top_indicator_node=top_ind_id,
            top_indicator_label=top_ind_label,
            top_indicator_degree=round(top_ind_deg, 4) if top_ind_id is not None else None,
            has_edge_weights=False,
            networkx_version=nx.__version__,
        )
        return graph, summary, metrics_map

    def compute_layout(self, graph: nx.Graph, layout_engine: str) -> dict[str, tuple[float, float]]:
        if graph.number_of_nodes() == 0:
            return {}

        if layout_engine == "Radial Tree":
            pos: dict[str, tuple[float, float]] = {}
            customers = [n for n, d in graph.nodes(data=True) if d.get("kind") == "customer"]
            events = sorted([n for n, d in graph.nodes(data=True) if d.get("kind") == "event"])
            indicators = sorted([n for n, d in graph.nodes(data=True) if d.get("kind") == "indicator"])

            for idx, n in enumerate(customers):
                pos[n] = (0.0 + idx * 0.2, 0.0)
            for idx, n in enumerate(events):
                angle = (2.0 * math.pi * idx) / max(1, len(events))
                pos[n] = (1.0 * math.cos(angle), 1.0 * math.sin(angle))
            for idx, n in enumerate(indicators):
                angle = (2.0 * math.pi * idx) / max(1, len(indicators)) + 0.35
                pos[n] = (1.95 * math.cos(angle), 1.95 * math.sin(angle))
            return pos

        if layout_engine == "Hierarchical DAG":
            pos = {}
            customers = [n for n, d in graph.nodes(data=True) if d.get("kind") == "customer"]
            events = sorted([n for n, d in graph.nodes(data=True) if d.get("kind") == "event"])
            indicators = sorted([n for n, d in graph.nodes(data=True) if d.get("kind") == "indicator"])

            for col_x, group in ((0.0, customers), (1.0, events), (2.0, indicators)):
                count = max(1, len(group))
                for idx, n in enumerate(group):
                    y = 0.0 if count == 1 else 1.0 - (2.0 * idx) / (count - 1)
                    pos[n] = (col_x, y)
            return pos

        raw_pos = nx.spring_layout(graph, seed=42, k=0.75)
        return {n: (float(coords[0]), float(coords[1])) for n, coords in raw_pos.items()}

    def export_graphml(self, graph: nx.Graph) -> str:
        if graph.number_of_nodes() == 0:
            return ""
        return "\n".join(nx.generate_graphml(graph))

    def export_graph_json(self, graph: nx.Graph, summary: GraphTopologySummary) -> str:
        payload = {
            "summary": summary.model_dump(),
            "nodes": [{"id": n, **d} for n, d in graph.nodes(data=True)],
            "edges": [{"source": a, "target": b, **d} for a, b, d in graph.edges(data=True)],
        }
        return json.dumps(payload, indent=2, default=str)

    def trigger_five_agent_analysis(self, customer_id: str) -> tuple[bool, str, dict[str, Any] | None]:
        try:
            res = self.service.analyze_customer(customer_id)
            run_id = str(res.get("run_id", ""))[:8]
            status = res.get("status", "submitted")
            recs = len(res.get("recommendations", []) or [])
            return (
                True,
                f"5-Agent workflow completed for {customer_id} (Run {run_id} · Status: {status} · {recs} recommendations proposed).",
                res,
            )
        except ForbiddenError as exc:
            return False, f"Permission denied: {exc}", None
        except APIClientError as exc:
            return False, f"Workflow failed for {customer_id}: {exc}", None
