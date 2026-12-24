from copy import deepcopy

from models.transcript import (
    create_empty_classification,
    validate_transcript
)

from services.course_alias_service import (
    build_alias_index,
    search_course_by_alias
)

from services.course_normalization_service import (
    generate_matching_key
)

from services.course_cleaning_service import (
    clean_course_name
)

from services.special_course_service import (
    get_excluded_course_ids,
    load_special_courses,
    resolve_practical_course_match,
    is_general_elective_course
)

from services.course_matching_rule_service import (
    get_enabled_matching_rules,
    build_rule_target_index,
    resolve_keyword_course_match
)

from services.course_suffix_service import (
    load_suffix_rules,
    resolve_suffix_course_match
)

# ==========================================
# Constants
# ==========================================

AUTO_MATCH_TYPES = {
    "canonical",
    "alias"
}


# ==========================================
# Resolve Course Match
# ==========================================

def resolve_course_match(
    course_name: str,
    alias_index: dict
) -> dict:

    # ======================================
    # Level 1: Original Name Matching
    # ======================================

    search_result = search_course_by_alias(
        course_name,
        alias_index
    )

    candidates = search_result.get(
        "candidates",
        []
    )

    result = {
        "course_name": course_name,
        "course_id": None,
        "status": "unmatched",
        "method": None,
        "candidates": candidates
    }

    sequence_cleaned = False

    # ======================================
    # Level 2: Sequence Cleaning Matching
    # ======================================

    if not candidates:

        cleaning_result = clean_course_name(
            course_name
        )

        base_name = cleaning_result["base_name"]

        sequence = cleaning_result["sequence"]

        original_key = generate_matching_key(
            course_name
        )

        base_key = generate_matching_key(
            base_name
        )

        if (
            sequence is not None
            and base_key
            and base_key != original_key
        ):

            cleaned_search_result = (
                search_course_by_alias(
                    base_name,
                    alias_index
                )
            )

            candidates = cleaned_search_result.get(
                "candidates",
                []
            )

            result["candidates"] = candidates

            sequence_cleaned = bool(candidates)

    # ======================================
    # No Candidate
    # ======================================

    if not candidates:

        return result

    # ======================================
    # Multiple Candidates
    # ======================================

    if len(candidates) > 1:

        result["status"] = "review_required"

        return result

    # ======================================
    # Unique Candidate
    # ======================================

    candidate = candidates[0]

    match_type = candidate["match_type"]

    # Automatically confirm trusted matches

    if match_type in AUTO_MATCH_TYPES:

        result["course_id"] = candidate["course_id"]

        result["status"] = "matched"

        result["method"] = (
            "sequence_cleaned"
            if sequence_cleaned
            else match_type
        )

        return result

    # Unknown candidate types require manual confirmation
    result["status"] = "review_required"

    return result


# ==========================================
# Resolve Course Match with Keyword Rules
# ==========================================

def resolve_course_match_with_rules(
    course_name: str,
    alias_index: dict,
    knowledge_base_courses: list,
    keyword_rules: list | None = None,
    rule_target_index: dict | None = None,
    suffix_rules: dict | None = None,
    course_index: dict | None = None,
    student_major: str | None = None,
    special_config: dict | None = None,
    full_knowledge_base_courses: list | None = None
) -> dict:

    # --------------------------------------
    # Layer 0: Practical Course Matching
    # --------------------------------------

    practical_result = resolve_practical_course_match(
        course_name=course_name,
        knowledge_base_courses=(
            full_knowledge_base_courses
            if full_knowledge_base_courses is not None
            else knowledge_base_courses
        ),
        config=special_config
    )

    if practical_result["status"] == "matched":
        for candidate in practical_result["candidates"]:
            candidate.setdefault("matched_name", course_name)
        return practical_result

    # --------------------------------------
    # Layer 1: Existing Course Matching
    # --------------------------------------

    result = resolve_course_match(
        course_name=course_name,
        alias_index=alias_index
    )

    # Preserve successful matches.

    if result["status"] == "matched":
        return result

    # Preserve existing alias candidates
    # and ambiguous matching results.

    if result.get("candidates"):
        return result

    # --------------------------------------
    # Layer 2: Keyword Rule Matching
    # --------------------------------------

    keyword_result = resolve_keyword_course_match(
        course_name=course_name,
        knowledge_base_courses=knowledge_base_courses,
        rules=keyword_rules,
        target_index=rule_target_index
    )

    if keyword_result["status"] != "unmatched":
        return keyword_result

    # --------------------------------------
    # Layer 3: Application Suffix Matching
    # --------------------------------------

    if suffix_rules is None:
        suffix_rules = load_suffix_rules()

    if course_index is None:
        excluded_ids = get_excluded_course_ids(
            purpose="semantic_matching"
        )
        course_index = {
            course["course_id"]: course
            for course in knowledge_base_courses
            if course["course_id"] not in excluded_ids
        }

    suffix_result = resolve_suffix_course_match(
        course_name=course_name,
        alias_index=alias_index,
        course_index=course_index,
        config=suffix_rules,
        student_major=student_major
    )

    return suffix_result


