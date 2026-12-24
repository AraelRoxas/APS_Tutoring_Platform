
import json
import re

from copy import deepcopy
from pathlib import Path
from threading import RLock

from models.tutoring_session import (
    validate_tutoring_session,
)

from repositories.student_repository import (
    validate_student_directory,
    write_student_json,
)


# ==========================================
# Constants
# ==========================================

TUTORING_DIRECTORY_NAME = "tutoring"

SESSIONS_DIRECTORY_NAME = "sessions"

REPORTS_DIRECTORY_NAME = "reports"

SESSION_FILENAME_PATTERN = re.compile(
    r"session_(\d{3,})\.json"
)

TUTORING_LOCK = RLock()


# ==========================================
# Validate Session Number
# ==========================================

def validate_session_number(
    session_number: int
) -> None:

    if (
        type(session_number) is not int
        or session_number < 1
    ):

        raise ValueError(
            "Session number must be a positive integer."
        )


# ==========================================
# Validate Storage Path
# ==========================================

def validate_storage_path(
    path: Path,
    parent: Path
) -> Path:

    resolved_path = path.resolve()

    resolved_parent = parent.resolve()

    if not resolved_path.is_relative_to(
        resolved_parent
    ):

        raise ValueError(
            "Invalid tutoring storage path."
        )

    if path.is_symlink():

        raise ValueError(
            "Symbolic links are not allowed "
            "in tutoring storage."
        )

    return path


# ==========================================
# Get Tutoring Directory
# ==========================================

def get_tutoring_directory(
    student: dict
) -> Path:

    student_dir = validate_student_directory(
        student
    )

    tutoring_dir = (
        student_dir
        / TUTORING_DIRECTORY_NAME
    )

    return validate_storage_path(
        tutoring_dir,
        student_dir
    )


# ==========================================
# Get Sessions Directory
# ==========================================

def get_sessions_directory(
    student: dict
) -> Path:

    tutoring_dir = get_tutoring_directory(
        student
    )

    sessions_dir = (
        tutoring_dir
        / SESSIONS_DIRECTORY_NAME
    )

    return validate_storage_path(
        sessions_dir,
        tutoring_dir
    )


# ==========================================
# Get Reports Directory
# ==========================================

def get_reports_directory(
    student: dict
) -> Path:

    tutoring_dir = get_tutoring_directory(
        student
    )

    reports_dir = (
        tutoring_dir
        / REPORTS_DIRECTORY_NAME
    )

    return validate_storage_path(
        reports_dir,
        tutoring_dir
    )


# ==========================================
# Get Session Report Directory
# ==========================================

def get_session_report_directory(
    student: dict,
    session_number: int,
    create: bool = False
) -> Path:

    validate_session_number(
        session_number
    )

    with TUTORING_LOCK:

        reports_dir = get_reports_directory(
            student
        )

        session_report_dir = (
            reports_dir
            / f"session_{session_number:03d}"
        )

        validate_storage_path(
            session_report_dir,
            reports_dir
        )

        if create:

            session = load_tutoring_session(
                student,
                session_number
            )

            if session is None:

                raise FileNotFoundError(
                    "Tutoring session does not exist."
                )

            session_report_dir.mkdir(
                parents=True,
                exist_ok=True
            )

        return session_report_dir


# ==========================================
# Initialize Tutoring Directories
# ==========================================

def initialize_tutoring_directories(
    student: dict
) -> Path:

    with TUTORING_LOCK:

        tutoring_dir = get_tutoring_directory(
            student
        )

        sessions_dir = get_sessions_directory(
            student
        )

        reports_dir = get_reports_directory(
            student
        )

        sessions_dir.mkdir(
            parents=True,
            exist_ok=True
        )

        reports_dir.mkdir(
            parents=True,
            exist_ok=True
        )

        return tutoring_dir


# ==========================================
# Get Tutoring Session Path
# ==========================================

