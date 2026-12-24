
from datetime import datetime, timezone


# ============================================================
# 1. Constants
# ============================================================

TUTORING_SESSION_SCHEMA_VERSION = "1.0"

TUTORING_PHASES = {
    1: {
        "name": "介绍",
        "name_en": "Introduction",
    },
    2: {
        "name": "实践",
        "name_en": "Practice",
    },
    3: {
        "name": "中文模拟",
        "name_en": "Mock Exam in Chinese",
    },
    4: {
        "name": "外语模拟",
        "name_en": "Mock Exam in EN/DE",
    },
}

SESSION_STATUSES = (
    "in_progress",
    "completed",
)

TUTORING_LANGUAGES = (
    "zh",
    "en",
    "de",
)

PREPARATION_STATUSES = (
    "not_prepared",
    "prepared",
    "needs_improvement",
    "prepared_cn",
    "prepared_foreign",
)

HOMEWORK_REVIEW_STATUSES = (
    "pending",
    "partial",
    "completed",
)

FEEDBACK_SCORE_FIELDS = (
    "basic_knowledge",
    "language_expression",
    "knowledge_accuracy",
    "knowledge_analysis",
    "interaction",
    "attentiveness",
)

FEEDBACK_SCORE_RANGES = {
    "basic_knowledge": (1, 5),
    "language_expression": (1, 5),
    "knowledge_accuracy": (1, 5),
    "knowledge_analysis": (1, 5),
    "interaction": (4, 5),
    "attentiveness": (4, 5),
}


# ============================================================
# 2. Utility Functions
# ============================================================

def get_current_timestamp() -> str:
    """Return the current UTC timestamp."""

    return datetime.now(timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )


def get_phase_name(
    phase: int,
    language: str = "bilingual",
) -> str:
    """Return the name of a tutoring phase."""

    if type(phase) is not int or phase not in TUTORING_PHASES:
        raise ValueError(f"Invalid tutoring phase: {phase}")

    phase_info = TUTORING_PHASES[phase]

    if language == "en":
        return phase_info["name_en"]

    if language == "zh":
        return phase_info["name"]

    return f"{phase_info['name']} — {phase_info['name_en']}"


def _validate_text(value, field: str, required: bool = False):
    """Validate a text field."""

    if not isinstance(value, str):
        raise ValueError(f"{field} must be a string.")

    if required and not value.strip():
        raise ValueError(f"{field} cannot be empty.")


def _validate_positive_integer(value, field: str):
    """Validate a positive integer."""

    if type(value) is not int or value < 1:
        raise ValueError(
            f"{field} must be a positive integer."
        )


def _validate_timestamp(value, field: str, required=False):
    """Validate an ISO 8601 timestamp."""

    if value is None and not required:
        return None

    _validate_text(value, field, required=True)

    try:
        timestamp = datetime.fromisoformat(
            value.replace("Z", "+00:00")
        )
    except ValueError as exc:
        raise ValueError(
            f"{field} must be a valid ISO 8601 timestamp."
        ) from exc

    if timestamp.tzinfo is None:
        raise ValueError(
            f"{field} must include timezone information."
        )

    return timestamp


def _validate_dict(value, field: str):
    if not isinstance(value, dict):
        raise ValueError(f"{field} must be a dictionary.")


def _validate_list(value, field: str):
    if not isinstance(value, list):
        raise ValueError(f"{field} must be a list.")


def _validate_required_fields(data, fields, context):
    _validate_dict(data, context)

    missing = [
        field for field in fields
        if field not in data
    ]

    if missing:
        raise ValueError(
            f"{context} missing fields: {missing}"
        )


# ============================================================
# 3. Session Creation
# ============================================================

