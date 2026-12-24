
import json

from copy import deepcopy
from pathlib import Path
from threading import RLock

from models.preparation_progress import (
    create_preparation_progress,
    validate_preparation_progress,
)

from models.tutoring_session import (
    _validate_timestamp,
)

from repositories.student_repository import (
    validate_student_directory,
    write_student_json,
)


# ==========================================
# Constants
# ==========================================

PREPARATION_PROGRESS_FILENAME = (
    "preparation_progress.json"
)

PREPARATION_LOCK = RLock()


# ==========================================
# Get Preparation Progress Path
# ==========================================

def get_preparation_progress_path(
    student: dict
) -> Path:

    student_dir = validate_student_directory(
        student
    )

    progress_path = (
        student_dir
        / PREPARATION_PROGRESS_FILENAME
    )

    # Prevent symbolic links and external paths.

    if progress_path.is_symlink():

        raise ValueError(
            "Symbolic links are not allowed "
            "in preparation progress storage."
        )

    if not progress_path.resolve().is_relative_to(
        student_dir.resolve()
    ):

        raise ValueError(
            "Invalid preparation progress path."
        )

    return progress_path


# ==========================================
# Read Preparation Progress JSON
# ==========================================

def read_preparation_progress_json(
    progress_path: Path
) -> dict:

    with progress_path.open(
        "r",
        encoding="utf-8"
    ) as file:

        progress = json.load(file)

    if not isinstance(progress, dict):

        raise ValueError(
            "Invalid preparation progress data."
        )

    validate_preparation_progress(
        progress
    )

    # Reject invalid JSON numeric values.

    json.dumps(
        progress,
        ensure_ascii=False,
        allow_nan=False
    )

    return progress


# ==========================================
# Validate Student Identity
# ==========================================

def validate_progress_student_identity(
    student: dict,
    progress: dict
) -> None:

    if (
        progress.get("student_id")
        != student["student_id"]
    ):

        raise ValueError(
            "Preparation progress student ID "
            "does not match."
        )


# ==========================================
# Validate Progress Candidate
# ==========================================

def validate_progress_candidate(
    student: dict,
    progress: dict
) -> None:

    # Validate preparation progress schema.

    validate_preparation_progress(
        progress
    )

    # Validate student identity.

    validate_progress_student_identity(
        student,
        progress
    )

    # Prevent invalid JSON numeric values.

    json.dumps(
        progress,
        ensure_ascii=False,
        allow_nan=False
    )


# ==========================================
# Load Preparation Progress
# ==========================================

def load_preparation_progress(
    student: dict
) -> dict | None:

    with PREPARATION_LOCK:

        progress_path = (
            get_preparation_progress_path(
                student
            )
        )

        if not progress_path.exists():

            return None

        if not progress_path.is_file():

            raise ValueError(
                "Invalid preparation progress file."
            )

        progress = (
            read_preparation_progress_json(
                progress_path
            )
        )

        validate_progress_student_identity(
            student,
            progress
        )

        return progress


# ==========================================
# Create Preparation Progress Record
# ==========================================

def create_preparation_progress_record(
    student: dict,
    target_language: str = "en"
) -> dict:

    with PREPARATION_LOCK:

        student_dir = validate_student_directory(
            student
        )

        # Only students currently receiving tutoring
        # can initialize a new preparation record.

        if student_dir.parent.name != "in_progress":

            raise ValueError(
                "Only in-progress students can "
                "initialize preparation progress."
            )

        progress_path = (
            get_preparation_progress_path(
                student
            )
        )

        # Prevent overwriting an existing record.

        if progress_path.exists():

            raise FileExistsError(
                "Preparation progress already exists."
            )

        progress = create_preparation_progress(
            student_id=student["student_id"],
            target_language=target_language
        )

        validate_progress_candidate(
            student,
            progress
        )

        write_student_json(
            progress_path,
            progress
        )

        return progress


# ==========================================
# Load or Create Preparation Progress
# ==========================================

def load_or_create_preparation_progress(
    student: dict,
    target_language: str = "en"
) -> dict:

    with PREPARATION_LOCK:

        existing = load_preparation_progress(
            student
        )

        if existing is not None:

            # Preserve the existing target language.
            # Language changes require an explicit update.

            return existing

        return create_preparation_progress_record(
            student=student,
            target_language=target_language
        )


# ==========================================
# Validate Progress Update
# ==========================================

def validate_progress_update(
    existing: dict,
    candidate: dict
) -> None:

    # Prevent changes to immutable identity fields.

    for field in (
        "schema_version",
        "student_id"
    ):

        if existing[field] != candidate[field]:

            raise ValueError(
                f"Cannot modify preparation "
                f"progress field: {field}"
            )

    # Prevent the progress update timestamp
    # from moving backwards.

    existing_updated_at = _validate_timestamp(
        existing["updated_at"],
        "existing.updated_at",
        required=True
    )

    candidate_updated_at = _validate_timestamp(
        candidate["updated_at"],
        "candidate.updated_at",
        required=True
    )

    if candidate_updated_at < existing_updated_at:

        raise ValueError(
            "Preparation progress update time "
            "cannot move backwards."
        )


# ==========================================
# Save Preparation Progress
# ==========================================

def save_preparation_progress(
    student: dict,
    progress: dict,
    expected_progress: dict
) -> dict:

    with PREPARATION_LOCK:

        candidate = deepcopy(
            progress
        )

        validate_progress_candidate(
            student,
            candidate
        )

        progress_path = (
            get_preparation_progress_path(
                student
            )
        )

        existing = load_preparation_progress(
            student
        )

        if existing is None:

            raise FileNotFoundError(
                "Preparation progress does not exist. "
                "Use the creation interface first."
            )

        # Prevent stale data from overwriting
        # a newer preparation record.

        if existing != expected_progress:

            raise RuntimeError(
                "Preparation progress has changed. "
                "Reload it before saving."
            )

        validate_progress_update(
            existing,
            candidate
        )

        # Avoid unnecessary disk writes.

        if candidate == existing:

            return existing

        # Persist the updated preparation record.

        write_student_json(
            progress_path,
            candidate
        )

        return candidate
