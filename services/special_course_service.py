
import json
from copy import deepcopy
from pathlib import Path

from models.transcript import validate_transcript

from services.course_cleaning_service import (
    clean_course_name
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]

SPECIAL_COURSES_FILE = (
    PROJECT_ROOT
    / "config"
    / "special_courses.json"
)

# ==========================================
# Practical Course Matching Rules
# ==========================================

PRACTICAL_COURSE_RULES = {

    "laboratory_course": {
        "suffixes": ["实验"],
        "course_category": {
            "primary": "Practical Course",
            "secondary": "Laboratory Course"
        }
    },

    "course_design": {
        "suffixes": ["课程设计"],
        "course_category": {
            "primary": "Practical Course",
            "secondary": "Course Design"
        }
    },

    "internship_and_practice": {
        "suffixes": ["实习", "实践", "实训"],
        "course_category": {
            "primary": "Practical Course",
            "secondary": "Internship and Practice"
        }
    }
}

# ==========================================
# Load Special Course Configuration
# ==========================================

def load_special_courses() -> dict:

    if not SPECIAL_COURSES_FILE.is_file():
        raise ValueError(
            "Special course configuration not found."
        )

    with SPECIAL_COURSES_FILE.open(
        "r",
        encoding="utf-8"
    ) as file:

        config = json.load(file)

    if not isinstance(config, dict):
        raise ValueError(
            "Invalid special course configuration."
        )

    if config.get("schema_version") != "1.0":
        raise ValueError(
            "Unsupported special course schema version."
        )

    return config


# ==========================================
# Get General Elective Course ID
# ==========================================

def get_general_elective_course_id() -> str:

    config = load_special_courses()

    course_config = config.get("general_elective")

    if not isinstance(course_config, dict):
        raise ValueError(
            "General elective configuration not found."
        )

    course_id = course_config.get("course_id")

    if not isinstance(course_id, str) or not course_id.strip():
        raise ValueError(
            "General elective course ID is not configured."
        )

    return course_id.strip()


# ==========================================
# Get General Elective Knowledge Base Course
# ==========================================

def get_general_elective_course(
    knowledge_base_courses: list
) -> dict:

    course_id = get_general_elective_course_id()

    for course in knowledge_base_courses:

        if course["course_id"] != course_id:
            continue

        category = course.get("course_category") or {}

        if (
            category.get("primary") != "General Elective"
            or category.get("secondary") is not None
        ):
            raise ValueError(
                "The configured special course must "
                "be classified as General Elective."
            )

        return deepcopy(course)

    raise ValueError(
        f"General elective course {course_id} "
        "not found in the knowledge base."
    )


# ==========================================
# Identify General Elective Special Course
# ==========================================

def is_general_elective_course(
    course_id: str | None
) -> bool:

    if course_id is None:
        return False

    return (
        course_id == get_general_elective_course_id()
    )


# ==========================================
# Get Excluded Special Course IDs
# ==========================================

def get_excluded_course_ids(
    purpose: str
) -> set[str]:

    purpose_fields = {
        "commonality": "exclude_from_commonality",
        "ml_training": "exclude_from_ml_training",
        "semantic_matching": "exclude_from_semantic_matching"
    }

    if purpose not in purpose_fields:
        raise ValueError(
            f"Unsupported exclusion purpose: {purpose}"
        )

    config = load_special_courses()

    exclusion_field = purpose_fields[purpose]

    excluded_ids = set()

    for key, course_config in config.items():

        if key == "schema_version":
            continue

        if not isinstance(course_config, dict):
            continue

        course_id = course_config.get("course_id")

        if (
            isinstance(course_id, str)
            and course_id.strip()
            and course_config.get(exclusion_field) is True
        ):

            excluded_ids.add(course_id.strip())

    return excluded_ids


# ==========================================
# Get Courses Available for Assignment
# ==========================================

def get_general_elective_candidates(
    transcript: dict,
    include_matched: bool = False
) -> list:

    validate_transcript(transcript)

    elective_course_id = get_general_elective_course_id()

    candidates = []

    for course in transcript["courses"]:

        already_assigned = (
            course.get("course_id") == elective_course_id
            and course["matching"]["status"] == "matched"
            and course["classification"]["status"] == "classified"
            and course["classification"]["course_category"]["primary"]
            == "General Elective"
        )

        if already_assigned:
            continue

        if (
            not include_matched
            and course["matching"]["status"] == "matched"
            and course.get("course_id") != elective_course_id
        ):
            continue

        candidates.append(deepcopy(course))

    return candidates


# ==========================================
# Assign Multiple Courses as General Electives
# ==========================================