def create_tutoring_session(
    session_id: str,
    student_id: str,
    session_number: int,
    phase: int,
    language: str = "zh",
) -> dict:
    """Create a new tutoring session."""

    session = {
        "schema_version": TUTORING_SESSION_SCHEMA_VERSION,
        "session_id": session_id,
        "student_id": student_id,

        "session_info": {
            "session_number": session_number,
            "phase": phase,
            "status": "in_progress",
            "phase_completed": None,
            "phase_comment": "",
            "language": language,
            "started_at": get_current_timestamp(),
            "ended_at": None,
            "duration_minutes": None,
        },

        "course_assessments": [],

        "knowledge_assessments": [],

        "feedback": {
            "basic_knowledge": None,
            "language_expression": None,
            "knowledge_accuracy": None,
            "knowledge_analysis": None,
            "interaction": None,
            "attentiveness": None,
            "overall_score": None,
            "recommendations": "",
        },

        "assessment_metadata": {
            "rules_version": None,
            "suggested_knowledge_score": None,
            "knowledge_sample_count": 0,
            "knowledge_override_reason": "",
            "suggested_overall_score": None,
            "overall_override_reason": "",
        },

        "summary": {
            "overall_performance": "",
            "strengths": "",
            "weaknesses": "",
            "improvement_suggestions": "",
        },

        "homework": {
            "tasks": [],
            "precautions": "",
            "next_session_plan": "",
        },

        "homework_review": [],

        "outputs": {
            "feedback_excel": None,
            "summary_pdf": None,
        },
    }

    validate_tutoring_session(session)

    return session


# ============================================================
# 4. Assessment Creation
# ============================================================

def create_course_assessment(
    assessment_id: str,
    course_no: int,
    course_id: str | None,
    course_name: str,
    preparation_status: str,
    assessment_language: str = "zh",
    comment: str = "",
) -> dict:
    """Create a course-level assessment."""

    assessment = {
        "assessment_id": assessment_id,
        "course_no": course_no,
        "course_id": course_id,
        "course_name": course_name,
        "preparation_status": preparation_status,
        "assessment_language": assessment_language,
        "comment": comment,
        "assessed_at": get_current_timestamp(),
    }

    validate_course_assessment(assessment)

    return assessment


def create_knowledge_assessment(
    assessment_id: str,
    course_no: int,
    course_id: str,
    course_name: str,
    topic: str,
    topic_en: str,
    knowledge_point: str,
    knowledge_point_en: str,
    preparation_status: str,
    knowledge_score: int,
    assessment_language: str = "zh",
    comment: str = "",
) -> dict:
    """Create a knowledge-point assessment."""

    assessment = {
        "assessment_id": assessment_id,
        "course_no": course_no,
        "course_id": course_id,
        "course_name": course_name,
        "topic": topic,
        "topic_en": topic_en,
        "knowledge_point": knowledge_point,
        "knowledge_point_en": knowledge_point_en,
        "preparation_status": preparation_status,
        "knowledge_score": knowledge_score,
        "assessment_language": assessment_language,
        "comment": comment,
        "assessed_at": get_current_timestamp(),
    }

    validate_knowledge_assessment(assessment)

    return assessment


# ============================================================
# 5. Assessment Validation
# ============================================================

def validate_course_assessment(assessment: dict) -> bool:
    """Validate a course-level assessment."""

    required_fields = (
        "assessment_id",
        "course_no",
        "course_id",
        "course_name",
        "preparation_status",
        "assessment_language",
        "comment",
        "assessed_at",
    )

    _validate_required_fields(
        assessment,
        required_fields,
        "Course assessment",
    )

    _validate_text(
        assessment["assessment_id"],
        "assessment_id",
        required=True,
    )

    _validate_positive_integer(
        assessment["course_no"],
        "course_no",
    )

    if assessment["course_id"] is not None:
        _validate_text(
            assessment["course_id"],
            "course_id",
            required=True,
        )

    _validate_text(
        assessment["course_name"],
        "course_name",
        required=True,
    )

    if (
        assessment["preparation_status"]
        not in PREPARATION_STATUSES
    ):
        raise ValueError("Invalid preparation status.")

    if (
        assessment["assessment_language"]
        not in TUTORING_LANGUAGES
    ):
        raise ValueError("Invalid assessment language.")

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


