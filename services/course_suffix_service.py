
import json

from pathlib import Path

from services.course_normalization_service import (
    normalize_course_name,
    generate_matching_key
)

from services.course_alias_service import (
    search_course_by_alias
)


# ==========================================
# Configuration
# ==========================================

PROJECT_ROOT = Path(
    __file__
).resolve().parents[1]

RULES_FILE = (
    PROJECT_ROOT
    / "config"
    / "course_suffix_rules.json"
)

SCHEMA_VERSION = "1.0"

THEORETICAL_PRIMARY_CATEGORIES = {
    "Major Course",
    "Major-related Course",
    "General Elective"
}


# ==========================================
# Validate Suffix Rules
# ==========================================

def validate_suffix_rules(
    config: dict
) -> None:

    if not isinstance(config, dict):

        raise ValueError(
            "Suffix rules must be a dictionary."
        )

    if config.get("schema_version") != SCHEMA_VERSION:

        raise ValueError(
            "Unsupported suffix rules schema."
        )

    boolean_fields = (
        "enabled",
        "auto_match",
        "allow_alias_match",
        "require_unique_candidate",
        "require_theoretical_course",
        "recursive_removal"
    )

    for field in boolean_fields:

        if type(config.get(field)) is not bool:

            raise ValueError(
                f"Invalid boolean field: {field}"
            )

    if config.get("matching_method") != "suffix_cleaned":

        raise ValueError(
            "Invalid suffix matching method."
        )

    if config.get("matching_direction") != "source_only":

        raise ValueError(
            "Only source_only matching is supported."
        )

    if config["recursive_removal"]:

        raise ValueError(
            "Recursive suffix removal is not supported."
        )

    if not config["require_unique_candidate"]:

        raise ValueError(
            "Unique candidate protection is required."
        )

    if not config["require_theoretical_course"]:

        raise ValueError(
            "Theoretical course protection is required."
        )

    min_length = config.get("min_base_length")

    if type(min_length) is not int or min_length < 2:

        raise ValueError(
            "Invalid minimum base length."
        )

    list_fields = (
        "removable_suffixes",
        "preserved_suffixes",
        "protected_keywords",
        "excluded_primary_categories"
    )

    for field in list_fields:

        values = config.get(field)

        if not isinstance(values, list) or not values:

            raise ValueError(
                f"Invalid list field: {field}"
            )

        if any(
            not isinstance(value, str)
            or not value.strip()
            or value != value.strip()
            for value in values
        ):

            raise ValueError(
                f"Invalid values in {field}."
            )

        if len(values) != len(set(values)):

            raise ValueError(
                f"Duplicate values in {field}."
            )

    removable = set(
        config["removable_suffixes"]
    )

    preserved = set(
        config["preserved_suffixes"]
    )

    protected = set(
        config["protected_keywords"]
    )

    if removable & preserved:

        raise ValueError(
            "Removable and preserved suffixes overlap."
        )

    if any(
        keyword in suffix
        for suffix in removable
        for keyword in protected
    ):

        raise ValueError(
            "Removable suffix contains protected keywords."
        )

    # Only application-related descriptions
    # may be removed by this service.

    allowed_suffixes = {
        "与应用",
        "及应用",
        "及其应用",
        "和应用",
        "与实际应用"
    }

    if not removable.issubset(allowed_suffixes):

        raise ValueError(
            "Unsupported removable suffix."
        )


# ==========================================
# Load Suffix Rules
# ==========================================

def load_suffix_rules() -> dict:

    if not RULES_FILE.is_file():

        raise FileNotFoundError(
            f"Suffix rules not found: {RULES_FILE}"
        )

    with RULES_FILE.open(
        "r",
        encoding="utf-8"
    ) as file:

        config = json.load(file)

    validate_suffix_rules(config)

    return config


# ==========================================
# Detect Protected Course Name
# ==========================================

def get_protected_keyword(
    course_name: str,
    config: dict
) -> str | None:

    for keyword in config["protected_keywords"]:

        if keyword in course_name:

            return keyword

    return None


# ==========================================
# Clean Course Suffix
# ==========================================

