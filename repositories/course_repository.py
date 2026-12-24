
import json
import os
import re
import tempfile

from pathlib import Path
from threading import RLock

from models.course import (
    create_course,
    validate_course,
    normalize_course_name
)


# ==========================================
# Repository Configuration
# ==========================================

PROJECT_ROOT = Path(__file__).resolve().parents[1]

KNOWLEDGE_BASE_DIR = (
    PROJECT_ROOT / "data" / "knowledge_base"
)

COURSES_DIR = KNOWLEDGE_BASE_DIR / "courses"

COUNTER_FILE = (
    KNOWLEDGE_BASE_DIR / "course_counters.json"
)

DELETED_COURSES_DIR = (
    KNOWLEDGE_BASE_DIR / "deleted"
)

COURSE_LOCK = RLock()


# ==========================================
# Initialize Directories
# ==========================================

def initialize_course_directories():

    COURSES_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    DELETED_COURSES_DIR.mkdir(
        parents=True,
        exist_ok=True
    )


# ==========================================
# Get Course File Path
# ==========================================

def get_course_path(course_id: str) -> Path:

    if (
        not isinstance(course_id, str)
        or not re.fullmatch(
            r"C[0-9]{6,}",
            course_id
        )
    ):
        raise ValueError("Invalid course ID.")

    return COURSES_DIR / f"{course_id}.json"


# ==========================================
# Atomic JSON Writing
# ==========================================

def write_json(
    file_path: Path,
    data: dict
) -> None:

    temp_path = None

    try:

        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=file_path.parent,
            suffix=".tmp",
            delete=False
        ) as file:

            temp_path = Path(file.name)

            json.dump(
                data,
                file,
                ensure_ascii=False,
                indent=4,
                allow_nan=False
            )

            file.flush()

            os.fsync(file.fileno())

        os.replace(
            temp_path,
            file_path
        )

    finally:

        if (
            temp_path is not None
            and temp_path.exists()
        ):
            temp_path.unlink()


# ==========================================
# Load Single Course
# ==========================================

def load_course(course_id: str) -> dict:

    course_path = get_course_path(
        course_id
    )

    if not course_path.is_file():
        raise FileNotFoundError(
            f"Course not found: {course_id}"
        )

    with course_path.open(
        "r",
        encoding="utf-8"
    ) as file:

        course = json.load(file)

    if not isinstance(course, dict):
        raise ValueError(
            "Invalid course object."
        )

    # Backward compatibility
    course.setdefault("major_categories", {})

    # Remove obsolete alias field
    if course.get("verified_aliases"):
        raise ValueError(
            f"Unexpected verified aliases: {course_id}"
        )

    course.pop("verified_aliases", None)

    validate_course(course)

    if course["course_id"] != course_id:
        raise ValueError(
            "Course ID does not match filename."
        )

    return course


# ==========================================
# Load All Courses
# ==========================================

def load_all_courses() -> list:

    initialize_course_directories()

    courses = []
    errors = []

    for course_path in sorted(
        COURSES_DIR.glob("*.json")
    ):

        try:

            course = load_course(
                course_path.stem
            )

            courses.append(course)

        except (ValueError, OSError) as error:

            errors.append(
                f"{course_path.name}: {error}"
            )

    # Prevent silent loss of invalid records
    if errors:

        raise ValueError(
            "Knowledge base loading failed:\n"
            + "\n".join(errors)
        )

    print(
        f"[KNOWLEDGE BASE] "
        f"{len(courses)} courses loaded."
    )

    return courses


# ==========================================
# Allocate Permanent Course ID
# ==========================================

def allocate_course_id() -> str:

    with COURSE_LOCK:

        initialize_course_directories()

        max_number = 0

        # Read persistent counter
        if COUNTER_FILE.is_file():

            with COUNTER_FILE.open(
                "r",
                encoding="utf-8"
            ) as file:

                counter = json.load(file)

            max_number = counter[
                "last_course_number"
            ]

            if (
                type(max_number) is not int
                or max_number < 0
            ):
                raise ValueError(
                    "Invalid course counter."
                )

        # Check active and deleted course files
        for directory in [
            COURSES_DIR,
            DELETED_COURSES_DIR
        ]:

            for course_path in directory.glob(
                "*.json"
            ):

                match = re.fullmatch(
                    r"C([0-9]{6,})",
                    course_path.stem
                )

                if match:

                    max_number = max(
                        max_number,
                        int(match.group(1))
                    )

        # Allocate next available course number
        next_number = max_number + 1

        # Persist counter before creating course
        write_json(
            COUNTER_FILE,
            {
                "last_course_number":
                    next_number
            }
        )

        return f"C{next_number:06d}"

# ==========================================
# Create New Course Record
# ==========================================

def create_course_record(
    course_name: str
) -> dict:

    with COURSE_LOCK:

        course = create_course(
            course_name
        )

        normalized_name = (
            normalize_course_name(
                course["course_name"]
            )
        )

        # Prevent duplicate standard names
        for existing_course in load_all_courses():

            if normalize_course_name(
                existing_course["course_name"]
            ) == normalized_name:

                raise ValueError(
                    "该标准课程名称已经存在。"
                )

        course["course_id"] = (
            allocate_course_id()
        )

        validate_course(course)

        course_path = get_course_path(
            course["course_id"]
        )

        if course_path.exists():
            raise FileExistsError(
                "Course file already exists."
            )

        write_json(
            course_path,
            course
        )

        return course


# ==========================================
# Save Existing Course
# ==========================================

def save_course(course: dict) -> dict:

    with COURSE_LOCK:

        validate_course(course)

        # Remove obsolete alias field
        if course.get("verified_aliases"):
            raise ValueError(
                "Unexpected verified aliases."
            )

        course = course.copy()

        course.pop("verified_aliases", None)

        course_path = get_course_path(
            course["course_id"]
        )

        if not course_path.is_file():
            raise FileNotFoundError(
                "Course file does not exist."
            )

        original_course = load_course(
            course["course_id"]
        )

        # Check duplicate names when renamed
        new_name = normalize_course_name(
            course["course_name"]
        )

        old_name = normalize_course_name(
            original_course["course_name"]
        )

        if new_name != old_name:

            for existing_course in load_all_courses():

                if (
                    existing_course["course_id"]
                    == course["course_id"]
                ):
                    continue

                if normalize_course_name(
                    existing_course["course_name"]
                ) == new_name:

                    raise ValueError(
                        "该标准课程名称已经存在。"
                    )

        write_json(
            course_path,
            course
        )

        return course

# ==========================================
# Delete Course Record
# ==========================================

def delete_course_record(course_id: str) -> dict:

    with COURSE_LOCK:

        initialize_course_directories()

        # Validate and load existing course
        course = load_course(course_id)

        source_path = get_course_path(
            course_id
        )

        target_path = (
            DELETED_COURSES_DIR
            / f"{course_id}.json"
        )

        # Prevent overwriting deleted records
        if target_path.exists():

            raise FileExistsError(
                f"Deleted course already exists: "
                f"{course_id}"
            )

        # Move course to deleted directory
        source_path.rename(target_path)

        return course