def assign_general_electives(
    transcript: dict,
    course_numbers: list[int],
    knowledge_base_courses: list,
    allow_reassignment: bool = False
) -> dict:

    validate_transcript(transcript)

    if not isinstance(course_numbers, list):
        raise ValueError(
            "Course numbers must be provided as a list."
        )

    if not course_numbers:
        raise ValueError(
            "No courses selected."
        )

    if any(
        type(number) is not int or number <= 0
        for number in course_numbers
    ):
        raise ValueError(
            "Invalid course numbers."
        )

    elective_course = get_general_elective_course(
        knowledge_base_courses
    )

    elective_course_id = elective_course["course_id"]

    updated_transcript = deepcopy(transcript)

    selected_numbers = set(course_numbers)

    course_index = {
        course["course_no"]: course
        for course in updated_transcript["courses"]
    }

    missing_numbers = (
        selected_numbers - set(course_index)
    )

    if missing_numbers:
        raise ValueError(
            f"Courses not found: {sorted(missing_numbers)}"
        )

    # Validate reassignment before modifying any course.
    for course_no in selected_numbers:

        course = course_index[course_no]

        if (
            not allow_reassignment
            and course["matching"]["status"] == "matched"
            and course["course_id"] != elective_course_id
        ):
            raise ValueError(
                f"Course {course_no} is already matched."
            )

    # Apply assignment.
    for course_no in selected_numbers:

        course = course_index[course_no]

        course["course_id"] = elective_course_id

        course["matching"] = {
            "status": "matched",
            "method": "manual"
        }

        course["classification"] = {
            "course_category": {
                "primary": "General Elective",
                "secondary": None
            },
            "classification_method": "manual",
            "status": "classified"
        }

    validate_transcript(updated_transcript)

    return updated_transcript


# ==========================================
# Assign Single Course as General Elective
# ==========================================

def assign_general_elective(
    transcript: dict,
    course_no: int,
    knowledge_base_courses: list,
    allow_reassignment: bool = False
) -> dict:

    return assign_general_electives(
        transcript=transcript,
        course_numbers=[course_no],
        knowledge_base_courses=knowledge_base_courses,
        allow_reassignment=allow_reassignment
    )

# ==========================================
# Identify Practical Course Type
# ==========================================

def identify_practical_course(
    course_name: str
) -> str | None:

    if not isinstance(course_name, str):
        raise ValueError(
            "Course name must be a string."
        )

    cleaning_result = clean_course_name(
        course_name
    )

    base_name = cleaning_result[
        "base_name"
    ].strip()

    for course_type, rule in (
        PRACTICAL_COURSE_RULES.items()
    ):

        if any(
            base_name.endswith(suffix)
            for suffix in rule["suffixes"]
        ):

            return course_type

    return None


# ==========================================
# Get Practical Course Configuration
# ==========================================

def get_practical_course_config(
    course_type: str,
    config: dict | None = None
) -> dict:

    if course_type not in PRACTICAL_COURSE_RULES:

        raise ValueError(
            f"Unsupported practical course type: "
            f"{course_type}"
        )

    if config is None:

        config = load_special_courses()

    course_config = config.get(course_type)

    if not isinstance(course_config, dict):

        raise ValueError(
            f"Special course configuration not found: "
            f"{course_type}"
        )

    course_id = course_config.get("course_id")

    if (
        not isinstance(course_id, str)
        or not course_id.strip()
    ):

        raise ValueError(
            f"Invalid special course ID: "
            f"{course_type}"
        )

    return deepcopy(course_config)


# ==========================================
# Get Practical Knowledge Base Course
# ==========================================

def get_practical_course(
    course_type: str,
    knowledge_base_courses: list,
    config: dict | None = None
) -> dict:

    course_config = get_practical_course_config(
        course_type=course_type,
        config=config
    )

    course_id = course_config["course_id"].strip()

    expected_category = PRACTICAL_COURSE_RULES[
        course_type
    ]["course_category"]

    for course in knowledge_base_courses:

        if course["course_id"] != course_id:
            continue

        actual_category = course.get(
            "course_category"
        ) or {}

        if actual_category != expected_category:

            raise ValueError(
                f"Invalid practical course category: "
                f"{course_id}"
            )

        return deepcopy(course)

    raise ValueError(
        f"Practical course {course_id} "
        "not found in the knowledge base."
    )


# ==========================================
# Resolve Practical Course Match
# ==========================================

def resolve_practical_course_match(
    course_name: str,
    knowledge_base_courses: list,
    config: dict | None = None
) -> dict:

    result = {
        "course_name": course_name,
        "course_id": None,
        "course_type": None,
        "status": "unmatched",
        "method": None,
        "course_category": None,
        "candidates": [],
        "matched_rules": [],
        "warnings": []
    }

    # Identify practical course type
    course_type = identify_practical_course(
        course_name
    )

    if course_type is None:

        return result

    # Get special knowledge base course
    target_course = get_practical_course(
        course_type=course_type,
        knowledge_base_courses=knowledge_base_courses,
        config=config
    )

    # Build matching result
    result.update({

        "course_id":
            target_course["course_id"],

        "course_type":
            course_type,

        "status":
            "matched",

        "method":
            "practical_rule",

        "course_category":
            deepcopy(
                target_course["course_category"]
            ),

        "candidates": [
            {
                "course_id":
                    target_course["course_id"],

                "course_name":
                    target_course["course_name"],

                "match_type":
                    "practical_rule"
            }
        ]
    })

    return result