"""Navigation configuration matching AURA sidebar and existing pages."""
from dataclasses import dataclass


@dataclass(frozen=True)
class NavItem:
    key: str
    label: str
    icon: str
    legacy_page: str


NAV_ITEMS: list[NavItem] = [
    NavItem(key="dashboard", label="Dashboard", icon="dashboard", legacy_page="Overview"),
    NavItem(key="customers", label="Customers", icon="group", legacy_page="Customers"),
    NavItem(key="churn_history", label="Churn History", icon="history", legacy_page="History & activity"),
    NavItem(key="causal_explorer", label="Causal Explorer", icon="account_tree", legacy_page="Causal explorer"),
    NavItem(key="retention_actions", label="Retention Actions", icon="bolt", legacy_page="Retention center"),
    NavItem(key="agent_control", label="Agent Control Center", icon="smart_toy", legacy_page="Customer profile"),
    NavItem(key="federated_learning", label="Federated Learning", icon="hub", legacy_page="Datasets"),
    NavItem(key="reports", label="Reports", icon="assessment", legacy_page="Reports"),
    NavItem(key="settings", label="Settings", icon="settings", legacy_page="Settings"),
]

NAV_BY_KEY: dict[str, NavItem] = {item.key: item for item in NAV_ITEMS}
NAV_BY_LABEL: dict[str, NavItem] = {item.label: item for item in NAV_ITEMS}