def get_tutoring_session_path(
    student: dict,
    session_number: int
) -> Path:

    validate_session_number(
        session_number
    )

    sessions_dir = get_sessions_directory(
        student
    )

    session_path = (
        sessions_dir
        / f"session_{session_number:03d}.json"
    )

    return validate_storage_path(
        session_path,
        sessions_dir
    )


# ==========================================
# Read Tutoring Session JSON
# ==========================================

def read_tutoring_session_json(
    session_path: Path
) -> dict:

    with session_path.open(
        "r",
        encoding="utf-8"
    ) as file:

        session = json.load(file)

    if not isinstance(session, dict):

        raise ValueError(
            f"Invalid tutoring session data: "
            f"{session_path.name}"
        )

    validate_tutoring_session(
        session
    )

    json.dumps(
        session,
        ensure_ascii=False,
        allow_nan=False
    )

    return session


# ==========================================
# Validate Student Identity
# ==========================================

def validate_session_student_identity(
    student: dict,
    session: dict
) -> None:

    if (
        session.get("student_id")
        != student["student_id"]
    ):

        raise ValueError(
            "Tutoring session student ID "
            "does not match."
        )


# ==========================================
# Validate Session File Identity
# ==========================================

def validate_session_file_identity(
    session_path: Path,
    session: dict
) -> None:

    session_number = session[
        "session_info"
    ]["session_number"]

    expected_filename = (
        f"session_{session_number:03d}.json"
    )

    if session_path.name != expected_filename:

        raise ValueError(
            "Tutoring session number does not "
            "match the filename."
        )


# ==========================================
# Validate Report Reference
# ==========================================

def validate_report_reference(
    student: dict,
    session_number: int,
    field: str,
    reference: str | None,
    require_exists: bool = False
) -> None:

    if reference is None:

        return

    if (
        not isinstance(reference, str)
        or not reference.strip()
    ):

        raise ValueError(
            "Invalid report reference."
        )

    if "\\" in reference or ":" in reference:

        raise ValueError(
            "Report references must use "
            "relative POSIX paths."
        )

    relative_path = Path(reference)

    if (
        relative_path.is_absolute()
        or ".." in relative_path.parts
    ):

        raise ValueError(
            "Invalid relative report path."
        )

    student_dir = validate_student_directory(
        student
    )

    report_dir = get_session_report_directory(
        student,
        session_number
    )

    report_path = student_dir / relative_path

    validate_storage_path(
        report_path,
        report_dir
    )

    expected_extensions = {
        "feedback_excel": ".xlsx",
        "summary_pdf": ".pdf",
    }

    if field not in expected_extensions:

        raise ValueError(
            f"Invalid report field: {field}"
        )

    if (
        report_path.suffix.lower()
        != expected_extensions[field]
    ):

        raise ValueError(
            f"Invalid report extension: {field}"
        )

    if require_exists and not report_path.is_file():

        raise FileNotFoundError(
            f"Report file does not exist: "
            f"{report_path}"
        )


# ==========================================
# Validate Session Candidate
# ==========================================

def validate_session_candidate(
    student: dict,
    session: dict
) -> None:

    validate_tutoring_session(
        session
    )

    validate_session_student_identity(
        student,
        session
    )

    session_number = session[
        "session_info"
    ]["session_number"]

    for field in (
        "feedback_excel",
        "summary_pdf"
    ):

        validate_report_reference(
            student=student,
            session_number=session_number,
            field=field,
            reference=session["outputs"][field]
        )

    # Prevent invalid JSON numeric values

    json.dumps(
        session,
        ensure_ascii=False,
        allow_nan=False
    )


# ==========================================
# Load Single Tutoring Session
# ==========================================

def load_tutoring_session(
    student: dict,
    session_number: int
) -> dict | None:

    with TUTORING_LOCK:

        session_path = get_tutoring_session_path(
            student,
            session_number
        )

        if not session_path.exists():

            return None

        session = read_tutoring_session_json(
            session_path
        )

        validate_session_candidate(
            student,
            session
        )

        validate_session_file_identity(
            session_path,
            session
        )

        return session


