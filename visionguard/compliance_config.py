
from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True, slots=True)
class ComplianceConfig:
    """
    Configurable temporal thresholds for PPE compliance.

    All durations are expressed in seconds.

    These values are engineering defaults, not validated
    occupational safety thresholds.
    """

    missing_confirmation_seconds: float = 2.0

    recovery_confirmation_seconds: float = 1.0

    incident_cooldown_seconds: float = 10.0

    stale_worker_timeout_seconds: float = 5.0

    max_evidence_gap_seconds: float = 0.5

    def __post_init__(self) -> None:
        """Validate configuration values."""

        positive_fields = (
            "missing_confirmation_seconds",
            "recovery_confirmation_seconds",
            "stale_worker_timeout_seconds",
            "max_evidence_gap_seconds",
        )

        for field_name in positive_fields:
            value = getattr(self, field_name)

            if not isfinite(value) or value <= 0:
                raise ValueError(
                    f"{field_name} must be finite and greater than zero"
                )

        cooldown = self.incident_cooldown_seconds

        if not isfinite(cooldown) or cooldown < 0:
            raise ValueError(
                "incident_cooldown_seconds must be finite "
                "and non-negative"
            )

        if (
            self.max_evidence_gap_seconds
            >= self.stale_worker_timeout_seconds
        ):
            raise ValueError(
                "max_evidence_gap_seconds must be less than "
                "stale_worker_timeout_seconds"
            )