def validate_knowledge_assessment(assessment: dict) -> bool:
    """Validate a knowledge-point assessment."""

    validate_course_assessment(assessment)

    required_fields = (
        "topic",
        "topic_en",
        "knowledge_point",
        "knowledge_point_en",
        "knowledge_score",
    )

    _validate_required_fields(
        assessment,
        required_fields,
        "Knowledge assessment",
    )

    _validate_text(
        assessment["course_id"],
        "course_id",
        required=True,
    )

    for field in (
        "topic",
        "topic_en",
        "knowledge_point",
        "knowledge_point_en",
    ):
        _validate_text(
            assessment[field],
            field,
            required=True,
        )

    score = assessment["knowledge_score"]

    if type(score) is not int or not 1 <= score <= 5:
        raise ValueError(
            "knowledge_score must be an integer from 1 to 5."
        )

    return True


# ============================================================
# 6. Session Information Validation
# ============================================================

def validate_session_info(session_info: dict) -> bool:
    """Validate session information and lifecycle."""

    required_fields = (
        "session_number",
        "phase",
        "status",
        "phase_completed",
        "phase_comment",
        "language",
        "started_at",
        "ended_at",
        "duration_minutes",
    )

    _validate_required_fields(
        session_info,
        required_fields,
        "Session information",
    )

    _validate_positive_integer(
        session_info["session_number"],
        "session_number",
    )

    phase = session_info["phase"]

    if type(phase) is not int or phase not in TUTORING_PHASES:
        raise ValueError("Tutoring phase must be from 1 to 4.")

    status = session_info["status"]

    if status not in SESSION_STATUSES:
        raise ValueError("Invalid tutoring session status.")

    if session_info["language"] not in TUTORING_LANGUAGES:
        raise ValueError("Invalid tutoring language.")

    phase_completed = session_info["phase_completed"]

    if (
        phase_completed is not None
        and type(phase_completed) is not bool
    ):
        raise ValueError(
            "phase_completed must be True, False or None."
        )

    _validate_text(
        session_info["phase_comment"],
        "phase_comment",
    )

    started_at = _validate_timestamp(
        session_info["started_at"],
        "started_at",
        required=True,
    )

    ended_at = _validate_timestamp(
        session_info["ended_at"],
        "ended_at",
    )

    duration = session_info["duration_minutes"]

    if duration is not None:
        if type(duration) is not int or duration < 0:
            raise ValueError("Invalid tutoring duration.")

    if status == "in_progress":

        if phase_completed is not None:
            raise ValueError(
                "An active session cannot have "
                "a final phase completion result."
            )

        if ended_at is not None or duration is not None:
            raise ValueError(
                "An active session cannot have an end time "
                "or final duration."
            )

    if status == "completed":

        if phase_completed is None:
            raise ValueError(
                "Phase completion must be evaluated."
            )

        if ended_at is None or duration is None:
            raise ValueError(
                "A completed session requires an end time "
                "and duration."
            )

        if ended_at < started_at:
            raise ValueError(
                "Session end time cannot precede start time."
            )

        expected_duration = int(
            (ended_at - started_at).total_seconds() // 60
        )

        if duration != expected_duration:
            raise ValueError(
                "Session duration does not match timestamps."
            )

    return True


# ============================================================
# 7. Feedback Validation
# ============================================================

