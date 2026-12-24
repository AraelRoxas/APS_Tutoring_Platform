from copy import deepcopy
from datetime import datetime

from models.tutoring_session import (
    get_current_timestamp,
    get_phase_name,
    validate_tutoring_session,
)

from repositories.student_repository import (
    load_student,
    validate_student_directory,
)

from repositories.tutoring_repository import (
    TUTORING_LOCK,
    load_all_tutoring_sessions,
    load_tutoring_session,
    save_tutoring_session,
)

from services.tutoring_session_service import (
    FINAL_TUTORING_PHASE,
    validate_tutoring_student,
    validate_tutoring_history,
    determine_next_phase,
    get_tutoring_progress,
    get_tutoring_session_title,
    start_or_resume_tutoring_session,
)

from services.tutoring_report_service import (
    save_feedback_excel,
    save_summary_pdf,
)

# ==========================================
# Get Next Tutoring Stage
# ==========================================

def get_next_tutoring_stage(student: dict) -> dict:

    with TUTORING_LOCK:

        sessions = load_all_tutoring_sessions(student)

        validate_tutoring_history(sessions)

        next_phase = determine_next_phase(sessions)

        latest = sessions[-1] if sessions else None

        has_active_session = (
            latest is not None
            and latest["session_info"]["status"] == "in_progress"
        )

        if next_phase is None:
            action = "completed"

        elif has_active_session:
            action = "resume"

        elif latest is None:
            action = "start"

        elif latest["session_info"]["phase_completed"] is False:
            action = "repeat"

        else:
            action = "advance"

        if next_phase is None:
            next_session_number = None

        elif has_active_session:
            next_session_number = latest[
                "session_info"
            ]["session_number"]

        else:
            next_session_number = len(sessions) + 1

        return {
            "action": action,
            "next_phase": next_phase,
            "next_phase_name": (
                get_phase_name(next_phase)
                if next_phase is not None
                else None
            ),
            "next_session_number": next_session_number,
            "has_active_session": has_active_session,
            "all_phases_completed": next_phase is None,
        }


# ==========================================
# Get Lifecycle Statistics
# ==========================================

def get_tutoring_lifecycle_statistics(
    student: dict
) -> dict:

    with TUTORING_LOCK:

        progress = get_tutoring_progress(student)

        sessions = load_all_tutoring_sessions(student)

        completed_sessions = [
            session
            for session in sessions
            if session["session_info"]["status"] == "completed"
        ]

        total_duration = sum(
            session["session_info"]["duration_minutes"]
            for session in completed_sessions
        )

        feedback_count = sum(
            session["outputs"]["feedback_excel"] is not None
            for session in completed_sessions
        )

        summary_count = sum(
            session["outputs"]["summary_pdf"] is not None
            for session in completed_sessions
        )

        pending_reports = []

        for session in completed_sessions:

            missing_outputs = [
                field
                for field in ("feedback_excel", "summary_pdf")
                if session["outputs"][field] is None
            ]

            if missing_outputs:

                pending_reports.append({
                    "session_number": session[
                        "session_info"
                    ]["session_number"],
                    "missing_outputs": missing_outputs,
                })

        return {
            **progress,
            "total_duration_minutes": total_duration,
            "feedback_excel_count": feedback_count,
            "summary_pdf_count": summary_count,
            "pending_report_sessions": pending_reports,
            "pending_report_session_count": len(
                pending_reports
            ),
        }


# ==========================================
# Get Lifecycle Context
# ==========================================

def get_tutoring_lifecycle_context(
    student: dict
) -> dict:

    with TUTORING_LOCK:

        student_dir = validate_student_directory(student)

        current_student = load_student(student_dir)

        sessions = load_all_tutoring_sessions(
            current_student
        )

        validate_tutoring_history(sessions)

        latest = sessions[-1] if sessions else None

        active_session = (
            latest
            if latest is not None
            and latest["session_info"]["status"] == "in_progress"
            else None
        )

        statistics = get_tutoring_lifecycle_statistics(
            current_student
        )

        next_stage = get_next_tutoring_stage(
            current_student
        )

        return {
            "student": current_student,
            "statistics": statistics,
            "next_stage": next_stage,
            "active_session": active_session,
            "latest_session": latest,
            "session_history": sessions,
            "can_start_or_resume": (
                current_student["status"] == "in_progress"
                and not statistics["all_phases_completed"]
            ),
            "session_title": (
                get_tutoring_session_title(
                    current_student,
                    active_session,
                )
                if active_session is not None
                else None
            ),
        }


# ==========================================
# Start or Resume Tutoring
# ==========================================

def enter_tutoring_workspace(
    student: dict,
    target_language: str = "en",
) -> dict:

    with TUTORING_LOCK:

        current_student = validate_tutoring_student(
            student
        )

        return start_or_resume_tutoring_session(

            student=current_student,

            target_language=target_language,

        )

# ==========================================
# Calculate Session Duration
# ==========================================

