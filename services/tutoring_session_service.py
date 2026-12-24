
from copy import deepcopy
from uuid import uuid4

from models.tutoring_session import (
    TUTORING_PHASES,
    TUTORING_LANGUAGES,
    create_tutoring_session,
    validate_tutoring_session,
)

from models.preparation_progress import (
    TARGET_LANGUAGES,
)

from repositories.student_repository import (
    load_all_students,
    load_student,
    validate_student_directory,
)

from repositories.tutoring_repository import (
    TUTORING_LOCK,
    load_all_tutoring_sessions,
    load_tutoring_session,
    get_active_tutoring_session,
    create_tutoring_session_record,
    save_tutoring_session,
)

from repositories.preparation_repository import (
    load_or_create_preparation_progress,
    load_preparation_progress,
)

from repositories.tutoring_assessment_rule_repository import (
    get_current_session_assessment_rules,
    get_session_assessment_rules,
)


# ==========================================
# Constants
# ==========================================

FIRST_TUTORING_PHASE = min(TUTORING_PHASES)

FINAL_TUTORING_PHASE = max(TUTORING_PHASES)

TOTAL_TUTORING_PHASES = len(TUTORING_PHASES)


# ==========================================
# Get Available Tutoring Students
# ==========================================

def get_available_tutoring_students() -> list:

    students = load_all_students()

    available_students = [

        student

        for student in students

        if student.get("status") == "in_progress"

    ]

    return sorted(
        available_students,
        key=lambda student: (
            student.get("name", ""),
            student.get("student_code") or ""
        )
    )


# ==========================================
# Validate Tutoring Student
# ==========================================

def validate_tutoring_student(
    student: dict
) -> dict:

    student_dir = validate_student_directory(
        student
    )

    current_student = load_student(
        student_dir
    )

    if current_student["status"] != "in_progress":

        raise ValueError(
            "Only in-progress students can "
            "enter the tutoring workspace."
        )

    return current_student


# ==========================================
# Validate Tutoring History
# ==========================================

def validate_tutoring_history(
    sessions: list
) -> bool:

    expected_number = 1

    expected_phase = FIRST_TUTORING_PHASE

    active_session_found = False

    all_phases_completed = False

    session_ids = set()

    student_id = None

    for session in sessions:

        validate_tutoring_session(
            session
        )

        info = session["session_info"]

        if student_id is None:

            student_id = session["student_id"]

        elif session["student_id"] != student_id:

            raise ValueError(
                "Tutoring history contains "
                "different student identities."
            )

        if session["session_id"] in session_ids:

            raise ValueError(
                "Duplicate tutoring session ID."
            )

        session_ids.add(
            session["session_id"]
        )

        if active_session_found:

            raise ValueError(
                "A session exists after an "
                "unfinished tutoring session."
            )

        if all_phases_completed:

            raise ValueError(
                "A session exists after all "
                "tutoring phases were completed."
            )

        if info["session_number"] != expected_number:

            raise ValueError(
                f"Invalid tutoring session sequence. "
                f"Expected session {expected_number}."
            )

        if info["phase"] != expected_phase:

            raise ValueError(
                f"Invalid tutoring phase sequence. "
                f"Expected phase {expected_phase}."
            )

        if info["status"] == "in_progress":

            active_session_found = True

        elif info["status"] == "completed":

            if info["phase_completed"] is True:

                if info["phase"] == FINAL_TUTORING_PHASE:

                    all_phases_completed = True

                else:

                    expected_phase += 1

        expected_number += 1

    return True


# ==========================================
# Determine Next Tutoring Phase
# ==========================================

def determine_next_phase(
    sessions: list
) -> int | None:

    validate_tutoring_history(
        sessions
    )

    if not sessions:

        return FIRST_TUTORING_PHASE

    latest_session = sessions[-1]

    info = latest_session["session_info"]

    current_phase = info["phase"]

    # Resume the current phase if the
    # latest session is still active.

    if info["status"] == "in_progress":

        return current_phase

    # Repeat the same phase if its
    # learning objectives were not achieved.

    if info["phase_completed"] is False:

        return current_phase

    # All tutoring phases are completed.

    if current_phase == FINAL_TUTORING_PHASE:

        return None

    return current_phase + 1


# ==========================================
# Get Tutoring Progress
# ==========================================

