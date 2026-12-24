import json
import math

from copy import deepcopy
from datetime import datetime
from pathlib import Path
from threading import RLock

from models.transcript import (
    TRANSCRIPT_SCHEMA_VERSION,
    create_empty_transcript,
    create_transcript_course,
    validate_transcript
)

from repositories.student_repository import (
    write_student_json
)


# ==========================================
# Constants
# ==========================================

TRANSCRIPT_FILENAME = "transcript_analysis.json"

LEGACY_SCHEMA_VERSION = "1.0"

PREVIOUS_SCHEMA_VERSIONS = (
    "2.0",
    "2.1"
)

TRANSCRIPT_LOCK = RLock()


# ==========================================
# Get Transcript File Path
# ==========================================

def get_transcript_path(student: dict) -> Path:

    folder_path = student.get("folder_path")

    if not folder_path:

        raise ValueError(
            "Student folder path is missing."
        )

    student_dir = Path(folder_path)

    if not student_dir.is_dir():

        raise FileNotFoundError(
            "Student directory does not exist."
        )

    return student_dir / TRANSCRIPT_FILENAME


# ==========================================
# Read Transcript JSON
# ==========================================

def read_transcript_json(
    transcript_path: Path
) -> dict:

    with transcript_path.open(
        "r",
        encoding="utf-8"
    ) as file:

        transcript = json.load(file)

    if not isinstance(transcript, dict):

        raise ValueError(
            "Invalid transcript data."
        )

    return transcript


# ==========================================
# Validate Student Identity
# ==========================================

def validate_student_identity(
    student: dict,
    transcript: dict
) -> None:

    if transcript.get("student_id") != student["student_id"]:

        raise ValueError(
            "Transcript student ID does not match."
        )


# ==========================================
# Normalize Legacy Grade
# ==========================================

def normalize_legacy_grade(grade):

    if grade is None:

        return None

    if type(grade) not in (str, int, float):

        raise ValueError(
            "Invalid legacy grade type."
        )

    if isinstance(grade, float):

        if not math.isfinite(grade):

            return str(grade)

    return grade


# ==========================================
# Migrate Legacy Transcript
# ==========================================

def migrate_legacy_transcript(
    student: dict,
    transcript: dict
) -> dict:

    validate_student_identity(
        student,
        transcript
    )

    legacy_courses = transcript.get("courses")

    if not isinstance(legacy_courses, list):

        raise ValueError(
            "Invalid legacy course list."
        )

    migrated_transcript = create_empty_transcript(
        student
    )

    migrated_courses = []

    for index, legacy_course in enumerate(
        legacy_courses,
        start=1
    ):

        if not isinstance(legacy_course, dict):

            raise ValueError(
                f"Invalid legacy course at row {index}."
            )

        course_name = legacy_course.get("course_name")

        if (
            not isinstance(course_name, str)
            or not course_name.strip()
        ):

            raise ValueError(
                f"Invalid course name at row {index}."
            )

        grade = normalize_legacy_grade(
            legacy_course.get("grade")
        )

        course = create_transcript_course(
            course_no=index,
            course_name=course_name,
            grade=grade
        )

        migrated_courses.append(course)

    migrated_transcript["courses"] = migrated_courses

    migrated_transcript["course_count"] = len(
        migrated_courses
    )

    validate_transcript(
        migrated_transcript
    )

    return migrated_transcript

# ==========================================
# Migrate Transcript V2.x to Current Version
# ==========================================

def migrate_v2_transcript(
    student: dict,
    transcript: dict
) -> dict:

    validate_student_identity(
        student,
        transcript
    )

    source_version = transcript.get(
        "schema_version"
    )

    if source_version not in PREVIOUS_SCHEMA_VERSIONS:

        raise ValueError(
            "Invalid source transcript version."
        )

    migrated = deepcopy(transcript)

    # Upgrade schema version

    migrated["schema_version"] = (
        TRANSCRIPT_SCHEMA_VERSION
    )

    # Remove obsolete confirmation fields

    migrated.pop(
        "transcript_status",
        None
    )

    migrated.pop(
        "confirmed_at",
        None
    )

    # Validate migrated transcript

    validate_transcript(migrated)

    return migrated

# ==========================================
# Normalize Transcript Version
# ==========================================

def normalize_transcript_version(
    student: dict,
    transcript: dict
) -> dict:

    validate_student_identity(
        student,
        transcript
    )

    version = transcript.get(
        "schema_version",
        LEGACY_SCHEMA_VERSION
    )

    # Migrate legacy V1.0 transcript

    if version == LEGACY_SCHEMA_VERSION:

        return migrate_legacy_transcript(
            student,
            transcript
        )

    # Migrate previous V2.x transcript

    if version in PREVIOUS_SCHEMA_VERSIONS:

        return migrate_v2_transcript(
            student,
            transcript
        )

    # Validate current transcript

    if version == TRANSCRIPT_SCHEMA_VERSION:

        validate_transcript(transcript)

        return transcript

    # Reject unsupported versions

    raise ValueError(
        f"Unsupported transcript schema version: "
        f"{version}"
    )

# ==========================================
# Backup Legacy Transcript
# ==========================================

def backup_legacy_transcript(
    path: Path,
    schema_version: str
) -> Path:

    backup_dir = path.parent / "backups"

    backup_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    timestamp = datetime.now().strftime(
        "%Y%m%d_%H%M%S_%f"
    )

    version_label = schema_version.replace(
        ".",
        "_"
    )

    backup_path = backup_dir / (
        f"transcript_analysis_v{version_label}_"
        f"{timestamp}.json"
    )

    original_data = path.read_bytes()

    with backup_path.open("xb") as file:

        file.write(original_data)

    return backup_path


# ==========================================
# Load Transcript Analysis
# ==========================================

def load_transcript_analysis(
    student: dict
) -> dict | None:

    with TRANSCRIPT_LOCK:

        path = get_transcript_path(student)

        if not path.exists():

            return None

        transcript = read_transcript_json(path)

        return normalize_transcript_version(
            student,
            transcript
        )

# ==========================================
# Save Transcript Analysis
# ==========================================

def save_transcript_analysis(
    student: dict,
    transcript: dict
) -> None:

    with TRANSCRIPT_LOCK:

        path = get_transcript_path(student)

        candidate = deepcopy(transcript)

        # Validate student identity

        validate_student_identity(
            student,
            candidate
        )

        # Validate current transcript schema

        validate_transcript(candidate)

        # Prevent invalid JSON numeric values

        json.dumps(
            candidate,
            ensure_ascii=False,
            allow_nan=False
        )

        # Check existing transcript

        if path.exists():

            existing = read_transcript_json(path)

            validate_student_identity(
                student,
                existing
            )

            existing_version = existing.get(
                "schema_version",
                LEGACY_SCHEMA_VERSION
            )

            # Validate existing data before replacement

            normalize_transcript_version(
                student,
                existing
            )

            # Backup older transcript versions

            if existing_version != TRANSCRIPT_SCHEMA_VERSION:

                backup_legacy_transcript(
                    path=path,
                    schema_version=existing_version
                )

        # Persist current transcript version

        write_student_json(
            path,
            candidate
        )