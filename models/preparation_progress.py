
from models.tutoring_session import (
    PREPARATION_STATUSES,
    TUTORING_LANGUAGES,
    get_current_timestamp,
    _validate_text,
    _validate_positive_integer,
    _validate_timestamp,
    _validate_list,
    _validate_required_fields,
    validate_course_assessment,
    validate_knowledge_assessment,
)


# ============================================================
# 1. Constants
# ============================================================

PREPARATION_PROGRESS_SCHEMA_VERSION = "1.0"

TARGET_LANGUAGES = (
    "en",
    "de",
)

DEFAULT_PREPARATION_STATUS = "not_prepared"

PREPARATION_STATUS_LABELS = {
    "not_prepared": "未准备",
    "prepared": "已准备",
    "needs_improvement": "待优化",
    "prepared_cn": "已中文准备",
    "prepared_foreign": "已英语/德语准备",
}

PREPARATION_STATUS_COLORS = {
    "not_prepared": "#94A3B8",
    "prepared": "#60A5FA",
    "needs_improvement": "#E6A23C",
    "prepared_cn": "#818CF8",
    "prepared_foreign": "#22A06B",
}


# ============================================================
# 2. Preparation Progress Creation
# ============================================================

def create_preparation_progress(
    student_id: str,
    target_language: str = "en",
) -> dict:
    """Create an empty student preparation progress record."""

    progress = {
        "schema_version": PREPARATION_PROGRESS_SCHEMA_VERSION,
        "student_id": student_id,
        "target_language": target_language,
        "updated_at": get_current_timestamp(),
        "courses": [],
    }

    validate_preparation_progress(progress)

    return progress


# ============================================================
# 3. Course Progress Creation
# ============================================================

def create_course_progress(
    course_no: int,
    course_id: str | None,
    course_name: str,
) -> dict:
    """Create an empty course preparation record."""

    course_progress = {
        "course_no": course_no,
        "course_id": course_id,
        "course_name": course_name,
        "preparation_status": DEFAULT_PREPARATION_STATUS,
        "latest_assessment": None,
        "manual_update": None,
        "knowledge_points": [],
    }

    validate_course_progress(course_progress)

    return course_progress


# ============================================================
# 4. Knowledge Point Progress Creation
# ============================================================

def create_knowledge_point_progress(
    topic: str,
    topic_en: str,
    knowledge_point: str,
    knowledge_point_en: str,
) -> dict:
    """Create an empty knowledge-point preparation record."""

    point_progress = {
        "topic": topic,
        "topic_en": topic_en,
        "knowledge_point": knowledge_point,
        "knowledge_point_en": knowledge_point_en,
        "preparation_status": DEFAULT_PREPARATION_STATUS,
        "latest_assessment": None,
        "manual_update": None,
    }

    validate_knowledge_point_progress(point_progress)

    return point_progress


# ============================================================
# 5. Latest Assessment Creation
# ============================================================

def create_latest_assessment(
    session_number: int,
    assessment_id: str,
    assessment_language: str,
    comment: str,
    assessed_at: str,
) -> dict:
    """Create a reference to the latest assessment."""

    latest_assessment = {
        "session_number": session_number,
        "assessment_id": assessment_id,
        "assessment_language": assessment_language,
        "comment": comment,
        "assessed_at": assessed_at,
    }

    validate_latest_assessment(latest_assessment)

    return latest_assessment


def create_latest_assessment_from_record(
    session_number: int,
    assessment: dict,
) -> dict:
    """Create a latest assessment from a session record."""

    if "knowledge_point" in assessment:
        validate_knowledge_assessment(assessment)
    else:
        validate_course_assessment(assessment)

    return create_latest_assessment(
        session_number=session_number,
        assessment_id=assessment["assessment_id"],
        assessment_language=assessment["assessment_language"],
        comment=assessment["comment"],
        assessed_at=assessment["assessed_at"],
    )


