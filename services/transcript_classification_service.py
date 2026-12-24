from copy import deepcopy

from models.transcript import (
    create_empty_classification,
    validate_course_category,
    validate_transcript
)

from services.course_context_service import (
    classify_course_context
)

from services.transcript_matching_service import (
    get_transcript_course
)

from services.course_classification_service import (
    classify_courses
)

from services.special_course_service import (
    get_general_elective_course_id
)

# ==========================================
# Build Transcript Rule Results
# ==========================================

def build_transcript_rule_results(
    transcript: dict
) -> dict:

    courses = transcript["courses"]

    if not courses:
        return {}

    course_names = [
        course["course_name"]
        for course in courses
    ]

    results = classify_courses(course_names)

    if len(results) != len(courses):

        raise ValueError(
            "Classification rule results do not "
            "match transcript courses."
        )

    return {
        course["course_no"]: result
        for course, result in zip(
            courses,
            results
        )
    }

# ==========================================
# Classify Transcript Courses
# ==========================================

def classify_transcript_courses(
    transcript: dict,
    knowledge_base_courses: list,
    rule_results: dict | None = None,
    force_reclassify: bool = False
) -> dict:

    validate_transcript(transcript)

    updated_transcript = deepcopy(transcript)

    student_major = updated_transcript["major"]

    elective_course_id = get_general_elective_course_id()

    course_index = {
        course["course_id"]: course
        for course in knowledge_base_courses
    }

    # --------------------------------------
    # Execute classification rules
    # --------------------------------------

    if rule_results is None:

        rule_results = build_transcript_rule_results(
            updated_transcript
        )

    # --------------------------------------
    # Classify individual courses
    # --------------------------------------

    for course in updated_transcript["courses"]:

        classification = course["classification"]

        matching = course["matching"]

        course_id = course["course_id"]

        # Preserve manual classifications

        # Retrieve linked knowledge base course

        linked_course = (
            course_index.get(course_id)
            if matching["status"] == "matched"
            else None
        )

        # Automatically classify general electives

        if (
            linked_course is not None
            and linked_course.get(
                "course_category", {}
            ).get("primary") == "General Elective"
        ):

            course["classification"] = {
                "course_category": {
                    "primary": "General Elective",
                    "secondary": None
                },
                "classification_method": "rule",
                "status": "classified"
            }

            continue

        # Automatically classify assigned general electives

        if (
            course_id == elective_course_id
            and matching["status"] == "matched"
        ):

            course["classification"] = {
                "course_category": {
                    "primary": "General Elective",
                    "secondary": None
                },
                "classification_method": "manual",
                "status": "classified"
            }

            continue

        # Preserve manual classifications

        if (
            classification["status"] == "classified"
            and classification["classification_method"]
            == "manual"
        ):
            continue

        # Retrieve rule classification result

        rule_result = rule_results.get(
            course["course_no"]
        )

        # Build context for unmatched courses

        if linked_course is None:

            context_course = {
                "course_id": None,
                "course_name": course["course_name"],
                "course_category": {
                    "primary": None,
                    "secondary": None
                },
                "course_tags": [],
                "major_categories": {}
            }

        else:

            context_course = linked_course

        # Preserve existing valid classifications
        # unless reclassification is requested

        if (
            not force_reclassify
            and classification["status"] == "classified"
            and (
                linked_course is not None
                or classification["classification_method"]
                == "rule"
            )
        ):
            continue

        # ----------------------------------
        # Execute context classification
        # ----------------------------------

        result = classify_course_context(
            course=context_course,
            student_major=student_major,
            rule_result=rule_result
        )

        # ----------------------------------
        # Save confirmed classification
        # ----------------------------------

        if result["status"] == "classified":

            course["classification"] = {
                "course_category": deepcopy(
                    result["course_category"]
                ),
                "classification_method": result[
                    "classification_method"
                ],
                "status": "classified"
            }

        # ----------------------------------
        # Mark classification for review
        # ----------------------------------

        else:

            course["classification"] = {
                "course_category": {
                    "primary": None,
                    "secondary": None
                },
                "classification_method": result.get(
                    "classification_method"
                ),
                "status": "review_required"
            }

    validate_transcript(updated_transcript)

    return updated_transcript

# ==========================================
# Confirm Manual Classification
# ==========================================

def confirm_course_classification(
    transcript: dict,
    course_no: int,
    primary: str,
    secondary: str | None = None
) -> dict:

    validate_transcript(transcript)

    category = {
        "primary": primary,
        "secondary": secondary
    }

    validate_course_category(category)

    if primary is None:

        raise ValueError(
            "A primary category is required."
        )

    updated_transcript = deepcopy(transcript)

    course = get_transcript_course(
        transcript=updated_transcript,
        course_no=course_no
    )

    course["classification"] = {
        "course_category": category,
        "classification_method": "manual",
        "status": "classified"
    }

    validate_transcript(updated_transcript)

    return updated_transcript


# ==========================================
# Reset Course Classification
# ==========================================

def reset_course_classification(
    transcript: dict,
    course_no: int
) -> dict:

    validate_transcript(transcript)

    updated_transcript = deepcopy(transcript)

    course = get_transcript_course(
        transcript=updated_transcript,
        course_no=course_no
    )

    course["classification"] = (
        create_empty_classification()
    )

    validate_transcript(updated_transcript)

    return updated_transcript


# ==========================================
# Get Classification Review Courses
# ==========================================

def get_classification_review_courses(
    transcript: dict,
    include_classified: bool = False
) -> list:

    elective_course_id = get_general_elective_course_id()

    return [
        deepcopy(course)
        for course in transcript["courses"]
        if not (
            course.get("course_id") == elective_course_id
            and course["matching"]["status"] == "matched"
        )
        and (
            include_classified
            or course["classification"]["status"]
            != "classified"
        )
    ]

# ==========================================
# Get Classification Summary
# ==========================================

def get_classification_summary(
    transcript: dict
) -> dict:

    courses = transcript["courses"]

    summary = {
        "total": len(courses),
        "pending": 0,
        "classified": 0,
        "review_required": 0,
        "rule": 0,
        "major_context": 0,
        "manual": 0,
        "category_distribution": {}
    }

    for course in courses:

        classification = course["classification"]

        status = classification["status"]

        method = classification[
            "classification_method"
        ]

        summary[status] += 1

        if status != "classified":
            continue

        if method in ("rule", "major_context", "manual"):

            summary[method] += 1

        primary = classification[
            "course_category"
        ]["primary"]

        distribution = summary[
            "category_distribution"
        ]

        distribution[primary] = (
            distribution.get(primary, 0) + 1
        )

    summary["classification_progress"] = (
        summary["classified"] / summary["total"]
        if summary["total"]
        else 0
    )

    return summary