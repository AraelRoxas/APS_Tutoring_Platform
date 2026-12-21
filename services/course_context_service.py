
from copy import deepcopy

from models.course import COURSE_CATEGORIES

from services.course_normalization_service import (
    generate_matching_key
)


# ==========================================
# Category validation
# ==========================================

def is_valid_category(category: dict) -> bool:

    if not isinstance(category, dict):
        return False

    primary = category.get("primary")
    secondary = category.get("secondary")

    if primary not in COURSE_CATEGORIES:
        return False

    allowed_secondary = COURSE_CATEGORIES[primary]

    if allowed_secondary:
        return secondary in allowed_secondary

    return secondary is None


# ==========================================
# Find major-specific category
# ==========================================

def get_major_category(
    course: dict,
    student_major: str
) -> dict | None:

    major_key = generate_matching_key(student_major)

    if not major_key:
        return None

    major_categories = course.get(
        "major_categories",
        {}
    )

    if not isinstance(major_categories, dict):
        return None

    matched_categories = []

    for major, category in major_categories.items():

        if generate_matching_key(major) == major_key:

            if is_valid_category(category):
                matched_categories.append(category)

    if not matched_categories:
        return None

    # Reject conflicting categories for equivalent major names.
    first_category = matched_categories[0]

    if any(
        category != first_category
        for category in matched_categories
    ):
        return None

    return deepcopy(first_category)


# ==========================================
# Check related major
# ==========================================

def is_related_major(
    course: dict,
    student_major: str
) -> bool:

    major_key = generate_matching_key(student_major)

    if not major_key:
        return False

    course_tags = course.get("course_tags", [])

    tag_keys = {
        generate_matching_key(tag)
        for tag in course_tags
    }

    return major_key in tag_keys


# ==========================================
# Major context classification
# ==========================================

def classify_course_context(
    course: dict,
    student_major: str,
    rule_result: dict | None = None
) -> dict:

    default_category = course.get(
        "course_category",
        {}
    )

    result = {
        "course_id": course.get("course_id"),
        "course_name": course.get("course_name"),
        "student_major": student_major,
        "course_category": {
            "primary": None,
            "secondary": None
        },
        "reference_category": None,
        "is_related_major": is_related_major(
            course,
            student_major
        ),
        "classification_method": None,
        "status": "review_required"
    }

    if is_valid_category(default_category):

        result["reference_category"] = deepcopy(
            default_category
        )

    # Priority 1: Deterministic rule classification.
    if rule_result:

        rule_category = rule_result.get(
            "course_category"
        )

        if (
            rule_result.get("status") == "rule_matched"
            and is_valid_category(rule_category)
        ):

            result.update({
                "course_category": deepcopy(rule_category),
                "classification_method": "rule",
                "status": "classified"
            })

            return result

    # Priority 2: Explicit major-specific category.
    major_category = get_major_category(
        course,
        student_major
    )

    if major_category is not None:

        result.update({
            "course_category": major_category,
            "classification_method": "major_context",
            "status": "classified"
        })

        return result

    # Priority 3: Default category as reference only.
    if is_valid_category(default_category):

        result.update({
            "classification_method": "knowledge_base_reference"
        })

        return result

    # Priority 4: Manual classification.
    result["classification_method"] = "unresolved"

    return result


# ==========================================
# Batch context classification
# ==========================================

def classify_courses_context(
    courses: list[dict],
    student_major: str,
    rule_results: list[dict] | None = None
) -> list[dict]:

    if rule_results is None:
        rule_results = [None] * len(courses)

    if len(courses) != len(rule_results):

        raise ValueError(
            "Courses and rule results must have equal lengths."
        )

    return [
        classify_course_context(
            course=course,
            student_major=student_major,
            rule_result=rule_result
        )
        for course, rule_result in zip(
            courses,
            rule_results
        )
    ]