def get_tutoring_progress(
    student: dict
) -> dict:

    with TUTORING_LOCK:

        sessions = load_all_tutoring_sessions(
            student
        )

        validate_tutoring_history(
            sessions
        )

        completed_sessions = [

            session

            for session in sessions

            if session["session_info"]["status"]
            == "completed"

        ]

        completed_phases = sorted({

            session["session_info"]["phase"]

            for session in completed_sessions

            if session["session_info"]["phase_completed"]
            is True

        })

        active_session = next(

            (
                session

                for session in sessions

                if session["session_info"]["status"]
                == "in_progress"
            ),

            None
        )

        current_phase = determine_next_phase(
            sessions
        )

        phase_progress = []

        for phase in sorted(TUTORING_PHASES):

            if phase in completed_phases:

                status = "completed"

            elif phase == current_phase:

                status = "current"

            else:

                status = "pending"

            phase_sessions = [

                session

                for session in sessions

                if session["session_info"]["phase"]
                == phase

            ]

            phase_progress.append({

                "phase": phase,

                "name": TUTORING_PHASES[
                    phase
                ]["name"],

                "name_en": TUTORING_PHASES[
                    phase
                ]["name_en"],

                "status": status,

                "session_count": len(
                    phase_sessions
                ),

                "completed_session_count": sum(

                    session["session_info"]["status"]
                    == "completed"

                    for session in phase_sessions

                ),

            })

        completed_phase_count = len(
            completed_phases
        )

        return {

            "student_id": student["student_id"],

            "total_sessions": len(sessions),

            "completed_sessions": len(
                completed_sessions
            ),

            "completed_phases": completed_phases,

            "completed_phase_count": (
                completed_phase_count
            ),

            "total_phases": TOTAL_TUTORING_PHASES,

            "current_phase": current_phase,

            "phase_completion_rate": round(
                completed_phase_count
                / TOTAL_TUTORING_PHASES
                * 100,
                2
            ),

            "has_active_session": (
                active_session is not None
            ),

            "active_session_number": (

                active_session["session_info"][
                    "session_number"
                ]

                if active_session is not None

                else None

            ),

            "all_phases_completed": (
                completed_phase_count
                == TOTAL_TUTORING_PHASES
            ),

            "phase_progress": phase_progress,

        }


# ==========================================
# Generate Session ID
# ==========================================

def generate_session_id() -> str:

    return f"TS{uuid4().hex.upper()}"


# ==========================================
# Get Tutoring Session Title
# ==========================================

def get_tutoring_session_title(
    student: dict,
    session: dict
) -> str:

    if session["student_id"] != student["student_id"]:

        raise ValueError(
            "Tutoring session student ID "
            "does not match."
        )

    student_name = student["name"]

    session_number = session[
        "session_info"
    ]["session_number"]

    return (
        f"{student_name}"
        f"第{session_number}次APS专业辅导"
    )


# ==========================================
# Validate Session Bindings
# ==========================================

def validate_session_bindings(
    session: dict
) -> dict:

    validate_tutoring_session(
        session
    )

    assessment_rules = (
        get_session_assessment_rules(
            session
        )
    )

    if assessment_rules is None:

        raise ValueError(
            "Assessment rules are missing."
        )

    return {

        "assessment_rules": assessment_rules,

    }


# ==========================================
# Start Tutoring Session
# ==========================================

def start_tutoring_session(
    student: dict,
    target_language: str = "en",
) -> dict:

    with TUTORING_LOCK:

        current_student = validate_tutoring_student(
            student
        )

        if target_language not in TARGET_LANGUAGES:

            raise ValueError(
                "Target language must be "
                "English or German."
            )

        sessions = load_all_tutoring_sessions(
            current_student
        )

        validate_tutoring_history(
            sessions
        )

        if any(

            session["session_info"]["status"]
            == "in_progress"

            for session in sessions

        ):

            raise ValueError(
                "An unfinished tutoring session "
                "already exists. Resume it first."
            )

        phase = determine_next_phase(
            sessions
        )

        if phase is None:

            raise ValueError(
                "All tutoring phases have "
                "already been completed."
            )

        session_number = len(sessions) + 1

        # Preserve the student's existing
        # target examination language.

        existing_progress = load_preparation_progress(
            current_student
        )

        if existing_progress is not None:

            target_language = existing_progress[
                "target_language"
            ]

        # Determine the primary session language.

        language = (

            target_language

            if phase == FINAL_TUTORING_PHASE

            else "zh"

        )

        if language not in TUTORING_LANGUAGES:

            raise ValueError(
                "Invalid tutoring session language."
            )

        # Archive and bind the current
        # assessment rules.

        assessment_rules = (
            get_current_session_assessment_rules()
        )

        # Initialize preparation progress
        # only when starting a session.

        progress = (
            load_or_create_preparation_progress(

                student=current_student,

                target_language=target_language,

            )
        )

        if progress["target_language"] != target_language:

            raise RuntimeError(
                "The target language has changed. "
                "Reload the student before continuing."
            )

        # Create the session data model.

        session = create_tutoring_session(

            session_id=generate_session_id(),

            student_id=current_student[
                "student_id"
            ],

            session_number=session_number,

            phase=phase,

            language=language,

        )

        # Bind assessment rules version.

        session["assessment_metadata"][
            "rules_version"
        ] = assessment_rules["rules_version"]

        # Validate the complete candidate
        # before creating the persistent record.

        validate_tutoring_session(
            session
        )

        validate_session_bindings(
            session
        )

        saved_session = (
            create_tutoring_session_record(

                student=current_student,

                session=session,

            )
        )

        return saved_session


