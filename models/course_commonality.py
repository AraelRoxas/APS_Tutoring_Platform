
import math
import re

from datetime import datetime, timezone


# ==========================================
# Schema Configuration
# ==========================================

COMMONALITY_SCHEMA_VERSION = "1.0"

COMMONALITY_PRECISION = 6


# ==========================================
# Create Empty Commonality Statistics
# ==========================================

def create_empty_commonality_statistics() -> dict:

    return {
        "schema_version": COMMONALITY_SCHEMA_VERSION,

        "generated_at": (
            datetime.now(timezone.utc)
            .isoformat(timespec="seconds")
            .replace("+00:00", "Z")
        ),

        "total_students": 0,

        "valid_students": 0,

        "major_count": 0,

        "major_statistics": {}
    }


# ==========================================
# Calculate Course Commonality
# ==========================================

def calculate_commonality(
    student_count: int,
    sample_size: int
) -> float:

    if type(sample_size) is not int or sample_size <= 0:

        raise ValueError(
            "Sample size must be a positive integer."
        )

    if (
        type(student_count) is not int
        or student_count < 0
        or student_count > sample_size
    ):

        raise ValueError(
            "Invalid course student count."
        )

    return round(
        student_count / sample_size,
        COMMONALITY_PRECISION
    )


# ==========================================
# Validate Generated Timestamp
# ==========================================

def validate_generated_at(
    generated_at: str
) -> None:

    if (
        not isinstance(generated_at, str)
        or not generated_at.strip()
    ):

        raise ValueError(
            "Generated timestamp is required."
        )

    try:

        generated_time = datetime.fromisoformat(
            generated_at.replace("Z", "+00:00")
        )

    except ValueError as error:

        raise ValueError(
            "Invalid generated timestamp."
        ) from error

    if generated_time.utcoffset() is None:

        raise ValueError(
            "Generated timestamp must include timezone."
        )

    if generated_time.utcoffset().total_seconds() != 0:

        raise ValueError(
            "Generated timestamp must use UTC."
        )


# ==========================================
# Validate Course Statistics
# ==========================================

def validate_course_statistics(
    course_id: str,
    course_statistics: dict,
    sample_size: int
) -> None:

    if (
        not isinstance(course_id, str)
        or not re.fullmatch(r"C[0-9]{6,}", course_id)
    ):

        raise ValueError(
            f"Invalid course ID: {course_id}"
        )

    if not isinstance(course_statistics, dict):

        raise ValueError(
            f"Invalid course statistics: {course_id}"
        )

    required_fields = {
        "student_count",
        "commonality"
    }

    missing_fields = (
        required_fields - course_statistics.keys()
    )

    if missing_fields:

        raise ValueError(
            f"Missing course statistics fields: "
            f"{missing_fields}"
        )

    student_count = course_statistics["student_count"]

    commonality = course_statistics["commonality"]

    if (
        type(student_count) is not int
        or student_count <= 0
        or student_count > sample_size
    ):

        raise ValueError(
            f"Invalid student count for {course_id}."
        )

    if (
        type(commonality) not in (int, float)
        or not 0 <= commonality <= 1
        or not math.isfinite(commonality)
    ):

        raise ValueError(
            f"Invalid commonality for {course_id}."
        )

    expected_commonality = calculate_commonality(
        student_count=student_count,
        sample_size=sample_size
    )

    if commonality != expected_commonality:

        raise ValueError(
            f"Inconsistent commonality for {course_id}: "
            f"expected {expected_commonality}, "
            f"received {commonality}."
        )


# ==========================================
# Validate Major Statistics
# ==========================================

def validate_major_statistics(
    major: str,
    major_statistics: dict
) -> None:

    if (
        not isinstance(major, str)
        or not major.strip()
        or major != major.strip()
        or major == "未记录"
    ):

        raise ValueError(
            "Invalid major name."
        )

    if not isinstance(major_statistics, dict):

        raise ValueError(
            f"Invalid major statistics: {major}"
        )

    required_fields = {
        "sample_size",
        "courses"
    }

    missing_fields = (
        required_fields - major_statistics.keys()
    )

    if missing_fields:

        raise ValueError(
            f"Missing major statistics fields: "
            f"{missing_fields}"
        )

    sample_size = major_statistics["sample_size"]

    courses = major_statistics["courses"]

    if (
        type(sample_size) is not int
        or sample_size <= 0
    ):

        raise ValueError(
            f"Invalid sample size for {major}."
        )

    if not isinstance(courses, dict) or not courses:

        raise ValueError(
            f"Invalid course statistics for {major}."
        )

    for course_id, course_statistics in courses.items():

        validate_course_statistics(
            course_id=course_id,
            course_statistics=course_statistics,
            sample_size=sample_size
        )


# ==========================================
# Validate Commonality Statistics
# ==========================================

def validate_commonality_statistics(
    statistics: dict
) -> None:

    if not isinstance(statistics, dict):

        raise ValueError(
            "Commonality statistics must be a dictionary."
        )

    required_fields = {
        "schema_version",
        "generated_at",
        "total_students",
        "valid_students",
        "major_count",
        "major_statistics"
    }

    missing_fields = (
        required_fields - statistics.keys()
    )

    if missing_fields:

        raise ValueError(
            f"Missing commonality statistics fields: "
            f"{missing_fields}"
        )

    # --------------------------------------
    # Validate Schema Version
    # --------------------------------------

    if (
        statistics["schema_version"]
        != COMMONALITY_SCHEMA_VERSION
    ):

        raise ValueError(
            "Unsupported commonality schema version."
        )

    # --------------------------------------
    # Validate Timestamp
    # --------------------------------------

    validate_generated_at(
        statistics["generated_at"]
    )

    # --------------------------------------
    # Validate Student Counts
    # --------------------------------------

    total_students = statistics["total_students"]

    valid_students = statistics["valid_students"]

    major_count = statistics["major_count"]

    major_statistics = statistics["major_statistics"]

    for field in [
        "total_students",
        "valid_students",
        "major_count"
    ]:

        value = statistics[field]

        if type(value) is not int or value < 0:

            raise ValueError(
                f"Invalid statistics field: {field}"
            )

    if valid_students > total_students:

        raise ValueError(
            "Valid students cannot exceed total students."
        )

    # --------------------------------------
    # Validate Major Statistics
    # --------------------------------------

    if not isinstance(major_statistics, dict):

        raise ValueError(
            "Major statistics must be a dictionary."
        )

    if major_count != len(major_statistics):

        raise ValueError(
            "Major count does not match major statistics."
        )

    calculated_valid_students = 0

    for major, major_data in major_statistics.items():

        validate_major_statistics(
            major=major,
            major_statistics=major_data
        )

        calculated_valid_students += (
            major_data["sample_size"]
        )

    # --------------------------------------
    # Validate Global Consistency
    # --------------------------------------

    if calculated_valid_students != valid_students:

        raise ValueError(
            "Valid student count does not match "
            "the sum of major sample sizes."
        )