# ==========================================
# Apply Course Match
# ==========================================

def apply_course_match(
    course: dict,
    match_result: dict
) -> dict:

    updated_course = deepcopy(course)

    original_course_id = course.get(
        "course_id"
    )

    new_course_id = match_result.get(
        "course_id"
    )

    updated_course["course_id"] = (
        new_course_id
    )

    updated_course["matching"] = {
        "status": match_result["status"],
        "method": match_result["method"]
    }

    # Reset classification when the linked course changes

    if original_course_id != new_course_id:

        updated_course["classification"] = (
            create_empty_classification()
        )

    # Automatically classify general electives

    if (
        match_result["status"] == "matched"
        and is_general_elective_course(new_course_id)
    ):

        updated_course["classification"] = {
            "course_category": {
                "primary": "General Elective",
                "secondary": None
            },
            "classification_method": (
                "manual"
                if match_result["method"] == "manual"
                else "rule"
            ),
            "status": "classified"
        }

    # Automatically classify practical courses

    elif (
        match_result["status"] == "matched"
        and match_result["method"] == "practical_rule"
    ):

        updated_course["classification"] = {
            "course_category": deepcopy(
                match_result["course_category"]
            ),
            "classification_method": "rule",
            "status": "classified"
        }

    return updated_course


# ==========================================
# Match Transcript Courses
# ==========================================

def match_transcript_courses(
    transcript: dict,
    knowledge_base_courses: list,
    force_rematch: bool = False
) -> dict:

    validate_transcript(transcript)

    updated_transcript = deepcopy(transcript)

    excluded_course_ids = get_excluded_course_ids(
        purpose="semantic_matching"
    )

    matching_courses = [
        course
        for course in knowledge_base_courses
        if course["course_id"] not in excluded_course_ids
    ]

    alias_index = build_alias_index(
        matching_courses
    )

    keyword_rules = get_enabled_matching_rules()
    rule_target_index = build_rule_target_index(matching_courses)
    suffix_rules = load_suffix_rules()
    course_index = {
        course["course_id"]: course
        for course in matching_courses
    }
    student_major = transcript.get("major")
    special_config = load_special_courses()

    valid_course_ids = {
        course["course_id"]
        for course in knowledge_base_courses
    }

    updated_courses = []

    for course in updated_transcript["courses"]:

        matching = course.get(
            "matching",
            {}
        )

        course_id = course.get(
            "course_id"
        )

        # Preserve manually confirmed matches

        if (
            matching.get("status") == "matched"
            and matching.get("method") == "manual"
            and course_id in valid_course_ids
        ):

            updated_courses.append(course)

            continue

        # Apply practical rules before preserving existing automatic matches.
        practical_result = resolve_practical_course_match(
            course_name=course["course_name"],
            knowledge_base_courses=knowledge_base_courses,
            config=special_config
        )

        if practical_result["status"] == "matched":
            updated_courses.append(
                apply_course_match(course, practical_result)
            )
            continue

        # Preserve existing valid matches

        if (
            not force_rematch
            and matching.get("status") == "matched"
            and course_id in valid_course_ids
        ):

            updated_courses.append(course)

            continue

        # Search knowledge base

        match_result = resolve_course_match_with_rules(
            course_name=course["course_name"],
            alias_index=alias_index,
            knowledge_base_courses=matching_courses,
            keyword_rules=keyword_rules,
            rule_target_index=rule_target_index,
            suffix_rules=suffix_rules,
            course_index=course_index,
            student_major=student_major,
            special_config=special_config,
            full_knowledge_base_courses=knowledge_base_courses
        )

        updated_course = apply_course_match(
            course=course,
            match_result=match_result
        )

        updated_courses.append(
            updated_course
        )

    updated_transcript["courses"] = (
        updated_courses
    )

    updated_transcript["course_count"] = len(
        updated_courses
    )

    validate_transcript(
        updated_transcript
    )

    return updated_transcript


