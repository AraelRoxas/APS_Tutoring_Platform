
from collections import defaultdict

from services.course_normalization_service import (
    normalize_course_name,
    generate_matching_key
)


# ==========================================
# Clean Course Aliases
# ==========================================

def clean_course_aliases(
    course_name: str,
    aliases: list[str]
) -> list[str]:

    """
    Normalize aliases and remove duplicates
    within a single course.

    Preserve course sequences and technical
    name components.
    """

    cleaned_aliases = []

    seen_keys = {
        generate_matching_key(course_name)
    }

    for alias in aliases:

        normalized_alias = normalize_course_name(
            alias
        )

        matching_key = generate_matching_key(
            normalized_alias
        )

        # Ignore empty and duplicate aliases
        if not matching_key:

            continue

        if matching_key in seen_keys:

            continue

        cleaned_aliases.append(
            normalized_alias
        )

        seen_keys.add(
            matching_key
        )

    return cleaned_aliases


# ==========================================
# Prepare Course Alias Data
# ==========================================

def prepare_course_aliases(
    course: dict
) -> dict:

    """
    Prepare cleaned aliases without modifying
    the original course record.
    """

    course_name = course["course_name"]

    original_aliases = course.get(
        "aliases", []
    )

    original_verified_aliases = course.get(
        "verified_aliases", []
    )

    # Preserve aliases from both fields
    cleaned_aliases = clean_course_aliases(
        course_name,
        original_aliases + original_verified_aliases
    )

    verified_keys = {

        generate_matching_key(alias)

        for alias in original_verified_aliases
    }

    # Preserve existing verification status
    cleaned_verified_aliases = [

        alias

        for alias in cleaned_aliases

        if generate_matching_key(alias)
        in verified_keys
    ]

    return {

        "course_id": course["course_id"],

        "course_name": course_name,

        "original_aliases": list(
            original_aliases
        ),

        "cleaned_aliases": cleaned_aliases,

        "cleaned_verified_aliases": (
            cleaned_verified_aliases
        ),

        "is_changed": (

            original_aliases != cleaned_aliases

            or original_verified_aliases
            != cleaned_verified_aliases
        )
    }


# ==========================================
# Build Alias Index
# ==========================================

def build_alias_index(
    courses: list[dict]
) -> dict:

    """
    Build a name-to-course index.

    A matching key may reference multiple
    courses. Preserve all candidates.
    """

    alias_index = defaultdict(dict)

    for course in courses:

        course_id = course["course_id"]

        course_name = course["course_name"]

        alias_data = prepare_course_aliases(
            course
        )

        verified_keys = {

            generate_matching_key(alias)

            for alias in alias_data[
                "cleaned_verified_aliases"
            ]
        }

        # Register canonical course name
        name_key = generate_matching_key(
            course_name
        )

        if name_key:

            alias_index[name_key][course_id] = {

                "course_id": course_id,

                "course_name": course_name,

                "matched_name": course_name,

                "match_type": "canonical"
            }

        # Register course aliases
        for alias in alias_data["cleaned_aliases"]:

            alias_key = generate_matching_key(
                alias
            )

            match_type = (

                "verified_alias"

                if alias_key in verified_keys

                else "alias"
            )

            alias_index[alias_key][course_id] = {

                "course_id": course_id,

                "course_name": course_name,

                "matched_name": alias,

                "match_type": match_type
            }

    # Convert the internal index into
    # a JSON-compatible dictionary
    return {

        matching_key: sorted(

            candidates.values(),

            key=lambda item: item["course_id"]
        )

        for matching_key, candidates
        in sorted(alias_index.items())
    }


# ==========================================
# Detect Alias Conflicts
# ==========================================

def detect_alias_conflicts(
    alias_index: dict
) -> list[dict]:

    """
    Identify names associated with
    multiple course IDs.
    """

    conflicts = []

    for matching_key, candidates in alias_index.items():

        if len(candidates) <= 1:

            continue

        conflicts.append({

            "matching_key": matching_key,

            "candidate_count": len(
                candidates
            ),

            "candidates": candidates,

            "review_required": True
        })

    return conflicts


# ==========================================
# Search Course by Alias
# ==========================================

def search_course_by_alias(
    course_name: str,
    alias_index: dict
) -> dict:

    """
    Search for exact normalized name matches.

    Return all candidates without making
    an automatic matching decision.
    """

    matching_key = generate_matching_key(
        course_name
    )

    candidates = alias_index.get(
        matching_key,
        []
    )

    candidate_count = len(candidates)

    if candidate_count == 0:

        status = "unmatched"

    elif candidate_count == 1:

        status = "unique_candidate"

    else:

        status = "multiple_candidates"

    return {

        "original_name": course_name,

        "matching_key": matching_key,

        "status": status,

        "candidate_count": candidate_count,

        "candidates": candidates
    }


# ==========================================
# Generate Alias Statistics
# ==========================================

def get_alias_statistics(
    courses: list[dict],
    alias_index: dict
) -> dict:

    """
    Generate alias cleaning and index statistics.
    """

    prepared_courses = [

        prepare_course_aliases(course)

        for course in courses
    ]

    total_original_aliases = sum(

        len(course["original_aliases"])

        for course in prepared_courses
    )

    total_cleaned_aliases = sum(

        len(course["cleaned_aliases"])

        for course in prepared_courses
    )

    conflicts = detect_alias_conflicts(
        alias_index
    )

    return {

        "total_courses": len(courses),

        "total_original_aliases": (
            total_original_aliases
        ),

        "total_cleaned_aliases": (
            total_cleaned_aliases
        ),

        "changed_courses": sum(

            course["is_changed"]

            for course in prepared_courses
        ),

        "total_index_keys": len(
            alias_index
        ),

        "unique_index_keys": sum(

            len(candidates) == 1

            for candidates in alias_index.values()
        ),

        "conflicting_index_keys": len(
            conflicts
        )
    }
