
import re
import unicodedata
from services.course_normalization_service import (
    generate_matching_key
)


# ==========================================
# Course Configuration
# ==========================================

SCHEMA_VERSION = "1.0"

COURSE_STATUSES = [
    "pending",
    "generated",
    "reviewed",
    "completed"
]

COURSE_CATEGORIES = {
    "General Elective": [],
    "Major-related Course": [],
    "Practical Course": [
        "Laboratory Course",
        "Course Design",
        "Internship and Practice"
    ],
    "Major Course": [
        "Core Course",
        "Fundamental Course",
        "Advanced Course"
    ],
    "Graduation Project": []
}


# ==========================================
# Normalize Course Name
# ==========================================

def normalize_course_name(value) -> str:

    """
    Generate a normalized matching key.

    Preserve compatibility with existing
    course repository and service modules.
    """

    if value is None:

        return ""

    return generate_matching_key(
        str(value)
    )


# ==========================================
# Create Standard Course
# ==========================================

def create_course(course_name: str) -> dict:

    course_name = course_name.strip()

    if not course_name:
        raise ValueError("课程名称不能为空。")

    return {
        "schema_version": SCHEMA_VERSION,

        "course_id": None,

        "course_name": course_name,

        "course_name_en": None,

        "aliases": [],

        "verified_aliases": [],

        "course_category": {
            "primary": None,
            "secondary": None
        },

        "course_tags": [],
        "major_categories": {},
        "knowledge_domains": [],

        "course_introduction": None,

        "mind_map": [],

        "data_status": "pending",

        "legacy_reference": {
            "major": None,
            "category": None
        }
    }


# ==========================================
# Validate Standard Course
# ==========================================

def validate_course(course: dict) -> None:

    if not isinstance(course, dict):
        raise ValueError("Invalid course object.")

    # Validate required fields
    required_fields = create_course(
        "Placeholder"
    ).keys()

    missing_fields = [
        field
        for field in required_fields
        if field not in course
    ]

    if missing_fields:
        raise ValueError(
            "Missing fields: "
            + ", ".join(missing_fields)
        )

    # Validate schema version
    if course["schema_version"] != SCHEMA_VERSION:
        raise ValueError(
            "Unsupported schema version."
        )

    # Validate course ID
    course_id = course["course_id"]

    if (
        not isinstance(course_id, str)
        or not re.fullmatch(
            r"C[0-9]{6,}",
            course_id
        )
    ):
        raise ValueError("Invalid course ID.")

    # Validate course name
    course_name = course["course_name"]

    if (
        not isinstance(course_name, str)
        or not course_name.strip()
    ):
        raise ValueError("Invalid course name.")

    # Validate data status
    if course["data_status"] not in COURSE_STATUSES:
        raise ValueError("Invalid course status.")

    # Validate text fields
    for field in [
        "course_name_en",
        "course_introduction"
    ]:

        value = course[field]

        if value is not None and not isinstance(
            value, str
        ):
            raise ValueError(
                f"Invalid text field: {field}"
            )

    # Validate string lists
    for field in [
        "aliases",
        "verified_aliases",
        "course_tags",
        "knowledge_domains"
    ]:

        values = course[field]

        if not isinstance(values, list):
            raise ValueError(
                f"Invalid list field: {field}"
            )

        if any(
            not isinstance(value, str)
            or not value.strip()
            for value in values
        ):
            raise ValueError(
                f"Invalid list item: {field}"
            )

    # Validate course category
    category = course["course_category"]

    if not isinstance(category, dict):
        raise ValueError(
            "Invalid course category."
        )

    primary = category.get("primary")
    secondary = category.get("secondary")

    if primary is None:

        if secondary is not None:
            raise ValueError(
                "Primary category is required."
            )

    else:

        if primary not in COURSE_CATEGORIES:
            raise ValueError(
                "Invalid primary category."
            )

        if (
            secondary is not None
            and secondary not in
            COURSE_CATEGORIES[primary]
        ):
            raise ValueError(
                "Invalid secondary category."
            )

    # Validate mind map container
    if not isinstance(course["mind_map"], list):
        raise ValueError("Invalid mind map.")

    # Validate legacy reference
    if not isinstance(
        course["legacy_reference"], dict
    ):
        raise ValueError(
            "Invalid legacy reference."
        )

    # Validate optional major-specific categories.
    major_categories = course.get("major_categories", {})

    if not isinstance(major_categories, dict):
        raise ValueError("Invalid major categories.")

    for major, category in major_categories.items():

        if not isinstance(major, str) or not major.strip():
            raise ValueError("Invalid major name.")

        if not isinstance(category, dict):
            raise ValueError("Invalid major category.")

        primary = category.get("primary")
        secondary = category.get("secondary")

        if primary not in COURSE_CATEGORIES:
            raise ValueError("Invalid primary category.")

        allowed_secondary = COURSE_CATEGORIES[primary]

        if allowed_secondary:

            if secondary not in allowed_secondary:
                raise ValueError("Invalid secondary category.")

        elif secondary is not None:

            raise ValueError("Secondary category must be null.")