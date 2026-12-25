import json
import sys
from pathlib import Path

from backend.services.persistence import MonitoringPersistence
from visionguard.compliance_reporting import MonitoringStatistics


def finalize_failed_monitoring(
    persistence: MonitoringPersistence,
    stats: MonitoringStatistics,
    *,
    report_path: Path,
    active_before_end: int | None,
    summary: dict | None,
    error: BaseException,
    interrupted: bool = False,
) -> None:
    """
    Attempt safe session termination after an error.

    Do not suppress the original monitoring exception.
    """

    engine = persistence.engine

    status = "interrupted" if interrupted else "failed"

    end_reason = (
        "keyboard_interrupt"
        if interrupted
        else "processing_error"
    )

    try:
        if active_before_end is None:
            active_before_end = len(engine.active_incidents)

        engine.end_session()

        failed_summary = {
            "source": persistence.source_label,
            "model": persistence.model_file,
            "inference_size": persistence.inference_size,
            **(summary or {}),
            **stats.build_summary(
                engine,
                active_before_end,
            ),
            "session_end_reason": end_reason,
            "monitoring_status": status,
            "error_type": type(error).__name__,
        }

    except Exception as cleanup_error:
        print(
            "[CLEANUP ERROR]",
            type(cleanup_error).__name__,
            file=sys.stderr,
        )
        return

    try:
        failed_summary["database_persistence_status"] = "persisted"

        persistence.finish(
            failed_summary,
            end_reason=end_reason,
            status=status,
        )

    except Exception as database_error:
        failed_summary["database_persistence_status"] = (
            "failed_or_unconfirmed"
        )

        print(
            "[DATABASE CLEANUP ERROR]",
            type(database_error).__name__,
            file=sys.stderr,
        )

    try:
        report_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        report_path.write_text(
            json.dumps(failed_summary, indent=4),
            encoding="utf-8",
        )

    except Exception as report_error:
        print(
            "[REPORT ERROR]",
            type(report_error).__name__,
            file=sys.stderr,
        )