def validate_feedback(
    feedback: dict,
    require_complete: bool = False,
) -> bool:
    """Validate internal tutoring feedback."""

    required_fields = (
        *FEEDBACK_SCORE_FIELDS,
        "overall_score",
        "recommendations",
    )

    _validate_required_fields(
        feedback,
        required_fields,
        "Feedback",
    )

    for field, score_range in FEEDBACK_SCORE_RANGES.items():

        score = feedback[field]

        if score is None:

            if require_complete:
                raise ValueError(
                    f"Missing feedback score: {field}"
                )

            continue

        minimum, maximum = score_range

        if (
            type(score) is not int
            or not minimum <= score <= maximum
        ):
            raise ValueError(
                f"{field} must be between "
                f"{minimum} and {maximum}."
            )

    overall_score = feedback["overall_score"]

    if overall_score is None:

        if require_complete:
            raise ValueError("Missing overall score.")

    elif (
        type(overall_score) is not int
        or not 0 <= overall_score <= 100
    ):
        raise ValueError(
            "overall_score must be between 0 and 100."
        )

    _validate_text(
        feedback["recommendations"],
        "recommendations",
        required=require_complete,
    )

    return True


def validate_assessment_metadata(metadata: dict) -> bool:
    """Validate scoring metadata."""

    required_fields = (
        "rules_version",
        "suggested_knowledge_score",
        "knowledge_sample_count",
        "knowledge_override_reason",
        "suggested_overall_score",
        "overall_override_reason",
    )

    _validate_required_fields(
        metadata,
        required_fields,
        "Assessment metadata",
    )

    if metadata["rules_version"] is not None:
        _validate_text(
            metadata["rules_version"],
            "rules_version",
            required=True,
        )

    for field, minimum, maximum in (
        ("suggested_knowledge_score", 1, 5),
        ("suggested_overall_score", 0, 100),
    ):
        value = metadata[field]

        if value is not None:
            if (
                type(value) not in (int, float)
                or not minimum <= value <= maximum
            ):
                raise ValueError(f"Invalid {field}.")

    count = metadata["knowledge_sample_count"]

    if type(count) is not int or count < 0:
        raise ValueError(
            "knowledge_sample_count must be non-negative."
        )

    for field in (
        "knowledge_override_reason",
        "overall_override_reason",
    ):
        _validate_text(metadata[field], field)

    return True


# ============================================================
# 8. Legacy Teaching Record Validation
# ============================================================

def validate_teaching_record(record: dict) -> bool:
    """Validate legacy teaching records for backward compatibility."""

    required_fields = (
        "material_id",
        "material_version",
        "current_slide_id",
        "covered_slides",
        "notes",
    )

    _validate_required_fields(
        record,
        required_fields,
        "Teaching record",
    )

    for field in (
        "material_id",
        "material_version",
        "current_slide_id",
    ):
        if record[field] is not None:
            _validate_text(
                record[field],
                field,
                required=True,
            )

    _validate_list(
        record["covered_slides"],
        "covered_slides",
    )

    for slide_id in record["covered_slides"]:
        _validate_text(
            slide_id,
            "slide_id",
            required=True,
        )

    if len(record["covered_slides"]) != len(
        set(record["covered_slides"])
    ):
        raise ValueError("Duplicate covered slide IDs.")

    if record["material_id"] is None:

        if (
            record["material_version"] is not None
            or record["current_slide_id"] is not None
            or record["covered_slides"]
        ):
            raise ValueError(
                "Slide progress requires a teaching material."
            )

    elif record["material_version"] is None:
        raise ValueError("Missing teaching material version.")

    _validate_text(record["notes"], "notes")

    return True


# ============================================================
# 9. Summary and Homework Validation
# ============================================================

def validate_summary(summary: dict) -> bool:
    """Validate the tutoring summary."""

    fields = (
        "overall_performance",
        "strengths",
        "weaknesses",
        "improvement_suggestions",
    )

    _validate_required_fields(
        summary,
        fields,
        "Summary",
    )

    for field in fields:
        _validate_text(summary[field], field)

    return True