# ==========================================
# Get Matching Candidates
# ==========================================

def get_matching_candidates(
    transcript: dict,
    knowledge_base_courses: list
) -> list:

    excluded_course_ids = get_excluded_course_ids(
        purpose="semantic_matching"
    )
    matching_courses = [
        course for course in knowledge_base_courses
        if course["course_id"] not in excluded_course_ids
    ]
    alias_index = build_alias_index(matching_courses)
    keyword_rules = get_enabled_matching_rules()
    rule_target_index = build_rule_target_index(matching_courses)
    suffix_rules = load_suffix_rules()
    course_index = {
        course["course_id"]: course
        for course in matching_courses
    }
    student_major = transcript.get("major")
    special_config = load_special_courses()

    results = []

    for course in transcript.get("courses", []):

        matching = course.get(
            "matching",
            {}
        )

        if matching.get("status") not in (
            "review_required",
            "unmatched"
        ):

            continue

        match_result = resolve_course_match_with_rules(
            course_name=course["course_name"],
            alias_index=alias_index,
            knowledge_base_courses=matching_courses,
            keyword_rules=keyword_rules,
            rule_target_index=rule_target_index,
            suffix_rules=suffix_rules,
            course_index=course_index,
            student_major=student_major,
            special_config=special_config,
            full_knowledge_base_courses=knowledge_base_courses
        )

        results.append({
            "course_no": course["course_no"],
            "course_name": course["course_name"],
            "status": matching["status"],
            "candidate_count": len(
                match_result["candidates"]
            ),
            "candidates": match_result["candidates"],
            "matched_rules": match_result.get("matched_rules", []),
            "warnings": match_result.get("warnings", [])
        })

    return results


# ==========================================
# Get Matching Summary
# ==========================================

def get_matching_summary(
    transcript: dict
) -> dict:

    courses = transcript.get(
        "courses",
        []
    )

    summary = {
        "total": len(courses),
        "pending": 0,
        "matched": 0,
        "review_required": 0,
        "unmatched": 0,
        "canonical": 0,
        "alias": 0,
        "verified_alias": 0,
        "sequence_cleaned": 0,
        "keyword_rule": 0,
        "keyword_rule_review_required": 0,
        "suffix_cleaned": 0,
        "suffix_cleaned_review_required": 0,
        "practical_rule": 0,
        "manual": 0
    }

    for course in courses:

        matching = course.get(
            "matching",
            {}
        )

        status = matching.get("status")

        method = matching.get("method")

        if status in (
            "pending",
            "matched",
            "review_required",
            "unmatched"
        ):

            summary[status] += 1

        if (
            status == "matched"
            and method in (
                "canonical",
                "alias",
                "verified_alias",
                "sequence_cleaned",
                "keyword_rule",
                "suffix_cleaned",
                "practical_rule",
                "manual"
            )
        ):

            summary[method] += 1

        if status == "review_required" and method == "keyword_rule":
            summary["keyword_rule_review_required"] += 1

        if status == "review_required" and method == "suffix_cleaned":
            summary["suffix_cleaned_review_required"] += 1

    summary["matching_progress"] = (
        summary["matched"] / summary["total"]
        if summary["total"] > 0
        else 0
    )

    return summary