def clean_course_suffix(
    course_name: str,
    config: dict | None = None
) -> dict:

    if config is None:

        config = load_suffix_rules()

    normalized_name = normalize_course_name(
        course_name
    )

    result = {
        "original_name": course_name,
        "normalized_name": normalized_name,
        "base_name": normalized_name,
        "matching_key": generate_matching_key(
            normalized_name
        ),
        "removed_suffix": None,
        "protected_keyword": None,
        "is_changed": False,
        "warnings": []
    }

    if not config["enabled"]:

        return result

    protected_keyword = get_protected_keyword(
        normalized_name,
        config
    )

    if protected_keyword:

        result["protected_keyword"] = (
            protected_keyword
        )

        return result

    # Try longer suffixes first.
    suffixes = sorted(
        config["removable_suffixes"],
        key=len,
        reverse=True
    )

    for suffix in suffixes:

        if not normalized_name.endswith(suffix):

            continue

        base_name = normalized_name[
            :-len(suffix)
        ].strip()

        matching_key = generate_matching_key(
            base_name
        )

        if len(matching_key) < config["min_base_length"]:

            result["warnings"].append(
                "base_name_too_short"
            )

            return result

        # Do not generate incomplete names.
        if base_name.endswith(
            ("与", "及", "和", "或")
        ):

            result["warnings"].append(
                "incomplete_base_name"
            )

            return result

        result.update({
            "base_name": base_name,
            "matching_key": matching_key,
            "removed_suffix": suffix,
            "is_changed": True
        })

        # Only one suffix may be removed.
        return result

    return result


# ==========================================
# Check Theoretical Course
# ==========================================

def is_theoretical_course(
    course: dict,
    config: dict | None = None,
    student_major: str | None = None
) -> bool:

    if config is None:

        config = load_suffix_rules()

    category = course.get(
        "course_category"
    )

    # Prefer the student's major-specific
    # category when available.

    if student_major:

        major_categories = course.get(
            "major_categories",
            {}
        )

        major_key = generate_matching_key(
            student_major
        )

        matching_categories = [
            value
            for major, value in major_categories.items()
            if generate_matching_key(major) == major_key
        ]

        if len(matching_categories) > 1:

            return False

        if matching_categories:

            category = matching_categories[0]

    if not isinstance(category, dict):

        return False

    primary = category.get("primary")

    secondary = category.get("secondary")

    if primary in config["excluded_primary_categories"]:

        return False

    if primary not in THEORETICAL_PRIMARY_CATEGORIES:

        return False

    if primary == "Major Course":

        if secondary not in {
            "Core Course",
            "Fundamental Course",
            "Advanced Course"
        }:

            return False

    elif secondary is not None:

        return False

    course_name = normalize_course_name(
        course.get("course_name", "")
    )

    if get_protected_keyword(
        course_name,
        config
    ):

        return False

    return True


# ==========================================
# Resolve Suffix Course Match
# ==========================================

def resolve_suffix_course_match(
    course_name: str,
    alias_index: dict,
    course_index: dict,
    config: dict | None = None,
    student_major: str | None = None
) -> dict:

    if config is None:

        config = load_suffix_rules()

    cleaning = clean_course_suffix(
        course_name=course_name,
        config=config
    )

    result = {
        "course_name": course_name,
        "course_id": None,
        "status": "unmatched",
        "method": None,
        "candidates": [],
        "matched_rules": [],
        "warnings": list(
            cleaning["warnings"]
        ),
        "suffix_cleaning": cleaning
    }

    if not cleaning["is_changed"]:

        return result

    alias_result = search_course_by_alias(
        course_name=cleaning["base_name"],
        alias_index=alias_index
    )

    candidates = alias_result["candidates"]

    if not candidates:

        return result

    result["candidates"] = [
        dict(candidate)
        for candidate in candidates
    ]

    result["method"] = "suffix_cleaned"

    result["status"] = "review_required"

    # Preserve all candidates before checking
    # their course categories.

    candidate_ids = {
        candidate["course_id"]
        for candidate in candidates
    }

    if len(candidate_ids) != 1:

        result["warnings"].append(
            "multiple_suffix_candidates"
        )

        return result

    candidate = candidates[0]

    course_id = candidate["course_id"]

    target_course = course_index.get(
        course_id
    )

    if target_course is None:

        result["warnings"].append(
            "missing_target_course"
        )

        return result

    if get_protected_keyword(
        normalize_course_name(
            candidate["matched_name"]
        ),
        config
    ):

        result["warnings"].append(
            "protected_target_alias"
        )

        return result

    if not is_theoretical_course(
        course=target_course,
        config=config,
        student_major=student_major
    ):

        result["warnings"].append(
            "target_course_not_confirmed_theoretical"
        )

        return result

    if candidate["match_type"] not in {
        "canonical",
        "alias"
    }:

        result["warnings"].append(
            "unsupported_alias_match_type"
        )

        return result

    if (
        candidate["match_type"] == "alias"
        and not config["allow_alias_match"]
    ):

        result["warnings"].append(
            "ordinary_alias_auto_match_disabled"
        )

        return result

    if not config["auto_match"]:

        return result

    # All automatic matching conditions
    # have been satisfied.

    result.update({
        "course_id": course_id,
        "status": "matched",
        "method": "suffix_cleaned"
    })

    return result
