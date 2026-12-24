
import random

from copy import deepcopy

from models.tutoring_session import (
    PREPARATION_STATUSES,
    TUTORING_LANGUAGES,
    create_course_assessment,
    create_knowledge_assessment,
    validate_tutoring_session,
)

from repositories.tutoring_repository import (
    TUTORING_LOCK,
    load_tutoring_session,
)

from repositories.transcript_repository import (
    load_transcript_analysis,
)

from repositories.course_repository import (
    load_all_courses,
)

from repositories.preparation_repository import (
    load_preparation_progress,
)

from services.tutoring_session_service import (
    validate_tutoring_student,
    save_active_tutoring_session,
)

from services.preparation_progress_service import (
    UNASSESSED_STATUS,
    CATEGORY_ORDER,
    get_course_identity,
    get_knowledge_point_identity,
    get_course_preparation_overview,
    sync_session_preparation_progress,
)


# ==========================================
# Constants
# ==========================================

COURSE_ASSESSMENT_PREFIX = "CA"

KNOWLEDGE_ASSESSMENT_PREFIX = "KA"

ASSESSMENT_TYPES = (
    "course",
    "knowledge",
)

ASSESSMENT_FILTER_STATUSES = (
    UNASSESSED_STATUS,
    *PREPARATION_STATUSES,
)

KNOWLEDGE_SCORE_MIN = 1

KNOWLEDGE_SCORE_MAX = 5

ASSESSMENT_PRIORITY_ORDER = (
    "high",
    "medium",
    "low",
    "unknown",
)

ASSESSMENT_CATEGORY_PRIORITY = {
    "Graduation Project": "high",
    "Major Course": "high",
    "Practical Course": "medium",
    "Major-related Course": "medium",
    "General Elective": "low",
    "Unclassified": "unknown",
}

ASSESSMENT_HISTORY_FILTERS = (
    "all",
    "unassessed",
    "assessed",
)

# ==========================================
# Load Active Assessment Session
# ==========================================