def calculate_session_duration(
    started_at: str,
    ended_at: str
) -> int:

    start = datetime.fromisoformat(
        started_at.replace("Z", "+00:00")
    )

    end = datetime.fromisoformat(
        ended_at.replace("Z", "+00:00")
    )

    if start.tzinfo is None or end.tzinfo is None:

        raise ValueError(
            "Session timestamps must contain timezone information."
        )

    if end < start:

        raise ValueError(
            "Session end time cannot be earlier "
            "than its start time."
        )

    return int(
        (end - start).total_seconds() // 60
    )


# ==========================================
# Get Student Tutoring Synchronization Data
# ==========================================

def synchronize_student_tutoring_status(
    student: dict
) -> dict:

    with TUTORING_LOCK:

        student_dir = validate_student_directory(student)

        current_student = load_student(student_dir)

        progress = get_tutoring_progress(
            current_student
        )

        completed_phases = progress[
            "completed_phases"
        ]

        completed_stage = (
            max(completed_phases)
            if completed_phases
            else None
        )

        all_completed = progress[
            "all_phases_completed"
        ]

        # Build a synchronization result without
        # modifying legacy student records or
        # moving the student directory.

        return {
            "student_id": current_student["student_id"],
            "current_status": current_student["status"],
            "completed_stage": completed_stage,
            "tutoring_count": progress["completed_sessions"],
            "all_phases_completed": all_completed,
            "recommended_status": (
                "completed"
                if all_completed
                else "in_progress"
            ),
            "requires_status_update": (
                all_completed
                and current_student["status"] == "in_progress"
            ),
            "persisted": False,
        }




# ==========================================
# Complete Tutoring Session
# ==========================================

def complete_tutoring_session(
    student: dict,
    session_number: int,
    expected_session: dict,
    phase_completed: bool,
    phase_comment: str = "",
) -> dict:

    with TUTORING_LOCK:

        current_student = validate_tutoring_student(
            student
        )

        existing = load_tutoring_session(
            student=current_student,
            session_number=session_number,
        )

        if existing is None:
            raise FileNotFoundError(
                "Tutoring session does not exist."
            )

        if existing["session_info"]["status"] != "in_progress":
            raise ValueError(
                "This tutoring session has already been completed."
            )

        if existing != expected_session:
            raise RuntimeError(
                "Tutoring session has changed. "
                "Reload it before completing."
            )

        # Create the completed session.

        candidate = deepcopy(existing)

        info = candidate["session_info"]

        ended_at = get_current_timestamp()

        duration = calculate_session_duration(
            started_at=info["started_at"],
            ended_at=ended_at,
        )

        info["status"] = "completed"
        info["phase_completed"] = phase_completed
        info["phase_comment"] = phase_comment
        info["ended_at"] = ended_at
        info["duration_minutes"] = duration

        # Preserve structural validation only.

        validate_tutoring_session(candidate)

        sessions = load_all_tutoring_sessions(
            current_student
        )

        candidate_history = [
            candidate
            if item["session_id"] == candidate["session_id"]
            else item
            for item in sessions
        ]

        validate_tutoring_history(
            candidate_history
        )

        # Save the completed session.

        saved_session = save_tutoring_session(
            student=current_student,
            session=candidate,
            expected_session=existing,
        )

        # Generate reports independently.

        post_completion_errors = []

        reports = {
            "feedback_excel": None,
            "summary_pdf": None,
        }

        report_errors = {}

        report_generators = {
            "feedback_excel": save_feedback_excel,
            "summary_pdf": save_summary_pdf,
        }

        for report_type, generator in (
            report_generators.items()
        ):

            try:

                result = generator(
                    student=current_student,
                    session_number=session_number,
                )

                # Preserve the latest session outputs.

                saved_session = result["session"]

                reports[report_type] = {
                    "reference": result["reference"],
                    "filename": result["filename"],
                    "mime": result["mime"],
                    "size_bytes": result["size_bytes"],
                }

            except Exception as exc:

                report_errors[report_type] = str(exc)

                post_completion_errors.append(
                    f"{report_type}: {exc}"
                )

        reports_pending = bool(report_errors)

        # Update derived tutoring progress.

        synchronization = None
        statistics = None
        next_stage = None

        try:

            synchronization = (
                synchronize_student_tutoring_status(
                    current_student
                )
            )

            statistics = get_tutoring_lifecycle_statistics(
                current_student
            )

            next_stage = get_next_tutoring_stage(
                current_student
            )

        except Exception as exc:

            post_completion_errors.append(
                str(exc)
            )

        return {

            "success": True,

            "session_completed": True,

            "session": saved_session,

            "student": current_student,

            "session_number": session_number,

            "phase": info["phase"],

            "phase_completed": phase_completed,

            "duration_minutes": duration,

            "all_phases_completed": (
                info["phase"] == FINAL_TUTORING_PHASE
                and phase_completed is True
            ),

            "student_synchronization": synchronization,

            "statistics": statistics,

            "next_stage": next_stage,

            "reports": reports,

            "report_errors": report_errors,

            "reports_pending": reports_pending,

            "warnings": [],

            "post_completion_errors": post_completion_errors,

        }
