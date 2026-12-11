"""Validation helpers for dashboard data consistency."""
from frontend.utils.exceptions import DataConsistencyError


def validate_risk_distribution_sum(
    distribution: dict[str, int],
    expected_total: int,
) -> None:
    """Validate that the sum of risk category counts equals expected_total."""
    actual_sum = sum(int(v) for v in distribution.values())
    if actual_sum != expected_total:
        raise DataConsistencyError(
            f"Risk distribution sum ({actual_sum}) does not match total analyzed customers ({expected_total})."
        )
