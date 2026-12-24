import math
import re

from models.course import COURSE_CATEGORIES


# ==========================================
# Constants
# ==========================================

TRANSCRIPT_SCHEMA_VERSION = "2.2"

MATCHING_STATUSES = [
    "pending",
    "matched",
    "review_required",
    "unmatched"
]

MATCHING_METHODS = [
    None,
    "canonical",
    "verified_alias",
    "sequence_cleaned",
    "alias",
    "keyword_rule",
    "suffix_cleaned",
    "practical_rule",
    "manual"
]

CLASSIFICATION_STATUSES = [
    "pending",
    "classified",
    "review_required"
]

CLASSIFICATION_METHODS = [
    None,
    "rule",
    "major_context",
    "knowledge_base_reference",
    "unresolved",
    "manual"
]


# ==========================================
# Create Empty Matching
# ==========================================

def create_empty_matching() -> dict:

    return {
        "status": "pending",
        "method": None
    }


# ==========================================
# Create Empty Classification
# ==========================================

def create_empty_classification() -> dict:

    return {
        "course_category": {
            "primary": None,
            "secondary": None
        },
        "classification_method": None,
        "status": "pending"
    }


# ==========================================
# Create Transcript Course
# ==========================================

def create_transcript_course(
    course_no: int,
    course_name: str,
    grade=None
) -> dict:

    return {
        "course_no": course_no,
        "course_name": course_name,
        "grade": grade,
        "course_id": None,
        "matching": create_empty_matching(),
        "classification": create_empty_classification()
    }


# ==========================================
# Create Empty Transcript
# ==========================================

def create_empty_transcript(student: dict) -> dict:

    return {
        "schema_version": TRANSCRIPT_SCHEMA_VERSION,
        "student_id": student["student_id"],
        "student_code": student["student_code"],
        "major": student["major"],
        "course_count": 0,
        "courses": []
    }


# ==========================================
# Validate Course Category
# ==========================================

def validate_course_category(category: dict) -> None:

    if not isinstance(category, dict):

        raise ValueError(
            "Invalid course category."
        )

    required_fields = {
        "primary",
        "secondary"
    }

    if not required_fields.issubset(category):

        raise ValueError(
            "Missing course category fields."
        )

    primary = category["primary"]
    secondary = category["secondary"]

    if primary is None:

        if secondary is not None:

            raise ValueError(
                "Secondary category requires a primary category."
            )

        return

    if (
        not isinstance(primary, str)
        or primary not in COURSE_CATEGORIES
    ):

        raise ValueError(
            f"Invalid primary category: {primary}"
        )

    allowed_secondary = COURSE_CATEGORIES[primary]

    if allowed_secondary:

        if secondary not in allowed_secondary:

            raise ValueError(
                f"Invalid secondary category: {secondary}"
            )

    elif secondary is not None:

        raise ValueError(
            "Secondary category must be None."
        )

# ==========================================
# Validate Transcript Course
# ==========================================

