from repositories.course_repository import (
    COURSE_LOCK,
    load_all_courses,
    save_course,
)

from services.course_cleaning_service import (
    clean_course_name,
    load_cleaning_rules,
    is_protected_course,
)

from services.course_suffix_service import (
    clean_course_suffix,
    is_theoretical_course,
)

from services.course_normalization_service import (
    normalize_course_name,
    generate_matching_key,
)

from services.course_alias_service import (
    build_alias_index,
    search_course_by_alias,
)

from services.special_course_service import (
    get_excluded_course_ids,
)

# ==========================================
# Extract Learnable Alias
# ==========================================

def extract_learnable_alias(
    course_name: str
) -> dict:

    if not isinstance(course_name, str):

        raise ValueError(
            "Course name must be a string."
        )

    normalized_name = normalize_course_name(
        course_name
    )

    # --------------------------------------
    # Step 1: Clean Course Sequence
    # --------------------------------------

    cleaning_rules = load_cleaning_rules()

    if is_protected_course(
        normalized_name,
        cleaning_rules
    ):

        sequence_result = {
            "base_name": normalized_name,
            "sequence": None,
            "removed_tokens": []
        }

    else:

        sequence_result = clean_course_name(
            normalized_name
        )

    sequence_cleaned_name = (
        sequence_result["base_name"]
    )

    # --------------------------------------
    # Step 2: Clean Course Suffix
    # --------------------------------------

    suffix_result = clean_course_suffix(
        sequence_cleaned_name
    )

    alias = suffix_result["base_name"].strip()

    matching_key = generate_matching_key(
        alias
    )

    # --------------------------------------
    # Step 3: Build Extraction Result
    # --------------------------------------

    return {

        "original_name": course_name,

        "normalized_name": normalized_name,

        "sequence_cleaned_name":
            sequence_cleaned_name,

        "alias": alias,

        "matching_key": matching_key,

        "removed_sequence":
            sequence_result["sequence"],

        "removed_tokens":
            sequence_result["removed_tokens"],

        "removed_suffix":
            suffix_result["removed_suffix"],

        "warnings":
            list(suffix_result["warnings"]),

        "is_changed": (
            course_name != alias
        )
    }


# ==========================================
# Check Alias Conflict
# ==========================================

def check_alias_conflict(
    alias: str,
    target_course_id: str,
    knowledge_base_courses: list
) -> dict:

    alias_index = build_alias_index(
        knowledge_base_courses
    )

    search_result = search_course_by_alias(
        course_name=alias,
        alias_index=alias_index
    )

    candidates = search_result["candidates"]

    conflicting_courses = [

        candidate

        for candidate in candidates

        if candidate["course_id"]
        != target_course_id
    ]

    already_exists = any(

        candidate["course_id"]
        == target_course_id

        for candidate in candidates
    )

    return {

        "alias": alias,

        "target_course_id":
            target_course_id,

        "has_conflict":
            bool(conflicting_courses),

        "already_exists":
            already_exists,

        "conflicting_courses":
            conflicting_courses,

        "candidates":
            candidates
    }


# ==========================================
# Evaluate Learnable Alias
# ==========================================

def evaluate_learnable_alias(
    course_name: str,
    target_course_id: str,
    knowledge_base_courses: list
) -> dict:

    target_course = next(

        (
            course
            for course in knowledge_base_courses
            if course["course_id"] == target_course_id
        ),

        None
    )

    if target_course is None:

        raise ValueError(
            f"Target course not found: "
            f"{target_course_id}"
        )

    extraction = extract_learnable_alias(
        course_name
    )

    alias = extraction["alias"]

    result = {

        "course_name": course_name,

        "target_course_id":
            target_course_id,

        "target_course_name":
            target_course["course_name"],

        "alias": alias,

        "status": None,

        "can_add": False,

        "extraction": extraction,

        "conflicting_courses": []
    }

    # --------------------------------------
    # Empty Alias
    # --------------------------------------

    if not extraction["matching_key"]:

        result["status"] = "empty_alias"

        return result

    # --------------------------------------
    # Check Duplicate and Conflict
    # --------------------------------------

    conflict_result = check_alias_conflict(
        alias=alias,
        target_course_id=target_course_id,
        knowledge_base_courses=knowledge_base_courses
    )

    if conflict_result["has_conflict"]:

        result["status"] = "conflict"

        result["conflicting_courses"] = (
            conflict_result["conflicting_courses"]
        )

        return result

    if conflict_result["already_exists"]:

        result["status"] = "already_exists"

        return result

    # --------------------------------------
    # Alias Can Be Added
    # --------------------------------------

    result["status"] = "ready"

    result["can_add"] = True

    return result

# ==========================================
# Learn and Persist Course Alias
# ==========================================

def learn_course_alias(
    course_name: str,
    target_course_id: str,
    student_major: str | None = None
) -> dict:

    with COURSE_LOCK:

        # ----------------------------------
        # Load Latest Knowledge Base
        # ----------------------------------

        knowledge_base_courses = (
            load_all_courses()
        )

        target_course = next(

            (
                course
                for course in knowledge_base_courses
                if course["course_id"]
                == target_course_id
            ),

            None
        )

        if target_course is None:

            raise ValueError(
                f"Target course not found: "
                f"{target_course_id}"
            )

        # ----------------------------------
        # Exclude Special Courses
        # ----------------------------------

        excluded_ids = get_excluded_course_ids(
            purpose="semantic_matching"
        )

        if target_course_id in excluded_ids:

            return {

                "course_name": course_name,

                "target_course_id":
                    target_course_id,

                "target_course_name":
                    target_course["course_name"],

                "alias": None,

                "status": "excluded_course",

                "can_add": False,

                "saved": False,

                "conflicting_courses": []
            }

        # ----------------------------------
        # Evaluate Learnable Alias
        # ----------------------------------

        result = evaluate_learnable_alias(
            course_name=course_name,
            target_course_id=target_course_id,
            knowledge_base_courses=knowledge_base_courses
        )

        result["saved"] = False

        if not result["can_add"]:

            return result

        # ----------------------------------
        # Protect Suffix-based Alias Learning
        # ----------------------------------

        removed_suffix = result[
            "extraction"
        ]["removed_suffix"]

        if removed_suffix is not None:

            if not is_theoretical_course(
                course=target_course,
                student_major=student_major
            ):

                result["status"] = (
                    "target_not_theoretical"
                )

                result["can_add"] = False

                return result

        # ----------------------------------
        # Append Alias
        # ----------------------------------

        alias = result["alias"]

        candidate = target_course.copy()

        candidate["aliases"] = [

            *target_course.get("aliases", []),

            alias
        ]

        # ----------------------------------
        # Persist Updated Course
        # ----------------------------------

        saved_course = save_course(
            candidate
        )

        # ----------------------------------
        # Build Learning Result
        # ----------------------------------

        result.update({

            "status": "added",

            "saved": True,

            "alias_count": len(
                saved_course["aliases"]
            ),

        })

        return result

# ==========================================
# Manual Test
# ==========================================

if __name__ == "__main__":

    import json

    test_courses = [

        "高等数学（一）",
        "高等数学A2",
        "单片机原理及应用",
        "数据库系统原理与应用（二）",
        "传感器技术及其应用",
        "计算机网络基础",
        "数字电路实验2",
        "自动控制原理课程设计",
        "Python 3",
        "HTML5"
    ]

    for course_name in test_courses:

        result = extract_learnable_alias(
            course_name
        )

        print(
            json.dumps(
                result,
                ensure_ascii=False,
                indent=4
            )
        )