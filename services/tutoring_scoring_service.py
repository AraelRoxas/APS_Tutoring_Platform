
from copy import deepcopy
from decimal import Decimal, ROUND_HALF_UP

from models.tutoring_session import (
    FEEDBACK_SCORE_FIELDS,
    FEEDBACK_SCORE_RANGES,
    validate_tutoring_session,
)

from repositories.tutoring_repository import (
    TUTORING_LOCK,
    load_tutoring_session,
)

from repositories.preparation_repository import (
    load_preparation_progress,
)

from repositories.tutoring_assessment_rule_repository import (
    get_session_assessment_rules,
)

from services.tutoring_session_service import (
    validate_tutoring_student,
    save_active_tutoring_session,
)

from services.preparation_progress_service import (
    get_assessment_order_key,
)

from services.tutoring_assessment_service import (
    get_knowledge_assessment_identity,
)


# ==========================================
# Constants
# ==========================================

KNOWLEDGE_SCORE_FIELD = "basic_knowledge"

LANGUAGE_SCORE_FIELD = "language_expression"

OVERALL_SCORE_FIELD = "overall_score"


# ==========================================
# Round Half Up
# ==========================================

def round_half_up(value) -> int:

    return int(

        Decimal(str(value)).quantize(

            Decimal("1"),

            rounding=ROUND_HALF_UP,

        )

    )


# ==========================================
# Load Active Scoring Session
# ==========================================

def load_active_scoring_session(
    student: dict,
    session_number: int,
    expected_session: dict
) -> tuple:

    current_student = validate_tutoring_student(
        student
    )

    session = load_tutoring_session(

        student=current_student,

        session_number=session_number,

    )

    if session is None:

        raise FileNotFoundError(
            "Tutoring session does not exist."
        )

    validate_tutoring_session(session)

    if session != expected_session:

        raise RuntimeError(
            "Tutoring session has changed. "
            "Reload it before scoring."
        )

    if session["session_info"]["status"] != (
        "in_progress"
    ):

        raise ValueError(
            "Only active tutoring sessions "
            "can update feedback scores."
        )

    return current_student, session


# ==========================================
# Get Session Scoring Rules
# ==========================================

def get_scoring_rules(
    session: dict
) -> dict:

    validate_tutoring_session(session)

    rules = get_session_assessment_rules(
        session
    )

    if rules is None:

        raise FileNotFoundError(
            "Session assessment rules "
            "do not exist."
        )

    if rules["rules_version"] != session[
        "assessment_metadata"
    ]["rules_version"]:

        raise ValueError(
            "Assessment rules version mismatch."
        )

    return rules


# ==========================================
# Get Scoring Dimensions
# ==========================================

def get_scoring_dimensions(
    session: dict
) -> list:

    rules = get_scoring_rules(session)

    return deepcopy(
        rules["dimensions"]
    )


# ==========================================
# Get Scoring Dimension
# ==========================================

def get_scoring_dimension(
    rules: dict,
    field: str
) -> dict:

    matches = [

        dimension

        for dimension in rules["dimensions"]

        if dimension["field"] == field

    ]

    if len(matches) != 1:

        raise ValueError(
            f"Invalid scoring dimension: {field}"
        )

    return matches[0]


# ==========================================
# Validate Dimension Score
# ==========================================

def validate_dimension_score(
    rules: dict,
    field: str,
    score: int
) -> None:

    if field not in FEEDBACK_SCORE_FIELDS:

        raise ValueError(
            f"Invalid feedback field: {field}"
        )

    if type(score) is not int:

        raise ValueError(
            "Feedback score must be an integer."
        )

    dimension = get_scoring_dimension(

        rules=rules,

        field=field,

    )

    if score not in dimension["allowed_scores"]:

        raise ValueError(
            f"Score {score} is not allowed "
            f"for {field}."
        )

    minimum, maximum = (
        FEEDBACK_SCORE_RANGES[field]
    )

    if not minimum <= score <= maximum:

        raise ValueError(
            f"Score for {field} is outside "
            "the model's allowed range."
        )