# ==========================================
# Get Transcript Course
# ==========================================

def get_transcript_course(
    transcript: dict,
    course_no: int
) -> dict:

    for course in transcript.get("courses", []):

        if course["course_no"] == course_no:

            return course

    raise ValueError(
        f"Transcript course not found: {course_no}"
    )


# ==========================================
# Confirm Manual Course Match
# ==========================================

def confirm_course_match(
    transcript: dict,
    course_no: int,
    course_id: str,
    knowledge_base_courses: list
) -> dict:

    validate_transcript(transcript)

    valid_course_ids = {
        course["course_id"]
        for course in knowledge_base_courses
    }

    if course_id not in valid_course_ids:

        raise ValueError(
            f"Knowledge base course not found: {course_id}"
        )

    updated_transcript = deepcopy(transcript)

    course = get_transcript_course(
        transcript=updated_transcript,
        course_no=course_no
    )

    match_result = {
        "course_id": course_id,
        "status": "matched",
        "method": "manual"
    }

    updated_course = apply_course_match(
        course=course,
        match_result=match_result
    )

    course.update(updated_course)

    validate_transcript(updated_transcript)

    return updated_transcript


# ==========================================
# Remove Course Match
# ==========================================

def remove_course_match(
    transcript: dict,
    course_no: int
) -> dict:

    validate_transcript(transcript)

    updated_transcript = deepcopy(transcript)

    course = get_transcript_course(
        transcript=updated_transcript,
        course_no=course_no
    )

    course["course_id"] = None

    course["matching"] = {
        "status": "pending",
        "method": None
    }

    course["classification"] = (
        create_empty_classification()
    )

    validate_transcript(updated_transcript)

    return updated_transcript


# ==========================================
# Get Courses Requiring Manual Matching
# ==========================================

def get_manual_matching_courses(
    transcript: dict,
    knowledge_base_courses: list,
    include_matched: bool = False
) -> list:

    valid_course_ids = {
        course["course_id"]
        for course in knowledge_base_courses
    }

    result = []

    for course in transcript.get("courses", []):

        matching = course.get("matching", {})

        status = matching.get("status", "pending")

        course_id = course.get("course_id")

        reference_missing = (
            status == "matched"
            and course_id not in valid_course_ids
        )

        if (
            include_matched
            or status != "matched"
            or reference_missing
        ):

            result.append({
                "course_no": course["course_no"],
                "course_name": course["course_name"],
                "grade": course.get("grade"),
                "course_id": course_id,
                "matching_status": (
                    "reference_missing"
                    if reference_missing
                    else status
                )
            })

    return result

# ==========================================
# Search Knowledge Base Courses
# ==========================================

def search_knowledge_base_courses(
    query: str,
    knowledge_base_courses: list,
    limit: int = 50
) -> list:

    matching_key = generate_matching_key(
        query or ""
    )

    results = []

    for course in knowledge_base_courses:

        searchable_values = [
            course.get("course_id"),
            course.get("course_name"),
            course.get("course_name_en"),
            *course.get("aliases", [])
        ]

        searchable_keys = [
            generate_matching_key(value)
            for value in searchable_values
            if isinstance(value, str) and value.strip()
        ]

        if not matching_key:

            score = 0

        elif matching_key in searchable_keys:

            score = 2

        elif any(
            matching_key in key
            for key in searchable_keys
        ):

            score = 1

        else:

            continue

        results.append({
            "course_id": course["course_id"],
            "course_name": course["course_name"],
            "course_name_en": course.get(
                "course_name_en"
            ),
            "data_status": course.get(
                "data_status",
                "pending"
            ),
            "score": score
        })

    results.sort(
        key=lambda item: (
            -item["score"],
            item["course_name"],
            item["course_id"]
        )
    )

    return results[:limit]