def validate_transcript_course(course: dict) -> None:

    if not isinstance(course, dict):

        raise ValueError(
            "Invalid transcript course."
        )

    required_fields = {
        "course_no",
        "course_name",
        "grade",
        "course_id",
        "matching",
        "classification"
    }

    missing_fields = required_fields - course.keys()

    if missing_fields:

        raise ValueError(
            f"Missing course fields: {sorted(missing_fields)}"
        )

    # --------------------------------------
    # Validate Course Number
    # --------------------------------------

    course_no = course["course_no"]

    if type(course_no) is not int or course_no < 1:

        raise ValueError(
            "Invalid course number."
        )

    # --------------------------------------
    # Validate Course Name
    # --------------------------------------

    course_name = course["course_name"]

    if (
        not isinstance(course_name, str)
        or not course_name.strip()
    ):

        raise ValueError(
            "Course name cannot be empty."
        )

    # --------------------------------------
    # Validate Grade
    # --------------------------------------

    grade = course["grade"]

    if grade is not None:

        if type(grade) not in (str, int, float):

            raise ValueError(
                "Invalid grade type."
            )

        if (
            isinstance(grade, float)
            and not math.isfinite(grade)
        ):

            raise ValueError(
                "Grade must be finite."
            )

    # --------------------------------------
    # Validate Course ID
    # --------------------------------------

    course_id = course["course_id"]

    if course_id is not None:

        if (
            not isinstance(course_id, str)
            or not re.fullmatch(
                r"C[0-9]{6,}",
                course_id
            )
        ):

            raise ValueError(
                "Invalid course ID."
            )

    # --------------------------------------
    # Validate Matching
    # --------------------------------------

    matching = course["matching"]

    if not isinstance(matching, dict):

        raise ValueError(
            "Invalid matching object."
        )

    required_matching_fields = {
        "status",
        "method"
    }

    if not required_matching_fields.issubset(matching):

        raise ValueError(
            "Missing matching fields."
        )

    matching_status = matching["status"]
    matching_method = matching["method"]

    if matching_status not in MATCHING_STATUSES:

        raise ValueError(
            "Invalid matching status."
        )

    if matching_method not in MATCHING_METHODS:

        raise ValueError(
            "Invalid matching method."
        )

    if matching_status == "matched":

        if course_id is None:

            raise ValueError(
                "Matched course requires a course ID."
            )

        if matching_method not in (
            "canonical",
            "alias",
            "verified_alias",
            "sequence_cleaned",
            "keyword_rule",
            "suffix_cleaned",
            "practical_rule",
            "manual"
        ):

            raise ValueError(
                "Invalid confirmed matching method."
            )

    elif course_id is not None:

        raise ValueError(
            "Unconfirmed course must not have a course ID."
        )

    if matching_status in (
        "pending",
        "unmatched"
    ):

        if matching_method is not None:

            raise ValueError(
                "Pending or unmatched course cannot have "
                "a matching method."
            )

    # --------------------------------------
    # Validate Classification
    # --------------------------------------

    classification = course["classification"]

    if not isinstance(classification, dict):

        raise ValueError(
            "Invalid classification object."
        )

    required_classification_fields = {
        "course_category",
        "classification_method",
        "status"
    }

    if not required_classification_fields.issubset(
        classification
    ):

        raise ValueError(
            "Missing classification fields."
        )

    classification_status = classification["status"]

    classification_method = classification[
        "classification_method"
    ]

    category = classification["course_category"]

    if classification_status not in CLASSIFICATION_STATUSES:

        raise ValueError(
            "Invalid classification status."
        )

    if classification_method not in CLASSIFICATION_METHODS:

        raise ValueError(
            "Invalid classification method."
        )

    validate_course_category(category)

    if classification_status == "classified":

        if category["primary"] is None:

            raise ValueError(
                "Classified course requires a valid category."
            )

        if classification_method not in (
            "rule",
            "major_context",
            "manual"
        ):

            raise ValueError(
                "Invalid confirmed classification method."
            )

    else:

        if category["primary"] is not None:

            raise ValueError(
                "Unconfirmed classification must not have "
                "a final category."
            )

    if classification_status == "pending":

        if classification_method is not None:

            raise ValueError(
                "Pending classification cannot have "
                "a classification method."
            )


# ==========================================
# Validate Transcript
# ==========================================

def validate_transcript(transcript: dict) -> None:

    if not isinstance(transcript, dict):

        raise ValueError(
            "Invalid transcript."
        )

    required_fields = {
        "schema_version",
        "student_id",
        "student_code",
        "major",
        "course_count",
        "courses"
    }

    missing_fields = required_fields - transcript.keys()

    if missing_fields:

        raise ValueError(
            f"Missing transcript fields: {sorted(missing_fields)}"
        )

    # --------------------------------------
    # Validate Schema Version
    # --------------------------------------

    if transcript["schema_version"] != TRANSCRIPT_SCHEMA_VERSION:

        raise ValueError(
            "Unsupported transcript schema version."
        )

    # --------------------------------------
    # Validate Course List
    # --------------------------------------

    courses = transcript["courses"]

    if not isinstance(courses, list):

        raise ValueError(
            "Invalid course list."
        )

    # --------------------------------------
    # Validate Course Count
    # --------------------------------------

    if (
        type(transcript["course_count"]) is not int
        or transcript["course_count"] != len(courses)
    ):

        raise ValueError(
            "Course count does not match course list."
        )

    # --------------------------------------
    # Validate Individual Courses
    # --------------------------------------

    for index, course in enumerate(
        courses,
        start=1
    ):

        validate_transcript_course(course)

        if course["course_no"] != index:

            raise ValueError(
                "Course numbers must be continuous."
            )