# ==========================================
# Validate Override Reason
# ==========================================

def validate_override_reason(
    reason: str,
    required: bool = False
) -> str:

    if not isinstance(reason, str):

        raise ValueError(
            "Override reason must be a string."
        )

    reason = reason.strip()

    if required and not reason:

        raise ValueError(
            "A manual score override "
            "requires a reason."
        )

    return reason


# ==========================================
# Get Latest Knowledge Assessments
# ==========================================

def get_latest_knowledge_assessments(
    session: dict
) -> list:

    validate_tutoring_session(session)

    session_number = session[
        "session_info"
    ]["session_number"]

    latest_records = {}

    for assessment in session[
        "knowledge_assessments"
    ]:

        identity = (
            get_knowledge_assessment_identity(
                assessment
            )
        )

        candidate = deepcopy(
            assessment
        )

        candidate["session_number"] = (
            session_number
        )

        existing = latest_records.get(
            identity
        )

        if existing is None:

            latest_records[identity] = (
                candidate
            )

            continue

        if (

            get_assessment_order_key(candidate)

            > get_assessment_order_key(existing)

        ):

            latest_records[identity] = (
                candidate
            )

    return list(
        latest_records.values()
    )


# ==========================================
# Calculate Knowledge Score
# ==========================================

def calculate_knowledge_score(
    session: dict,
    rules: dict | None = None
) -> dict:

    if rules is None:

        rules = get_scoring_rules(session)

    settings = rules["knowledge_scoring"]

    if not settings["enabled"]:

        return {

            "sample_count": 0,

            "average_score": None,

            "suggested_score": None,

            "score_distribution": {
                score: 0
                for score in range(1, 6)
            },

            "source_assessments": [],

        }

    latest_records = (
        get_latest_knowledge_assessments(
            session
        )
    )

    scores = []

    distribution = {

        score: 0

        for score in range(1, 6)

    }

    for assessment in latest_records:

        score = assessment[
            "knowledge_score"
        ]

        validate_dimension_score(

            rules=rules,

            field=KNOWLEDGE_SCORE_FIELD,

            score=score,

        )

        scores.append(score)

        distribution[score] += 1

    sample_count = len(scores)

    average_score = None

    suggested_score = None

    minimum_sample_count = settings[
        "minimum_sample_count"
    ]

    if (

        sample_count > 0

        and sample_count >= minimum_sample_count

    ):

        average = (

            Decimal(sum(scores))

            / Decimal(sample_count)

        )

        average_score = float(average)

        suggested_score = round_half_up(
            average
        )

    return {

        "sample_count": sample_count,

        "average_score": average_score,

        "suggested_score": suggested_score,

        "score_distribution": distribution,

        "source_assessments": latest_records,

    }


# ==========================================
# Get Target Language
# ==========================================

def get_student_target_language(
    student: dict
) -> str:

    progress = load_preparation_progress(
        student
    )

    if progress is None:

        raise FileNotFoundError(
            "Student preparation progress "
            "does not exist."
        )

    if progress["student_id"] != student["student_id"]:

        raise ValueError(
            "Preparation progress student "
            "ID does not match."
        )

    return progress["target_language"]


# ==========================================
# Get Language Assessment Evidence
# ==========================================

def get_language_assessment_evidence(
    session: dict,
    target_language: str
) -> dict:

    validate_tutoring_session(session)

    rules = get_scoring_rules(session)

    supported_languages = rules[
        "language_scoring"
    ]["supported_languages"]

    if target_language not in supported_languages:

        raise ValueError(
            "Unsupported target language."
        )

    course_records = [

        deepcopy(record)

        for record in session["course_assessments"]

        if record["assessment_language"]
        == target_language

    ]

    knowledge_records = [

        deepcopy(record)

        for record in session["knowledge_assessments"]

        if record["assessment_language"]
        == target_language

    ]

    total = (

        len(course_records)

        + len(knowledge_records)

    )

    return {

        "target_language": target_language,

        "has_observation": total > 0,

        "observation_count": total,

        "course_assessment_count": len(
            course_records
        ),

        "knowledge_assessment_count": len(
            knowledge_records
        ),

        "course_assessments": course_records,

        "knowledge_assessments": knowledge_records,

    }