def load_active_assessment_session(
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

    validate_tutoring_session(
        session
    )

    if session != expected_session:

        raise RuntimeError(
            "Tutoring session has changed. "
            "Reload it before continuing."
        )

    if session["session_info"]["status"] != (
        "in_progress"
    ):

        raise ValueError(
            "Only active tutoring sessions "
            "can record assessments."
        )

    return current_student, session


# ==========================================
# Load Assessment Context
# ==========================================

def load_assessment_context(
    student: dict
) -> dict:

    current_student = validate_tutoring_student(
        student
    )

    transcript = load_transcript_analysis(
        current_student
    )

    if transcript is None:

        raise FileNotFoundError(
            "Student transcript does not exist."
        )

    progress = load_preparation_progress(
        current_student
    )

    if progress is None:

        raise FileNotFoundError(
            "Preparation progress does not exist."
        )

    knowledge_base_courses = load_all_courses()

    course_overview = (
        get_course_preparation_overview(

            student=current_student,

            transcript=transcript,

            knowledge_base_courses=(
                knowledge_base_courses
            ),

            progress=progress,

        )
    )

    return {

        "student": current_student,

        "transcript": transcript,

        "preparation_progress": progress,

        "target_language": progress[
            "target_language"
        ],

        "course_overview": course_overview,

    }


# ==========================================
# Validate Assessment Language and Status
# ==========================================

def validate_assessment_result(
    preparation_status: str,
    assessment_language: str,
    target_language: str
) -> None:

    if preparation_status not in (
        PREPARATION_STATUSES
    ):

        raise ValueError(
            "Invalid preparation status."
        )

    if assessment_language not in (
        TUTORING_LANGUAGES
    ):

        raise ValueError(
            "Invalid assessment language."
        )

    if preparation_status == "prepared_cn":

        if assessment_language != "zh":

            raise ValueError(
                "Chinese preparation must be "
                "confirmed through a Chinese "
                "assessment."
            )

    if preparation_status == "prepared_foreign":

        if assessment_language != target_language:

            raise ValueError(
                "Foreign preparation must be "
                "confirmed using the student's "
                "target examination language."
            )


# ==========================================
# Generate Assessment ID
# ==========================================

def generate_assessment_id(
    session: dict,
    assessment_type: str
) -> str:

    if assessment_type == "course":

        prefix = COURSE_ASSESSMENT_PREFIX

        records = session[
            "course_assessments"
        ]

    elif assessment_type == "knowledge":

        prefix = KNOWLEDGE_ASSESSMENT_PREFIX

        records = session[
            "knowledge_assessments"
        ]

    else:

        raise ValueError(
            "Invalid assessment type."
        )

    maximum_number = 0

    existing_ids = {

        record["assessment_id"]

        for field in (
            "course_assessments",
            "knowledge_assessments",
        )

        for record in session[field]

    }

    for record in records:

        assessment_id = record[
            "assessment_id"
        ]

        if not assessment_id.startswith(
            prefix
        ):

            raise ValueError(
                "Invalid assessment ID prefix."
            )

        numeric_part = assessment_id[
            len(prefix):
        ]

        if not numeric_part.isdigit():

            raise ValueError(
                "Invalid assessment ID number."
            )

        maximum_number = max(

            maximum_number,

            int(numeric_part),

        )

    next_number = maximum_number + 1

    while True:

        assessment_id = (
            f"{prefix}{next_number:03d}"
        )

        if assessment_id not in existing_ids:

            return assessment_id

        next_number += 1


# ==========================================
# Get Assessment Course Priority
# ==========================================

def get_assessment_course_priority(
    course_category: str
) -> str:

    return ASSESSMENT_CATEGORY_PRIORITY.get(
        course_category,
        "unknown",
    )


# ==========================================
# Get Assessed Course Identities
# ==========================================

def get_assessed_course_identities(
    session: dict
) -> set:

    return {

        get_course_identity(assessment)

        for assessment in session[
            "course_assessments"
        ]

    }


# ==========================================
# Validate Assessment Selection Filters
# ==========================================

def validate_assessment_selection_filters(
    priorities: list | None,
    history_filter: str,
    session: dict | None,
) -> None:

    if priorities is not None:

        if any(

            priority not in ASSESSMENT_PRIORITY_ORDER

            for priority in priorities

        ):

            raise ValueError(
                "Invalid assessment priority filter."
            )

    if history_filter not in (
        ASSESSMENT_HISTORY_FILTERS
    ):

        raise ValueError(
            "Invalid assessment history filter."
        )

    if history_filter != "all":

        if session is None:

            raise ValueError(
                "Session is required for "
                "assessment history filtering."
            )

    if session is not None:

        validate_tutoring_session(
            session
        )


# ==========================================
# Get Course Assessment Candidates
# ==========================================


def get_course_assessment_candidates(
    course_overview: list,
    categories: list | None = None,
    preparation_statuses: list | None = None,
    course_numbers: list | None = None,
    priorities: list | None = None,
    session: dict | None = None,
    history_filter: str = "all",
) -> list:

    validate_assessment_selection_filters(
        priorities=priorities,
        history_filter=history_filter,
        session=session,
    )

    if categories is not None:

        if any(

            category not in CATEGORY_ORDER

            for category in categories

        ):

            raise ValueError(
                "Invalid course category filter."
            )

    if preparation_statuses is not None:

        if any(

            status not in ASSESSMENT_FILTER_STATUSES

            for status in preparation_statuses

        ):

            raise ValueError(
                "Invalid preparation status filter."
            )

    if course_numbers is not None:

        if any(

            type(number) is not int
            or number < 1

            for number in course_numbers

        ):

            raise ValueError(
                "Invalid course number filter."
            )

    assessed_identities = set()

    if session is not None:

        assessed_identities = (
            get_assessed_course_identities(
                session
            )
        )

    candidates = []

    for course in course_overview:

        if course["progress_match_status"] == (
            "review_required"
        ):

            continue

        if (
            categories is not None
            and course["course_category"]
            not in categories
        ):

            continue

        if (
            preparation_statuses is not None
            and course["preparation_status"]
            not in preparation_statuses
        ):

            continue

        if (
            course_numbers is not None
            and course["course_no"]
            not in course_numbers
        ):

            continue

        priority = (
            get_assessment_course_priority(
                course["course_category"]
            )
        )

        if (
            priorities is not None
            and priority not in priorities
        ):

            continue

        identity = get_course_identity(
            course
        )

        assessed_in_session = (
            identity in assessed_identities
        )

        if (
            history_filter == "unassessed"
            and assessed_in_session
        ):

            continue

        if (
            history_filter == "assessed"
            and not assessed_in_session
        ):

            continue

        candidates.append({

            "course_no": course["course_no"],

            "course_id": course["course_id"],

            "course_name": course["course_name"],

            "course_category": course[
                "course_category"
            ],

            "preparation_status": course[
                "preparation_status"
            ],

            "progress_match_status": course[
                "progress_match_status"
            ],

            "knowledge_point_count": len(
                course["knowledge_points"]
            ),

            "priority": priority,

            "assessed_in_session": (
                assessed_in_session
            ),

        })

    return candidates



# ==========================================
# Knowledge Assessment Identity
# ==========================================

def get_knowledge_assessment_identity(
    item: dict
) -> tuple:

    return (

        *get_course_identity(item),

        *get_knowledge_point_identity(item),

    )


# ==========================================
# Get Assessed Knowledge Identities
# ==========================================

def get_assessed_knowledge_identities(
    session: dict
) -> set:

    return {

        get_knowledge_assessment_identity(
            assessment
        )

        for assessment in session[
            "knowledge_assessments"
        ]

    }


# ==========================================
# Get Knowledge Assessment Candidates
# ==========================================


def get_knowledge_assessment_candidates(
    course_overview: list,
    session: dict | None = None,
    categories: list | None = None,
    course_numbers: list | None = None,
    topics: list | None = None,
    preparation_statuses: list | None = None,
    exclude_assessed_in_session: bool = True,
    priorities: list | None = None,
    history_filter: str | None = None,
) -> list:

    if type(exclude_assessed_in_session) is not bool:

        raise ValueError(
            "exclude_assessed_in_session "
            "must be boolean."
        )

    # Preserve the original filtering behavior
    # when no explicit history filter is provided.

    if history_filter is None:

        history_filter = (

            "unassessed"

            if (
                exclude_assessed_in_session
                and session is not None
            )

            else "all"

        )

    validate_assessment_selection_filters(
        priorities=priorities,
        history_filter=history_filter,
        session=session,
    )

    if preparation_statuses is not None:

        if any(

            status not in ASSESSMENT_FILTER_STATUSES

            for status in preparation_statuses

        ):

            raise ValueError(
                "Invalid knowledge status filter."
            )

    eligible_courses = (
        get_course_assessment_candidates(

            course_overview=course_overview,

            categories=categories,

            course_numbers=course_numbers,

            priorities=priorities,

        )
    )

    eligible_identities = {

        get_course_identity(course)

        for course in eligible_courses

    }

    assessed_identities = set()

    if session is not None:

        assessed_identities = (
            get_assessed_knowledge_identities(
                session
            )
        )

    candidates = []

    candidate_identities = set()

    for course in course_overview:

        if get_course_identity(course) not in (
            eligible_identities
        ):

            continue

        if course["course_id"] is None:

            continue

        if course["progress_match_status"] == (
            "review_required"
        ):

            continue

        priority = (
            get_assessment_course_priority(
                course["course_category"]
            )
        )

        for point in course["knowledge_points"]:

            if (
                topics is not None
                and point["topic"] not in topics
            ):

                continue

            if (
                preparation_statuses is not None
                and point["preparation_status"]
                not in preparation_statuses
            ):

                continue

            candidate = {

                "course_no": course["course_no"],

                "course_id": course["course_id"],

                "course_name": course["course_name"],

                "course_category": course[
                    "course_category"
                ],

                "topic": point["topic"],

                "topic_en": point["topic_en"],

                "knowledge_point": point[
                    "knowledge_point"
                ],

                "knowledge_point_en": point[
                    "knowledge_point_en"
                ],

                "preparation_status": point[
                    "preparation_status"
                ],

                "priority": priority,

            }

            identity = (
                get_knowledge_assessment_identity(
                    candidate
                )
            )

            assessed_in_session = (
                identity in assessed_identities
            )

            if (
                history_filter == "unassessed"
                and assessed_in_session
            ):

                continue

            if (
                history_filter == "assessed"
                and not assessed_in_session
            ):

                continue

            if identity in candidate_identities:

                raise ValueError(
                    "Duplicate knowledge point "
                    "identity in assessment candidates."
                )

            candidate_identities.add(
                identity
            )

            candidate["assessed_in_session"] = (
                assessed_in_session
            )

            candidates.append(
                candidate
            )

    return candidates


# ==========================================
# Randomly Select Courses
# ==========================================

def select_random_courses(
    candidates: list,
    count: int = 1,
) -> list:

    if type(count) is not int or count < 1:

        raise ValueError(
            "Assessment count must be "
            "a positive integer."
        )

    if not candidates:

        return []

    sample_count = min(
        count,
        len(candidates),
    )

    selected = random.sample(
        candidates,
        k=sample_count,
    )

    return deepcopy(
        selected
    )


# ==========================================
# Draw Random Courses
# ==========================================

def draw_random_courses(
    student: dict,
    session_number: int,
    expected_session: dict,
    count: int = 1,
    categories: list | None = None,
    course_numbers: list | None = None,
    preparation_statuses: list | None = None,
    priorities: list | None = None,
    history_filter: str = "all",
) -> dict:

    with TUTORING_LOCK:

        current_student, session = (
            load_active_assessment_session(

                student=student,

                session_number=session_number,

                expected_session=expected_session,

            )
        )

        context = load_assessment_context(
            current_student
        )

        candidates = (
            get_course_assessment_candidates(

                course_overview=context[
                    "course_overview"
                ],

                categories=categories,

                course_numbers=course_numbers,

                preparation_statuses=(
                    preparation_statuses
                ),

                priorities=priorities,

                session=session,

                history_filter=history_filter,

            )
        )

        selected = select_random_courses(

            candidates=candidates,

            count=count,

        )

        return {

            "candidate_count": len(candidates),

            "requested_count": count,

            "selected_count": len(selected),

            "selected_courses": selected,

            "insufficient_candidates": (
                len(selected) < count
            ),

        }


# ==========================================
# Randomly Select Knowledge Points
# ==========================================

def select_random_knowledge_points(
    candidates: list,
    count: int = 1
) -> list:

    if type(count) is not int or count < 1:

        raise ValueError(
            "Assessment count must be "
            "a positive integer."
        )

    if not candidates:

        return []

    sample_count = min(

        count,

        len(candidates),

    )

    selected = random.sample(

        candidates,

        k=sample_count,

    )

    return deepcopy(
        selected
    )


# ==========================================
# Draw Random Knowledge Points
# ==========================================


def draw_random_knowledge_points(
    student: dict,
    session_number: int,
    expected_session: dict,
    count: int = 1,
    categories: list | None = None,
    course_numbers: list | None = None,
    topics: list | None = None,
    preparation_statuses: list | None = None,
    exclude_assessed_in_session: bool = True,
    priorities: list | None = None,
    history_filter: str | None = None,
) -> dict:

    with TUTORING_LOCK:

        current_student, session = (
            load_active_assessment_session(

                student=student,

                session_number=session_number,

                expected_session=expected_session,

            )
        )

        context = load_assessment_context(
            current_student
        )

        candidates = (
            get_knowledge_assessment_candidates(

                course_overview=context[
                    "course_overview"
                ],

                session=session,

                categories=categories,

                course_numbers=course_numbers,

                topics=topics,

                preparation_statuses=(
                    preparation_statuses
                ),

                exclude_assessed_in_session=(
                    exclude_assessed_in_session
                ),

                priorities=priorities,

                history_filter=history_filter,

            )
        )

        selected = select_random_knowledge_points(

            candidates=candidates,

            count=count,

        )

        return {

            "candidate_count": len(candidates),

            "requested_count": count,

            "selected_count": len(selected),

            "selected_points": selected,

            "insufficient_candidates": (
                len(selected) < count
            ),

        }



# ==========================================
# Resolve Current Course
# ==========================================

def resolve_assessment_course(
    course_overview: list,
    course_no: int,
    expected_course_id: str | None,
    expected_course_name: str
) -> dict:

    if type(course_no) is not int or course_no < 1:

        raise ValueError(
            "Invalid course number."
        )

    matches = [

        course

        for course in course_overview

        if course["course_no"] == course_no

    ]

    if len(matches) != 1:

        raise ValueError(
            "The selected transcript course "
            "does not exist or is ambiguous."
        )

    course = matches[0]

    if (

        course["course_id"] != expected_course_id

        or course["course_name"]
        != expected_course_name

    ):

        raise RuntimeError(
            "The selected transcript course "
            "has changed. Select it again."
        )

    if course["progress_match_status"] == (
        "review_required"
    ):

        raise ValueError(
            "The course has ambiguous historical "
            "preparation records. Resolve the "
            "course identity before assessment."
        )

    return course


# ==========================================
# Resolve Current Knowledge Point
# ==========================================

def resolve_assessment_knowledge_point(
    course: dict,
    topic: str,
    knowledge_point: str
) -> dict:

    if course["course_id"] is None:

        raise ValueError(
            "The selected course is not linked "
            "to the knowledge base."
        )

    matches = [

        point

        for point in course["knowledge_points"]

        if (

            point["topic"] == topic

            and point["knowledge_point"]
            == knowledge_point

        )

    ]

    if len(matches) != 1:

        raise ValueError(
            "The selected knowledge point "
            "does not exist or is ambiguous. "
            "Refresh the assessment candidates."
        )

    return matches[0]


# ==========================================
# Save Assessment and Synchronize Progress
# ==========================================

def save_assessment_and_sync(
    student: dict,
    existing_session: dict,
    candidate_session: dict,
    assessment: dict,
    assessment_type: str
) -> dict:

    saved_session = (
        save_active_tutoring_session(

            student=student,

            session=candidate_session,

            expected_session=existing_session,

        )
    )

    session_number = saved_session[
        "session_info"
    ]["session_number"]

    result = {

        "session": saved_session,

        "assessment": deepcopy(assessment),

        "assessment_type": assessment_type,

        "assessment_saved": True,

        "progress_synced": False,

        "preparation_progress": None,

        "sync_error": None,

    }

    # The original assessment has already
    # been saved. A progress synchronization
    # failure must not discard this record.

    try:

        sync_result = (
            sync_session_preparation_progress(

                student=student,

                session_number=session_number,

            )
        )

    except Exception as error:

        result["sync_error"] = (
            f"{type(error).__name__}: {error}"
        )

        return result

    result["progress_synced"] = True

    result["preparation_progress"] = (
        sync_result["progress"]
    )

    return result


# ==========================================
# Record Course Assessment
# ==========================================

def record_course_assessment(
    student: dict,
    session_number: int,
    expected_session: dict,
    course_no: int,
    course_id: str | None,
    course_name: str,
    preparation_status: str,
    assessment_language: str = "zh",
    comment: str = ""
) -> dict:

    with TUTORING_LOCK:

        current_student, existing = (
            load_active_assessment_session(

                student=student,

                session_number=session_number,

                expected_session=expected_session,

            )
        )

        context = load_assessment_context(
            current_student
        )

        validate_assessment_result(

            preparation_status=preparation_status,

            assessment_language=assessment_language,

            target_language=context[
                "target_language"
            ],

        )

        course = resolve_assessment_course(

            course_overview=context[
                "course_overview"
            ],

            course_no=course_no,

            expected_course_id=course_id,

            expected_course_name=course_name,

        )

        assessment = create_course_assessment(

            assessment_id=generate_assessment_id(

                session=existing,

                assessment_type="course",

            ),

            course_no=course["course_no"],

            course_id=course["course_id"],

            course_name=course["course_name"],

            preparation_status=preparation_status,

            assessment_language=assessment_language,

            comment=comment,

        )

        candidate = deepcopy(
            existing
        )

        candidate["course_assessments"].append(
            assessment
        )

        validate_tutoring_session(
            candidate
        )

        return save_assessment_and_sync(

            student=current_student,

            existing_session=existing,

            candidate_session=candidate,

            assessment=assessment,

            assessment_type="course",

        )


# ==========================================
# Record Knowledge Point Assessment
# ==========================================

def record_knowledge_assessment(
    student: dict,
    session_number: int,
    expected_session: dict,
    course_no: int,
    course_id: str,
    course_name: str,
    topic: str,
    knowledge_point: str,
    preparation_status: str,
    knowledge_score: int,
    assessment_language: str = "zh",
    comment: str = ""
) -> dict:

    if (

        type(knowledge_score) is not int

        or not (
            KNOWLEDGE_SCORE_MIN
            <= knowledge_score
            <= KNOWLEDGE_SCORE_MAX
        )

    ):

        raise ValueError(
            "Knowledge score must be "
            "an integer between 1 and 5."
        )

    with TUTORING_LOCK:

        current_student, existing = (
            load_active_assessment_session(

                student=student,

                session_number=session_number,

                expected_session=expected_session,

            )
        )

        context = load_assessment_context(
            current_student
        )

        validate_assessment_result(

            preparation_status=preparation_status,

            assessment_language=assessment_language,

            target_language=context[
                "target_language"
            ],

        )

        course = resolve_assessment_course(

            course_overview=context[
                "course_overview"
            ],

            course_no=course_no,

            expected_course_id=course_id,

            expected_course_name=course_name,

        )

        point = (
            resolve_assessment_knowledge_point(

                course=course,

                topic=topic,

                knowledge_point=knowledge_point,

            )
        )

        assessment = (
            create_knowledge_assessment(

                assessment_id=generate_assessment_id(

                    session=existing,

                    assessment_type="knowledge",

                ),

                course_no=course["course_no"],

                course_id=course["course_id"],

                course_name=course["course_name"],

                topic=point["topic"],

                topic_en=point["topic_en"],

                knowledge_point=point[
                    "knowledge_point"
                ],

                knowledge_point_en=point[
                    "knowledge_point_en"
                ],

                preparation_status=(
                    preparation_status
                ),

                knowledge_score=knowledge_score,

                assessment_language=(
                    assessment_language
                ),

                comment=comment,

            )
        )

        candidate = deepcopy(
            existing
        )

        candidate["knowledge_assessments"].append(
            assessment
        )

        validate_tutoring_session(
            candidate
        )

        return save_assessment_and_sync(

            student=current_student,

            existing_session=existing,

            candidate_session=candidate,

            assessment=assessment,

            assessment_type="knowledge",

        )


# ==========================================
# Get Session Assessment History
# ==========================================

def get_session_assessment_history(
    session: dict,
    assessment_type: str | None = None
) -> list:

    validate_tutoring_session(
        session
    )

    if (

        assessment_type is not None

        and assessment_type not in ASSESSMENT_TYPES

    ):

        raise ValueError(
            "Invalid assessment type."
        )

    history = []

    for record_type, field in (

        ("course", "course_assessments"),

        ("knowledge", "knowledge_assessments"),

    ):

        if (

            assessment_type is not None

            and assessment_type != record_type

        ):

            continue

        for assessment in session[field]:

            item = deepcopy(
                assessment
            )

            item["assessment_type"] = (
                record_type
            )

            history.append(
                item
            )

    # Sort using actual timezone-aware timestamps.

    from models.tutoring_session import (
        _validate_timestamp,
    )

    return sorted(

        history,

        key=lambda item: (

            _validate_timestamp(

                item["assessed_at"],

                "assessed_at",

                required=True,

            ),

            item["assessment_id"],

        ),

        reverse=True,

    )


# ==========================================
# Get Session Assessment Statistics
# ==========================================

def get_session_assessment_statistics(
    session: dict
) -> dict:

    validate_tutoring_session(
        session
    )

    course_records = session[
        "course_assessments"
    ]

    knowledge_records = session[
        "knowledge_assessments"
    ]

    unique_courses = {

        get_course_identity(record)

        for record in course_records

    }

    unique_knowledge_points = {

        get_knowledge_assessment_identity(
            record
        )

        for record in knowledge_records

    }

    all_assessed_courses = {

        get_course_identity(record)

        for record in (
            course_records + knowledge_records
        )

    }

    language_counts = {

        language: 0

        for language in TUTORING_LANGUAGES

    }

    for record in (
        course_records + knowledge_records
    ):

        language_counts[
            record["assessment_language"]
        ] += 1

    return {

        "course_assessment_count": len(
            course_records
        ),

        "knowledge_assessment_count": len(
            knowledge_records
        ),

        "total_assessment_count": (

            len(course_records)

            + len(knowledge_records)

        ),

        "unique_course_assessment_count": len(
            unique_courses
        ),

        "unique_knowledge_point_count": len(
            unique_knowledge_points
        ),

        "total_involved_course_count": len(
            all_assessed_courses
        ),

        "repeated_course_assessment_count": (

            len(course_records)

            - len(unique_courses)

        ),

        "repeated_knowledge_assessment_count": (

            len(knowledge_records)

            - len(unique_knowledge_points)

        ),

        "language_counts": language_counts,

    }


# ==========================================
# Retry Preparation Progress Synchronization
# ==========================================

def retry_assessment_progress_sync(
    student: dict,
    session_number: int
) -> dict:

    return sync_session_preparation_progress(

        student=student,

        session_number=session_number,

    )