# ==========================================
# Load All Tutoring Sessions
# ==========================================

def load_all_tutoring_sessions(
    student: dict
) -> list:

    with TUTORING_LOCK:

        sessions_dir = get_sessions_directory(
            student
        )

        if not sessions_dir.exists():

            return []

        sessions = []

        session_ids = set()

        session_numbers = set()

        for path in sessions_dir.iterdir():

            if not path.name.startswith(
                "session_"
            ):

                continue

            if path.suffix.lower() != ".json":

                continue

            if not SESSION_FILENAME_PATTERN.fullmatch(
                path.name
            ):

                raise ValueError(
                    f"Invalid session filename: "
                    f"{path.name}"
                )

            validate_storage_path(
                path,
                sessions_dir
            )

            if not path.is_file():

                raise ValueError(
                    f"Invalid session file: "
                    f"{path.name}"
                )

            session = read_tutoring_session_json(
                path
            )

            validate_session_candidate(
                student,
                session
            )

            validate_session_file_identity(
                path,
                session
            )

            session_id = session["session_id"]

            session_number = session[
                "session_info"
            ]["session_number"]

            if session_id in session_ids:

                raise ValueError(
                    f"Duplicate session ID: "
                    f"{session_id}"
                )

            if session_number in session_numbers:

                raise ValueError(
                    f"Duplicate session number: "
                    f"{session_number}"
                )

            session_ids.add(
                session_id
            )

            session_numbers.add(
                session_number
            )

            sessions.append(
                session
            )

        sessions.sort(
            key=lambda session: session[
                "session_info"
            ]["session_number"]
        )

        return sessions


# ==========================================
# Get Latest Tutoring Session
# ==========================================

def get_latest_tutoring_session(
    student: dict
) -> dict | None:

    sessions = load_all_tutoring_sessions(
        student
    )

    if not sessions:

        return None

    return sessions[-1]


# ==========================================
# Get Active Tutoring Session
# ==========================================

def get_active_tutoring_session(
    student: dict
) -> dict | None:

    sessions = load_all_tutoring_sessions(
        student
    )

    active_sessions = [

        session

        for session in sessions

        if session["session_info"]["status"]
        == "in_progress"

    ]

    if len(active_sessions) > 1:

        raise ValueError(
            "Multiple active tutoring sessions "
            "were found for the same student."
        )

    if not active_sessions:

        return None

    return active_sessions[0]


# ==========================================
# Get Next Session Number
# ==========================================

def get_next_session_number(
    student: dict
) -> int:

    latest_session = get_latest_tutoring_session(
        student
    )

    if latest_session is None:

        return 1

    return (
        latest_session["session_info"][
            "session_number"
        ]
        + 1
    )


# ==========================================
# Create Tutoring Session Record
# ==========================================

def create_tutoring_session_record(
    student: dict,
    session: dict
) -> dict:

    with TUTORING_LOCK:

        candidate = deepcopy(
            session
        )

        validate_session_candidate(
            student,
            candidate
        )

        student_dir = validate_student_directory(
            student
        )

        # Only students currently receiving tutoring
        # can start a new session.

        if student_dir.parent.name != "in_progress":

            raise ValueError(
                "Only in-progress students can "
                "start a tutoring session."
            )

        session_info = candidate[
            "session_info"
        ]

        if session_info["status"] != "in_progress":

            raise ValueError(
                "A new tutoring session must "
                "have in_progress status."
            )

        if any(
            value is not None
            for value in candidate["outputs"].values()
        ):

            raise ValueError(
                "A new session cannot contain "
                "generated report references."
            )

        sessions = load_all_tutoring_sessions(
            student
        )

        # Prevent multiple active sessions.

        if any(

            existing["session_info"]["status"]
            == "in_progress"

            for existing in sessions

        ):

            raise ValueError(
                "An unfinished tutoring session "
                "already exists."
            )

        # Prevent duplicate session identities.

        if any(

            existing["session_id"]
            == candidate["session_id"]

            for existing in sessions

        ):

            raise ValueError(
                "Duplicate tutoring session ID."
            )

        expected_number = (

            sessions[-1]["session_info"][
                "session_number"
            ] + 1

            if sessions else 1

        )

        session_number = session_info[
            "session_number"
        ]

        if session_number != expected_number:

            raise ValueError(
                f"Expected session number "
                f"{expected_number}, "
                f"received {session_number}."
            )

        # Initialize directories only when writing.

        initialize_tutoring_directories(
            student
        )

        session_path = get_tutoring_session_path(
            student,
            session_number
        )

        if session_path.exists():

            raise FileExistsError(
                f"Tutoring session already exists: "
                f"{session_path.name}"
            )

        write_student_json(
            session_path,
            candidate
        )

        return candidate