# ==========================================
# Calculate Overall Score
# ==========================================

def calculate_overall_score(
    feedback: dict,
    rules: dict
) -> dict:

    missing_fields = []

    breakdown = []

    total = Decimal("0")

    for field in FEEDBACK_SCORE_FIELDS:

        dimension = get_scoring_dimension(

            rules=rules,

            field=field,

        )

        score = feedback.get(field)

        weight = Decimal(
            str(dimension["weight"])
        )

        if score is None:

            missing_fields.append(field)

            breakdown.append({

                "field": field,

                "name": dimension["name"],

                "score": None,

                "weight": float(weight),

                "weighted_score": None,

            })

            continue

        validate_dimension_score(

            rules=rules,

            field=field,

            score=score,

        )

        maximum_score = max(
            dimension["allowed_scores"]
        )

        weighted_score = (

            Decimal(score)

            / Decimal(maximum_score)

            * weight

        )

        total += weighted_score

        breakdown.append({

            "field": field,

            "name": dimension["name"],

            "score": score,

            "weight": float(weight),

            "weighted_score": float(
                weighted_score
            ),

        })

    is_complete = not missing_fields

    raw_score = None

    suggested_score = None

    if (

        is_complete

        and rules["overall_scoring"]["enabled"]

    ):

        raw_score = float(total)

        suggested_score = round_half_up(
            total
        )

    return {

        "is_complete": is_complete,

        "missing_fields": missing_fields,

        "raw_score": raw_score,

        "suggested_score": suggested_score,

        "breakdown": breakdown,

    }


# ==========================================
# Invalidate Overall Score Confirmation
# ==========================================

def invalidate_overall_confirmation(
    session: dict
) -> None:

    session["feedback"][
        "overall_score"
    ] = None

    session["assessment_metadata"][
        "overall_override_reason"
    ] = ""


# ==========================================
# Refresh Knowledge Score Suggestion
# ==========================================

def refresh_knowledge_suggestion(
    session: dict,
    rules: dict
) -> dict:

    result = calculate_knowledge_score(

        session=session,

        rules=rules,

    )

    metadata = session[
        "assessment_metadata"
    ]

    previous_average = metadata[
        "suggested_knowledge_score"
    ]

    previous_count = metadata[
        "knowledge_sample_count"
    ]

    new_average = result[
        "average_score"
    ]

    new_count = result[
        "sample_count"
    ]

    suggestion_changed = (

        previous_average != new_average

        or previous_count != new_count

    )

    metadata["suggested_knowledge_score"] = (
        new_average
    )

    metadata["knowledge_sample_count"] = (
        new_count
    )

    # A changed automatic suggestion requires
    # a new teacher confirmation.

    if suggestion_changed:

        session["feedback"][
            KNOWLEDGE_SCORE_FIELD
        ] = None

        metadata[
            "knowledge_override_reason"
        ] = ""

        invalidate_overall_confirmation(
            session
        )

    return result


# ==========================================
# Refresh Overall Score Suggestion
# ==========================================

def refresh_overall_suggestion(
    session: dict,
    rules: dict
) -> dict:

    result = calculate_overall_score(

        feedback=session["feedback"],

        rules=rules,

    )

    metadata = session[
        "assessment_metadata"
    ]

    previous_suggestion = metadata[
        "suggested_overall_score"
    ]

    new_suggestion = result[
        "suggested_score"
    ]

    metadata["suggested_overall_score"] = (
        new_suggestion
    )

    if previous_suggestion != new_suggestion:

        invalidate_overall_confirmation(
            session
        )

    if not result["is_complete"]:

        invalidate_overall_confirmation(
            session
        )

    return result


