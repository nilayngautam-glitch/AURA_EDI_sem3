"""Centralized frontend configuration and risk classification policy."""
import os
from dataclasses import dataclass


# Operational risk thresholds matching backend/ml configuration
RISK_THRESHOLD_MEDIUM = 0.20
RISK_THRESHOLD_HIGH = 0.38
RISK_THRESHOLD_CRITICAL = 0.70


@dataclass(frozen=True)
class RiskClassification:
    label: str
    color: str
    badge_bg: str
    badge_text: str
    badge_border: str


RISK_STYLES: dict[str, RiskClassification] = {
    "Low": RiskClassification(
        label="Low",
        color="#10B981",
        badge_bg="rgba(6, 78, 59, 0.40)",
        badge_text="#A7F3D0",
        badge_border="rgba(16, 185, 129, 0.40)",
    ),
    "Medium": RiskClassification(
        label="Medium",
        color="#22D3EE",
        badge_bg="rgba(3, 181, 211, 0.20)",
        badge_text="#4CD7F6",
        badge_border="rgba(34, 211, 238, 0.40)",
    ),
    "High": RiskClassification(
        label="High",
        color="#F59E0B",
        badge_bg="rgba(120, 53, 15, 0.40)",
        badge_text="#FDE68A",
        badge_border="rgba(245, 158, 11, 0.40)",
    ),
    "Critical": RiskClassification(
        label="Critical",
        color="#EF4444",
        badge_bg="rgba(127, 29, 29, 0.40)",
        badge_text="#FECACA",
        badge_border="rgba(239, 68, 68, 0.40)",
    ),
}


def classify_risk(probability: float) -> RiskClassification:
    """Classify churn probability into Low, Medium, High, or Critical."""
    if probability < 0.0 or probability > 1.0:
        raise ValueError(f"Probability must be between 0.0 and 1.0, got {probability}")
    if probability >= RISK_THRESHOLD_CRITICAL:
        return RISK_STYLES["Critical"]
    if probability >= RISK_THRESHOLD_HIGH:
        return RISK_STYLES["High"]
    if probability >= RISK_THRESHOLD_MEDIUM:
        return RISK_STYLES["Medium"]
    return RISK_STYLES["Low"]


def get_api_base_url() -> str:
    return os.getenv("AURA_API_URL", "http://127.0.0.1:8000").rstrip("/")