# ==========================================
# Resume Tutoring Session
# ==========================================

def resume_tutoring_session(
    student: dict
) -> dict:

    with TUTORING_LOCK:

        current_student = validate_tutoring_student(
            student
        )

        sessions = load_all_tutoring_sessions(
            current_student
        )

        validate_tutoring_history(
            sessions
        )

        active_session = (
            get_active_tutoring_session(
                current_student
            )
        )

        if active_session is None:

            raise ValueError(
                "No unfinished tutoring session "
                "was found."
            )

        # Validate the original assessment
        # rules version.

        validate_session_bindings(
            active_session
        )

        progress = load_preparation_progress(
            current_student
        )

        if progress is None:

            raise FileNotFoundError(
                "Preparation progress is missing. "
                "Restore the preparation record "
                "before resuming the session."
            )

        return active_session


# ==========================================
# Start or Resume Tutoring Session
# ==========================================

def start_or_resume_tutoring_session(
    student: dict,
    target_language: str = "en",
) -> dict:

    with TUTORING_LOCK:

        current_student = validate_tutoring_student(
            student
        )

        active_session = (
            get_active_tutoring_session(
                current_student
            )
        )

        if active_session is not None:

            session = resume_tutoring_session(
                current_student
            )

            action = "resumed"

        else:

            session = start_tutoring_session(

                student=current_student,

                target_language=target_language,

            )

            action = "created"

        bindings = validate_session_bindings(
            session
        )

        progress = load_preparation_progress(
            current_student
        )

        return {

            "action": action,

            "student": current_student,

            "session": session,

            "session_title": (
                get_tutoring_session_title(

                    current_student,

                    session,

                )
            ),

            "assessment_rules": bindings[
                "assessment_rules"
            ],

            "preparation_progress": progress,

            "tutoring_progress": (
                get_tutoring_progress(
                    current_student
                )
            ),

        }


# ==========================================
# Validate Active Session Update
# ==========================================

def validate_active_session_update(
    existing: dict,
    candidate: dict
) -> None:

    existing_info = existing[
        "session_info"
    ]

    candidate_info = candidate[
        "session_info"
    ]

    if existing_info["status"] != "in_progress":

        raise ValueError(
            "Only active tutoring sessions "
            "can be updated."
        )

    if candidate_info["status"] != "in_progress":

        raise ValueError(
            "Use the tutoring completion service "
            "to finish a session."
        )

    if (
        existing_info["language"]
        != candidate_info["language"]
    ):

        raise ValueError(
            "The primary session language "
            "cannot be changed through "
            "the normal save interface."
        )

    # Preserve historical teaching records.
    # New sessions must not introduce them.

    if (
        ("teaching_record" in existing)
        != ("teaching_record" in candidate)
    ):

        raise ValueError(
            "Cannot add or remove a legacy "
            "teaching record."
        )

    if (
        existing.get("teaching_record")
        != candidate.get("teaching_record")
    ):

        raise ValueError(
            "Cannot modify a legacy "
            "teaching record."
        )

    # Protect the bound assessment rules.

    if (

        existing["assessment_metadata"][
            "rules_version"
        ]

        != candidate["assessment_metadata"][
            "rules_version"
        ]

    ):

        raise ValueError(
            "Cannot change the assessment "
            "rules version of an active session."
        )

# ==========================================
# Save Active Tutoring Session
# ==========================================

def save_active_tutoring_session(
    student: dict,
    session: dict,
    expected_session: dict
) -> dict:

    with TUTORING_LOCK:

        current_student = validate_tutoring_student(
            student
        )

        candidate = deepcopy(
            session
        )

        validate_tutoring_session(
            candidate
        )

        if (

            candidate["student_id"]

            != current_student["student_id"]

        ):

            raise ValueError(
                "Tutoring session student ID "
                "does not match."
            )

        session_number = candidate[
            "session_info"
        ]["session_number"]

        existing = load_tutoring_session(
            student=current_student,
            session_number=session_number
        )

        if existing is None:

            raise FileNotFoundError(
                "Tutoring session does not exist."
            )

        if existing != expected_session:

            raise RuntimeError(
                "Tutoring session has changed. "
                "Reload it before saving."
            )

        validate_active_session_update(
            existing,
            candidate
        )

        validate_session_bindings(
            candidate
        )

        if existing == candidate:

            return existing

        return save_tutoring_session(

            student=current_student,

            session=candidate,

            expected_session=expected_session,

        )
