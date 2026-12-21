import json
from copy import deepcopy

from models.course import (
    COURSE_STATUSES,
    normalize_course_name,
    validate_course
)

from repositories.course_repository import (
    create_course_record,
    save_course,
    delete_course_record
)

# ==========================================
# Merge Generated Course Data
# ==========================================

def merge_generated_course(
    course: dict,
    raw_json: str
) -> dict:

    generated_data = json.loads(raw_json)

    if not isinstance(generated_data, dict):
        raise ValueError("Invalid course JSON.")

    # Check course name
    if generated_data.get("course_name") != course["course_name"]:
        raise ValueError("Course name does not match.")

    # Preserve original course data
    candidate = deepcopy(course)

    generated_fields = [
        "course_name_en",
        "course_category",
        "course_tags",
        "major_categories",
        "knowledge_domains",
        "course_introduction",
        "mind_map"
    ]

    # Update generated fields
    for field in generated_fields:

        if field not in generated_data:
            raise ValueError(f"Missing field: {field}")

        candidate[field] = generated_data[field]

    # Update course status
    candidate["data_status"] = "generated"

    # Validate merged course
    validate_course(candidate)

    return candidate

# ==========================================
# Get Course by ID
# ==========================================

def get_course_by_id(
    courses: list,
    course_id: str
) -> dict | None:

    for course in courses:

        if course["course_id"] == course_id:
            return course

    return None


# ==========================================
# Search and Filter Courses
# ==========================================

def filter_courses(
    courses: list,
    search_text: str = "",
    status: str | None = None
) -> list:

    search_text = normalize_course_name(
        search_text
    )

    results = []

    for course in courses:

        # Filter by generation status
        if (
            status is not None
            and course["data_status"] != status
        ):
            continue

        searchable_values = [
            course["course_id"],
            course["course_name"],
            course.get("course_name_en"),
            *course.get("aliases", []),
            *course.get("verified_aliases", [])
        ]

        if search_text:

            matched = any(
                search_text in
                normalize_course_name(value)
                for value in searchable_values
            )

            if not matched:
                continue

        results.append(course)

    return results


# ==========================================
# Add New Course
# ==========================================

def add_course(
    courses: list,
    course_name: str
) -> dict:

    course = create_course_record(
        course_name
    )

    courses.append(course)

    return course


# ==========================================
# Update Existing Course
# ==========================================

def update_course(
    courses: list,
    course_id: str,
    updates: dict
) -> dict:

    course = get_course_by_id(
        courses,
        course_id
    )

    if course is None:
        raise ValueError("未找到指定课程。")

    # Restrict editable fields
    editable_fields = {
        "course_name",
        "course_name_en",
        "aliases",
        "verified_aliases",
        "course_category",
        "course_tags",
        "major_categories",
        "knowledge_domains",
        "course_introduction",
        "mind_map"
    }

    invalid_fields = (
        set(updates) - editable_fields
    )

    if invalid_fields:
        raise ValueError(
            "Invalid update fields: "
            + ", ".join(sorted(invalid_fields))
        )

    updated_course = deepcopy(course)

    updated_course.update(
        deepcopy(updates)
    )

    # Require renewed review after modification
    if (
        updated_course != course
        and course["data_status"] in [
            "reviewed",
            "completed"
        ]
    ):
        updated_course["data_status"] = "generated"

    saved_course = save_course(
        updated_course
    )

    course.update(saved_course)

    return course


# ==========================================
# Get Knowledge Base Statistics
# ==========================================

def get_course_statistics(
    courses: list
) -> dict:

    total_courses = len(courses)

    status_counts = {
        status: 0
        for status in COURSE_STATUSES
    }

    total_aliases = 0
    verified_aliases = 0

    category_distribution = {}

    for course in courses:

        status = course["data_status"]

        status_counts[status] += 1

        candidate_names = {
            normalize_course_name(name)
            for name in course.get(
                "aliases", []
            )
        }

        verified_names = {
            normalize_course_name(name)
            for name in course.get(
                "verified_aliases", []
            )
        }

        standard_name = normalize_course_name(
            course["course_name"]
        )

        all_aliases = (
            candidate_names | verified_names
        ) - {standard_name, ""}

        total_aliases += len(all_aliases)

        verified_aliases += len(
            verified_names - {standard_name, ""}
        )

        category = (
            course["course_category"].get(
                "primary"
            )
            or "Unclassified"
        )

        category_distribution[category] = (
            category_distribution.get(
                category, 0
            ) + 1
        )

    generated_courses = (
        total_courses
        - status_counts["pending"]
    )

    reviewed_courses = (
        status_counts["reviewed"]
        + status_counts["completed"]
    )

    return {
        "total_courses": total_courses,

        "total_aliases": total_aliases,

        "verified_aliases": verified_aliases,

        "pending_courses":
            status_counts["pending"],

        "generated_courses":
            generated_courses,

        "reviewed_courses":
            reviewed_courses,

        "completed_courses":
            status_counts["completed"],

        "generation_progress": (
            generated_courses / total_courses
            if total_courses else 0
        ),

        "completion_progress": (
            status_counts["completed"]
            / total_courses
            if total_courses else 0
        ),

        "status_counts": status_counts,

        "category_distribution":
            category_distribution
    }


# ==========================================
# Generate Course Overview Table
# ==========================================

def get_course_table(courses: list) -> list:

    table = []

    for course in courses:

        category = course["course_category"]

        category_text = " / ".join(
            value
            for value in [
                category.get("primary"),
                category.get("secondary")
            ]
            if value
        )

        alias_names = {
            normalize_course_name(name)
            for name in (
                course.get("aliases", [])
                + course.get("verified_aliases", [])
            )
        }

        alias_names.discard(
            normalize_course_name(
                course["course_name"]
            )
        )

        alias_names.discard("")

        table.append({
            "Course ID":
                course["course_id"],

            "Course Name":
                course["course_name"],

            "Course Name EN":
                course["course_name_en"] or "",

            "Course Category":
                category_text,

            "Aliases":
                len(alias_names),

            "Verified Aliases":
                len({
                    normalize_course_name(name)
                    for name in course.get(
                        "verified_aliases", []
                    )
                }),

            "Data Status":
                course["data_status"]
        })

    return table

# ==========================================
# Delete Course
# ==========================================

def delete_course(
    courses: list,
    course_id: str
) -> dict:

    course = get_course_by_id(
        courses,
        course_id
    )

    if course is None:

        raise ValueError(
            "未找到指定课程。"
        )

    # Move JSON file to deleted directory
    deleted_course = delete_course_record(
        course_id
    )

    # Update current course list
    courses[:] = [
        item
        for item in courses
        if item["course_id"] != course_id
    ]

    return deleted_course