# ==========================================
# Refresh Session Score Suggestions
# ==========================================

def refresh_session_score_suggestions(
    student: dict,
    session_number: int,
    expected_session: dict
) -> dict:

    with TUTORING_LOCK:

        current_student, existing = (
            load_active_scoring_session(

                student=student,

                session_number=session_number,

                expected_session=expected_session,

            )
        )

        rules = get_scoring_rules(existing)

        candidate = deepcopy(existing)

        knowledge_result = (
            refresh_knowledge_suggestion(

                session=candidate,

                rules=rules,

            )
        )

        overall_result = (
            refresh_overall_suggestion(

                session=candidate,

                rules=rules,

            )
        )

        if candidate == existing:

            saved_session = existing

        else:

            saved_session = (
                save_active_tutoring_session(

                    student=current_student,

                    session=candidate,

                    expected_session=existing,

                )
            )

        return {

            "session": saved_session,

            "knowledge_scoring": knowledge_result,

            "overall_scoring": overall_result,

        }


# ==========================================
# Set Feedback Dimension Score
# ==========================================

def set_feedback_dimension_score(
    student: dict,
    session_number: int,
    expected_session: dict,
    field: str,
    score: int,
    override_reason: str = ""
) -> dict:

    with TUTORING_LOCK:

        current_student, existing = (
            load_active_scoring_session(

                student=student,

                session_number=session_number,

                expected_session=expected_session,

            )
        )

        rules = get_scoring_rules(existing)

        validate_dimension_score(

            rules=rules,

            field=field,

            score=score,

        )

        candidate = deepcopy(existing)

        knowledge_result = (
            refresh_knowledge_suggestion(

                session=candidate,

                rules=rules,

            )
        )

        feedback = candidate["feedback"]

        metadata = candidate[
            "assessment_metadata"
        ]

        override_reason = (
            validate_override_reason(
                override_reason
            )
        )

        # Validate actual language evidence.

        if field == LANGUAGE_SCORE_FIELD:

            target_language = (
                get_student_target_language(
                    current_student
                )
            )

            evidence = (
                get_language_assessment_evidence(

                    session=candidate,

                    target_language=target_language,

                )
            )

            language_settings = rules[
                "language_scoring"
            ]

            if (

                language_settings[
                    "require_actual_language_performance"
                ]

                and not evidence["has_observation"]

                and not language_settings[
                    "allow_score_without_observation"
                ]

            ):

                raise ValueError(
                    "Language scoring requires "
                    "an actual assessment in "
                    "the target language."
                )

        # Validate knowledge score override.

        if field == KNOWLEDGE_SCORE_FIELD:

            suggested_score = knowledge_result[
                "suggested_score"
            ]

            settings = rules[
                "knowledge_scoring"
            ]

            is_override = (

                suggested_score is None

                or score != suggested_score

            )

            if is_override:

                if not settings[
                    "allow_manual_override"
                ]:

                    raise ValueError(
                        "Manual knowledge score "
                        "override is disabled."
                    )

                override_reason = (
                    validate_override_reason(

                        reason=override_reason,

                        required=settings[
                            "require_override_reason"
                        ],

                    )
                )

            else:

                override_reason = ""

            metadata[
                "knowledge_override_reason"
            ] = override_reason

        elif override_reason:

            raise ValueError(
                "Override reasons are only "
                "supported for automatically "
                "suggested scores."
            )

        previous_score = feedback[field]

        feedback[field] = score

        if previous_score != score:

            invalidate_overall_confirmation(
                candidate
            )

        refresh_overall_suggestion(

            session=candidate,

            rules=rules,

        )

        if candidate == existing:

            return existing

        return save_active_tutoring_session(

            student=current_student,

            session=candidate,

            expected_session=existing,

        )


# ==========================================
# Confirm Suggested Knowledge Score
# ==========================================