# ============================================================
# 6. Status Validation
# ============================================================

def validate_preparation_status(status: str) -> bool:
    """Validate a preparation status."""

    if status not in PREPARATION_STATUSES:
        raise ValueError(
            f"Invalid preparation status: {status}"
        )

    return True


# ============================================================
# 7. Latest Assessment Validation
# ============================================================

def validate_latest_assessment(
    assessment: dict | None,
) -> bool:
    """Validate the latest assessment reference."""

    if assessment is None:
        return True

    required_fields = (
        "session_number",
        "assessment_id",
        "assessment_language",
        "comment",
        "assessed_at",
    )

    _validate_required_fields(
        assessment,
        required_fields,
        "Latest assessment",
    )

    _validate_positive_integer(
        assessment["session_number"],
        "session_number",
    )

    _validate_text(
        assessment["assessment_id"],
        "assessment_id",
        required=True,
    )

    if (
        assessment["assessment_language"]
        not in TUTORING_LANGUAGES
    ):
        raise ValueError(
            "Invalid assessment language."
        )

    _validate_text(
        assessment["comment"],
        "comment",
    )

    _validate_timestamp(
        assessment["assessed_at"],
        "assessed_at",
        required=True,
    )

    return True

# ============================================================
# Manual Preparation Update Validation
# ============================================================

def validate_manual_update(
    manual_update: dict | None,
) -> bool:
    """Validate a manual preparation status update."""

    if manual_update is None:
        return True

    required_fields = (
        "updated_at",
        "target_language",
        "preparation_status",
    )

    _validate_required_fields(
        manual_update,
        required_fields,
        "Manual preparation update",
    )

    _validate_timestamp(
        manual_update["updated_at"],
        "manual_update.updated_at",
        required=True,
    )

    if (
        manual_update["target_language"]
        not in TARGET_LANGUAGES
    ):
        raise ValueError(
            "Invalid manual update target language."
        )

    validate_preparation_status(
        manual_update["preparation_status"]
    )

    return True

# ============================================================
# 8. Knowledge Point Progress Validation
# ============================================================


def validate_knowledge_point_progress(
    point_progress: dict,
) -> bool:
    """Validate a knowledge-point preparation record."""

    required_fields = (
        "topic",
        "topic_en",
        "knowledge_point",
        "knowledge_point_en",
        "preparation_status",
        "latest_assessment",
    )

    _validate_required_fields(
        point_progress,
        required_fields,
        "Knowledge point progress",
    )

    for field in (
        "topic",
        "topic_en",
        "knowledge_point",
        "knowledge_point_en",
    ):

        _validate_text(
            point_progress[field],
            field,
            required=True,
        )

    validate_preparation_status(
        point_progress["preparation_status"]
    )

    validate_latest_assessment(
        point_progress["latest_assessment"]
    )

    manual_update = point_progress.get(
        "manual_update"
    )

    validate_manual_update(
        manual_update
    )

    if (
        point_progress["latest_assessment"] is None
        and manual_update is None
        and point_progress["preparation_status"]
        != DEFAULT_PREPARATION_STATUS
    ):

        raise ValueError(
            "A non-default preparation status requires "
            "an assessment or a manual update."
        )

    return True



# ============================================================
# 9. Course Progress Validation
# ============================================================