def validate_homework(homework: dict) -> bool:
    """Validate assigned homework."""

    _validate_required_fields(
        homework,
        ("tasks", "precautions", "next_session_plan"),
        "Homework",
    )

    _validate_list(homework["tasks"], "tasks")

    task_ids = set()

    for task in homework["tasks"]:

        _validate_required_fields(
            task,
            ("task_id", "content"),
            "Homework task",
        )

        _validate_text(
            task["task_id"],
            "task_id",
            required=True,
        )

        _validate_text(
            task["content"],
            "content",
            required=True,
        )

        if task["task_id"] in task_ids:
            raise ValueError("Duplicate homework task ID.")

        task_ids.add(task["task_id"])

    _validate_text(
        homework["precautions"],
        "precautions",
    )

    _validate_text(
        homework["next_session_plan"],
        "next_session_plan",
    )

    return True


def validate_homework_review(
    reviews: list,
    current_session_number: int,
) -> bool:
    """Validate previous homework review records."""

    _validate_list(reviews, "homework_review")

    review_keys = set()

    for review in reviews:

        _validate_required_fields(
            review,
            (
                "source_session_number",
                "task_id",
                "status",
                "comment",
            ),
            "Homework review",
        )

        source = review["source_session_number"]

        _validate_positive_integer(
            source,
            "source_session_number",
        )

        if source >= current_session_number:
            raise ValueError(
                "Homework review must reference "
                "an earlier tutoring session."
            )

        _validate_text(
            review["task_id"],
            "task_id",
            required=True,
        )

        if review["status"] not in HOMEWORK_REVIEW_STATUSES:
            raise ValueError(
                "Invalid homework review status."
            )

        _validate_text(
            review["comment"],
            "comment",
        )

        key = (source, review["task_id"])

        if key in review_keys:
            raise ValueError("Duplicate homework review.")

        review_keys.add(key)

    return True


# ============================================================
# 10. Output Validation
# ============================================================

def validate_outputs(outputs: dict) -> bool:
    """Validate generated report references."""

    _validate_required_fields(
        outputs,
        ("feedback_excel", "summary_pdf"),
        "Outputs",
    )

    for field in ("feedback_excel", "summary_pdf"):

        value = outputs[field]

        if value is not None:
            _validate_text(
                value,
                field,
                required=True,
            )

    return True


# ============================================================
# 11. Complete Session Validation
# ============================================================

def validate_tutoring_session(session: dict) -> bool:
    """Validate the complete tutoring session."""

    required_fields = (
        "schema_version",
        "session_id",
        "student_id",
        "session_info",
        "course_assessments",
        "knowledge_assessments",
        "feedback",
        "assessment_metadata",
        "summary",
        "homework",
        "homework_review",
        "outputs",
    )

    _validate_required_fields(
        session,
        required_fields,
        "Tutoring session",
    )

    if (
        session["schema_version"]
        != TUTORING_SESSION_SCHEMA_VERSION
    ):
        raise ValueError(
            "Unsupported tutoring session schema version."
        )

    for field in ("session_id", "student_id"):
        _validate_text(
            session[field],
            field,
            required=True,
        )

    validate_session_info(session["session_info"])

    # Preserve compatibility with historical sessions.
    if "teaching_record" in session:
        validate_teaching_record(
            session["teaching_record"]
        )

    assessment_ids = set()

    for field, validator in (
        ("course_assessments", validate_course_assessment),
        (
            "knowledge_assessments",
            validate_knowledge_assessment,
        ),
    ):

        _validate_list(session[field], field)

        for assessment in session[field]:

            validator(assessment)

            assessment_id = assessment["assessment_id"]

            if assessment_id in assessment_ids:
                raise ValueError(
                    f"Duplicate assessment ID: {assessment_id}"
                )

            assessment_ids.add(assessment_id)

    validate_feedback(
        session["feedback"],
        require_complete=False,
    )

    validate_assessment_metadata(
        session["assessment_metadata"]
    )

    validate_summary(session["summary"])

    validate_homework(session["homework"])

    validate_homework_review(
        session["homework_review"],
        session["session_info"]["session_number"],
    )

    validate_outputs(session["outputs"])

    return True