def confirm_suggested_knowledge_score(
    student: dict,
    session_number: int,
    expected_session: dict
) -> dict:

    rules = get_scoring_rules(
        expected_session
    )

    result = calculate_knowledge_score(

        session=expected_session,

        rules=rules,

    )

    suggested_score = result[
        "suggested_score"
    ]

    if suggested_score is None:

        raise ValueError(
            "No automatic knowledge score "
            "is available."
        )

    return set_feedback_dimension_score(

        student=student,

        session_number=session_number,

        expected_session=expected_session,

        field=KNOWLEDGE_SCORE_FIELD,

        score=suggested_score,

    )


# ==========================================
# Clear Feedback Dimension Score
# ==========================================

def clear_feedback_dimension_score(
    student: dict,
    session_number: int,
    expected_session: dict,
    field: str
) -> dict:

    if field not in FEEDBACK_SCORE_FIELDS:

        raise ValueError(
            "Invalid feedback field."
        )

    with TUTORING_LOCK:

        current_student, existing = (
            load_active_scoring_session(

                student=student,

                session_number=session_number,

                expected_session=expected_session,

            )
        )

        rules = get_scoring_rules(existing)

        candidate = deepcopy(existing)

        refresh_knowledge_suggestion(

            session=candidate,

            rules=rules,

        )

        candidate["feedback"][field] = None

        if field == KNOWLEDGE_SCORE_FIELD:

            candidate["assessment_metadata"][
                "knowledge_override_reason"
            ] = ""

        invalidate_overall_confirmation(
            candidate
        )

        refresh_overall_suggestion(

            session=candidate,

            rules=rules,

        )

        return save_active_tutoring_session(

            student=current_student,

            session=candidate,

            expected_session=existing,

        )


# ==========================================
# Confirm Overall Score
# ==========================================

def confirm_overall_score(
    student: dict,
    session_number: int,
    expected_session: dict,
    score: int | None = None,
    override_reason: str = ""
) -> dict:

    with TUTORING_LOCK:

        current_student, existing = (
            load_active_scoring_session(

                student=student,

                session_number=session_number,

                expected_session=expected_session,

            )
        )

        rules = get_scoring_rules(existing)

        candidate = deepcopy(existing)

        refresh_knowledge_suggestion(

            session=candidate,

            rules=rules,

        )

        result = refresh_overall_suggestion(

            session=candidate,

            rules=rules,

        )

        if not result["is_complete"]:

            raise ValueError(
                "All six feedback dimensions "
                "must be confirmed first."
            )

        suggested_score = result[
            "suggested_score"
        ]

        settings = rules[
            "overall_scoring"
        ]

        if score is None:

            score = suggested_score

        maximum_score = settings[
            "maximum_score"
        ]

        if (

            type(score) is not int

            or not 0 <= score <= maximum_score

        ):

            raise ValueError(
                "Invalid overall score."
            )

        is_override = (

            suggested_score is None

            or score != suggested_score

        )

        if is_override:

            if not settings[
                "allow_manual_override"
            ]:

                raise ValueError(
                    "Manual overall score "
                    "override is disabled."
                )

            override_reason = (
                validate_override_reason(

                    reason=override_reason,

                    required=settings[
                        "require_override_reason"
                    ],

                )
            )

        else:

            override_reason = ""

        candidate["feedback"][
            "overall_score"
        ] = score

        candidate["assessment_metadata"][
            "overall_override_reason"
        ] = override_reason

        return save_active_tutoring_session(

            student=current_student,

            session=candidate,

            expected_session=existing,

        )



# ==========================================
# Save All Feedback Scores
# ==========================================