# ==========================================
# Validate Session Update
# ==========================================

def validate_session_update(
    existing: dict,
    candidate: dict
) -> None:

    for field in (
        "session_id",
        "student_id",
        "schema_version"
    ):

        if existing[field] != candidate[field]:

            raise ValueError(
                f"Cannot modify session field: "
                f"{field}"
            )

    existing_info = existing[
        "session_info"
    ]

    candidate_info = candidate[
        "session_info"
    ]

    for field in (
        "session_number",
        "phase",
        "started_at"
    ):

        if (
            existing_info[field]
            != candidate_info[field]
        ):

            raise ValueError(
                f"Cannot modify session information: "
                f"{field}"
            )

    if existing_info["status"] == "completed":

        raise ValueError(
            "Completed tutoring sessions cannot "
            "be modified through the normal save interface."
        )

    if existing["outputs"] != candidate["outputs"]:

        raise ValueError(
            "Report references must be updated "
            "through the report output interface."
        )


# ==========================================
# Save Existing Tutoring Session
# ==========================================

def save_tutoring_session(
    student: dict,
    session: dict,
    expected_session: dict
) -> dict:

    with TUTORING_LOCK:

        candidate = deepcopy(
            session
        )

        validate_session_candidate(
            student,
            candidate
        )

        session_number = candidate[
            "session_info"
        ]["session_number"]

        session_path = get_tutoring_session_path(
            student,
            session_number
        )

        existing = load_tutoring_session(
            student,
            session_number
        )

        if existing is None:

            raise FileNotFoundError(
                "Tutoring session does not exist. "
                "Use the creation interface first."
            )

        # Prevent overwriting newer session data.

        if existing != expected_session:

            raise RuntimeError(
                "Tutoring session has changed. "
                "Reload it before saving."
            )

        validate_session_update(
            existing,
            candidate
        )

        write_student_json(
            session_path,
            candidate
        )

        return candidate


# ==========================================
# Update Session Report Outputs
# ==========================================

def update_tutoring_session_outputs(
    student: dict,
    session_number: int,
    outputs: dict
) -> dict:

    with TUTORING_LOCK:

        existing = load_tutoring_session(
            student,
            session_number
        )

        if existing is None:

            raise FileNotFoundError(
                "Tutoring session does not exist."
            )

        if (
            not isinstance(outputs, dict)
            or not outputs
        ):

            raise ValueError(
                "Invalid report outputs."
            )

        allowed_fields = {
            "feedback_excel",
            "summary_pdf",
        }

        if not set(outputs).issubset(
            allowed_fields
        ):

            raise ValueError(
                "Unsupported report output fields."
            )

        candidate = deepcopy(
            existing
        )

        for field, reference in outputs.items():

            if reference is None:

                raise ValueError(
                    "A generated report reference "
                    "cannot be None."
                )

            validate_report_reference(
                student=student,
                session_number=session_number,
                field=field,
                reference=reference,
                require_exists=True
            )

            candidate["outputs"][field] = (
                reference
            )

        validate_session_candidate(
            student,
            candidate
        )

        session_path = get_tutoring_session_path(
            student,
            session_number
        )

        write_student_json(
            session_path,
            candidate
        )

        return candidate