def validate_course_progress(
    course_progress: dict,
) -> bool:
    """Validate a course preparation record."""

    required_fields = (
        "course_no",
        "course_id",
        "course_name",
        "preparation_status",
        "latest_assessment",
        "knowledge_points",
    )

    _validate_required_fields(
        course_progress,
        required_fields,
        "Course progress",
    )

    _validate_positive_integer(
        course_progress["course_no"],
        "course_no",
    )

    if course_progress["course_id"] is not None:

        _validate_text(
            course_progress["course_id"],
            "course_id",
            required=True,
        )

    _validate_text(
        course_progress["course_name"],
        "course_name",
        required=True,
    )

    validate_preparation_status(
        course_progress["preparation_status"]
    )

    validate_latest_assessment(
        course_progress["latest_assessment"]
    )

    manual_update = course_progress.get(
        "manual_update"
    )

    validate_manual_update(
        manual_update
    )

    if (
        course_progress["latest_assessment"] is None
        and manual_update is None
        and course_progress["preparation_status"]
        != DEFAULT_PREPARATION_STATUS
    ):

        raise ValueError(
            "A non-default course status requires "
            "an assessment or a manual update."
        )

    knowledge_points = course_progress[
        "knowledge_points"
    ]

    _validate_list(
        knowledge_points,
        "knowledge_points",
    )

    if (
        course_progress["course_id"] is None
        and knowledge_points
    ):

        raise ValueError(
            "Knowledge point progress requires "
            "a linked knowledge base course."
        )

    point_keys = set()

    for point in knowledge_points:

        validate_knowledge_point_progress(
            point
        )

        point_key = (
            point["topic"].strip(),
            point["knowledge_point"].strip(),
        )

        if point_key in point_keys:

            raise ValueError(
                f"Duplicate knowledge point: {point_key}"
            )

        point_keys.add(
            point_key
        )

    return True



# ============================================================
# 10. Complete Preparation Progress Validation
# ============================================================


def validate_preparation_progress(
    progress: dict,
) -> bool:
    """Validate the complete student preparation record."""

    required_fields = (
        "schema_version",
        "student_id",
        "target_language",
        "updated_at",
        "courses",
    )

    _validate_required_fields(
        progress,
        required_fields,
        "Preparation progress",
    )

    if (
        progress["schema_version"]
        != PREPARATION_PROGRESS_SCHEMA_VERSION
    ):

        raise ValueError(
            "Unsupported preparation progress schema version."
        )

    _validate_text(
        progress["student_id"],
        "student_id",
        required=True,
    )

    if progress["target_language"] not in TARGET_LANGUAGES:

        raise ValueError(
            "Target language must be 'en' or 'de'."
        )

    updated_at = _validate_timestamp(
        progress["updated_at"],
        "updated_at",
        required=True,
    )

    _validate_list(
        progress["courses"],
        "courses",
    )

    course_keys = set()

    for course in progress["courses"]:

        validate_course_progress(
            course
        )

        course_key = (
            course["course_no"],
            course["course_id"],
            course["course_name"].strip(),
        )

        if course_key in course_keys:

            raise ValueError(
                f"Duplicate course progress: {course_key}"
            )

        course_keys.add(
            course_key
        )

        progress_items = [
            course,
            *course["knowledge_points"],
        ]

        for item in progress_items:

            assessment = item.get(
                "latest_assessment"
            )

            manual_update = item.get(
                "manual_update"
            )

            assessed_at = None
            manual_updated_at = None

            if assessment is not None:

                assessed_at = _validate_timestamp(
                    assessment["assessed_at"],
                    "assessed_at",
                    required=True,
                )

                if assessed_at > updated_at:

                    raise ValueError(
                        "Assessment timestamp cannot be later "
                        "than the progress update timestamp."
                    )

            if manual_update is not None:

                manual_updated_at = _validate_timestamp(
                    manual_update["updated_at"],
                    "manual_update.updated_at",
                    required=True,
                )

                if manual_updated_at > updated_at:

                    raise ValueError(
                        "Manual update timestamp cannot be later "
                        "than the progress update timestamp."
                    )

                # A manual update takes precedence
                # when it is at least as recent
                # as the latest assessment.

                if (
                    assessed_at is None
                    or manual_updated_at >= assessed_at
                ):

                    if (
                        item["preparation_status"]
                        != manual_update["preparation_status"]
                    ):

                        raise ValueError(
                            "Preparation status does not match "
                            "the latest manual update."
                        )

    return True