def save_feedback_scores(
    student: dict,
    session_number: int,
    expected_session: dict,
    scores: dict,
    knowledge_override_reason: str = "",
) -> dict:

    if not isinstance(scores, dict):

        raise ValueError(
            "Feedback scores must be a dictionary."
        )

    if set(scores) != set(FEEDBACK_SCORE_FIELDS):

        raise ValueError(
            "Exactly six feedback dimensions "
            "must be provided."
        )

    with TUTORING_LOCK:

        current_student, existing = (
            load_active_scoring_session(
                student=student,
                session_number=session_number,
                expected_session=expected_session,
            )
        )

        rules = get_scoring_rules(existing)

        candidate = deepcopy(existing)

        feedback = candidate["feedback"]

        metadata = candidate["assessment_metadata"]

        # Validate provided scores.
        # Missing scores are allowed.

        for field in FEEDBACK_SCORE_FIELDS:

            score = scores[field]

            if score is not None:

                validate_dimension_score(
                    rules=rules,
                    field=field,
                    score=score,
                )

        # Calculate knowledge score suggestion.

        knowledge_result = calculate_knowledge_score(
            session=candidate,
            rules=rules,
        )

        knowledge_score = scores[
            KNOWLEDGE_SCORE_FIELD
        ]

        suggested_knowledge_score = knowledge_result[
            "suggested_score"
        ]

        # Manual scoring explanation is optional.

        knowledge_override_reason = (
            validate_override_reason(
                reason=knowledge_override_reason,
                required=False,
            )
        )

        if (
            knowledge_score is None
            or knowledge_score == suggested_knowledge_score
        ):

            knowledge_override_reason = ""

        # Save all dimension values.
        # None represents an unassigned score.

        for field in FEEDBACK_SCORE_FIELDS:

            feedback[field] = scores[field]

        # Update knowledge scoring metadata.

        metadata["suggested_knowledge_score"] = (
            knowledge_result["average_score"]
        )

        metadata["knowledge_sample_count"] = (
            knowledge_result["sample_count"]
        )

        metadata["knowledge_override_reason"] = (
            knowledge_override_reason
        )

        # Calculate overall score when available.

        overall_result = calculate_overall_score(
            feedback=feedback,
            rules=rules,
        )

        overall_score = overall_result[
            "suggested_score"
        ]

        # Validate overall score only when available.

        if overall_score is not None:

            maximum_score = rules[
                "overall_scoring"
            ]["maximum_score"]

            if (
                type(overall_score) is not int
                or not 0 <= overall_score <= maximum_score
            ):

                raise ValueError(
                    "Invalid calculated overall score."
                )

        # Save overall score directly.

        feedback["overall_score"] = overall_score

        metadata["suggested_overall_score"] = (
            overall_score
        )

        metadata["overall_override_reason"] = ""

        # Validate session structure.

        validate_tutoring_session(candidate)

        # Avoid unnecessary disk writes.

        if candidate == existing:

            return existing

        # Persist the session.

        return save_active_tutoring_session(
            student=current_student,
            session=candidate,
            expected_session=existing,
        )


# ==========================================
# Get Feedback Scoring Readiness
# ==========================================

def get_feedback_scoring_readiness(
    student: dict,
    session: dict
) -> dict:

    validate_tutoring_session(session)

    if student["student_id"] != session["student_id"]:

        raise ValueError(
            "Session student ID does not match."
        )

    rules = get_scoring_rules(session)

    feedback = session["feedback"]

    metadata = session[
        "assessment_metadata"
    ]

    knowledge_result = calculate_knowledge_score(

        session=session,

        rules=rules,

    )

    overall_result = calculate_overall_score(

        feedback=feedback,

        rules=rules,

    )

    errors = []

    missing_fields = overall_result[
        "missing_fields"
    ]

    for field in missing_fields:

        errors.append(
            f"Missing feedback score: {field}"
        )

    if feedback["overall_score"] is None:

        errors.append(
            "Overall score has not been saved."
        )

    # Check whether the automatic knowledge
    # suggestion is still up to date.

    if (

        metadata["suggested_knowledge_score"]

        != knowledge_result["average_score"]

        or metadata["knowledge_sample_count"]

        != knowledge_result["sample_count"]

    ):

        errors.append(
            "Knowledge score suggestion is stale. "
            "Update and save the scores again."
        )

    confirmed_knowledge_score = feedback[
        KNOWLEDGE_SCORE_FIELD
    ]

    if confirmed_knowledge_score is not None:

        is_override = (

            confirmed_knowledge_score

            != knowledge_result["suggested_score"]

        )

        if (

            is_override

            and not rules["knowledge_scoring"][
                "allow_manual_override"
            ]

        ):

            errors.append(
                "Knowledge score override is disabled."
            )

        if (

            is_override

            and rules["knowledge_scoring"][
                "require_override_reason"
            ]

            and not metadata[
                "knowledge_override_reason"
            ].strip()

        ):

            errors.append(
                "Knowledge score override "
                "reason is missing."
            )

    # Check overall suggestion consistency.

    if (

        metadata["suggested_overall_score"]

        != overall_result["suggested_score"]

    ):

        errors.append(
            "Overall score suggestion is stale."
        )

    if feedback["overall_score"] is not None:

        is_override = (

            feedback["overall_score"]

            != overall_result["suggested_score"]

        )

        if (

            is_override

            and not rules["overall_scoring"][
                "allow_manual_override"
            ]

        ):

            errors.append(
                "Overall score override is disabled."
            )

        if (

            is_override

            and rules["overall_scoring"][
                "require_override_reason"
            ]

            and not metadata[
                "overall_override_reason"
            ].strip()

        ):

            errors.append(
                "Overall score override "
                "reason is missing."
            )

    # Check language assessment evidence.

    target_language = (
        get_student_target_language(
            student
        )
    )

    evidence = get_language_assessment_evidence(

        session=session,

        target_language=target_language,

    )

    language_settings = rules[
        "language_scoring"
    ]

    if (

        feedback[LANGUAGE_SCORE_FIELD] is not None

        and language_settings[
            "require_actual_language_performance"
        ]

        and not language_settings[
            "allow_score_without_observation"
        ]

        and not evidence["has_observation"]

    ):

        errors.append(
            "Target language assessment "
            "evidence is missing."
        )

    confirmed_count = sum(

        feedback[field] is not None

        for field in FEEDBACK_SCORE_FIELDS

    )

    return {

        "is_ready": not errors,

        "errors": errors,

        "confirmed_dimension_count": (
            confirmed_count
        ),

        "total_dimension_count": len(
            FEEDBACK_SCORE_FIELDS
        ),

        "missing_fields": missing_fields,

        "overall_confirmed": (
            feedback["overall_score"] is not None
        ),

        "has_language_observation": evidence[
            "has_observation"
        ],

    }


# ==========================================
# Get Teacher Scoring Context
# ==========================================

def get_scoring_context(
    student: dict,
    session: dict
) -> dict:

    validate_tutoring_session(session)

    if student["student_id"] != session["student_id"]:

        raise ValueError(
            "Session student ID does not match."
        )

    rules = get_scoring_rules(session)

    target_language = (
        get_student_target_language(
            student
        )
    )

    return {

        "session_id": session["session_id"],

        "session_number": session[
            "session_info"
        ]["session_number"],

        "rules_version": rules[
            "rules_version"
        ],

        "visibility": "classroom",

        "dimensions": deepcopy(
            rules["dimensions"]
        ),

        "feedback": deepcopy(
            session["feedback"]
        ),

        "assessment_metadata": deepcopy(
            session["assessment_metadata"]
        ),

        "knowledge_scoring": (
            calculate_knowledge_score(

                session=session,

                rules=rules,

            )
        ),

        "language_evidence": (
            get_language_assessment_evidence(

                session=session,

                target_language=target_language,

            )
        ),

        "overall_scoring": (
            calculate_overall_score(

                feedback=session["feedback"],

                rules=rules,

            )
        ),

        "readiness": (
            get_feedback_scoring_readiness(

                student=student,

                session=session,

            )
        ),

    }
