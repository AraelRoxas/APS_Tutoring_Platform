
from copy import deepcopy

from models.tutoring_session import (
    PREPARATION_STATUSES,
    get_current_timestamp,
    _validate_timestamp,
    validate_course_assessment,
    validate_knowledge_assessment,
    validate_tutoring_session,
)

from models.preparation_progress import (
    TARGET_LANGUAGES,
    DEFAULT_PREPARATION_STATUS,
    create_preparation_progress,
    create_course_progress,
    create_knowledge_point_progress,
    create_latest_assessment_from_record,
    validate_preparation_progress,
)

from repositories.preparation_repository import (
    PREPARATION_LOCK,
    load_preparation_progress,
    load_or_create_preparation_progress,
    save_preparation_progress,
)

from repositories.tutoring_repository import (
    TUTORING_LOCK,
    load_tutoring_session,
    load_all_tutoring_sessions,
)

from repositories.student_repository import (
    validate_student_directory,
)

from repositories.transcript_repository import (
    load_transcript_analysis,
)

from repositories.course_repository import (
    load_course,
)

# ==========================================
# Constants
# ==========================================

UNASSESSED_STATUS = "unassessed"

CATEGORY_ORDER = (
    "Graduation Project",
    "Major Course",
    "Practical Course",
    "Major-related Course",
    "General Elective",
    "Unclassified",
)


# ==========================================
# Course Identity
# ==========================================

def get_course_identity(
    course: dict
) -> tuple:

    return (
        course["course_no"],
        course.get("course_id"),
        course["course_name"].strip(),
    )


# ==========================================
# Knowledge Point Identity
# ==========================================

def get_knowledge_point_identity(
    knowledge_point: dict
) -> tuple:

    return (
        knowledge_point["topic"].strip(),
        knowledge_point["knowledge_point"].strip(),
    )


# ==========================================
# Find Course Progress
# ==========================================

def find_course_progress(
    progress: dict,
    course: dict,
    allow_fallback: bool = True
) -> dict | None:

    identity = get_course_identity(
        course
    )

    exact_matches = [

        item

        for item in progress["courses"]

        if get_course_identity(item) == identity

    ]

    if len(exact_matches) > 1:

        raise ValueError(
            "Duplicate course progress records."
        )

    if exact_matches:

        return exact_matches[0]

    if not allow_fallback:

        return None

    # Fallback for transcript course renumbering.
    # Require both a linked course ID and a name.

    course_id = course.get(
        "course_id"
    )

    if course_id is None:

        return None

    course_name = course[
        "course_name"
    ].strip()

    fallback_matches = [

        item

        for item in progress["courses"]

        if (
            item.get("course_id") == course_id

            and item["course_name"].strip()
            == course_name
        )

    ]

    if len(fallback_matches) == 1:

        return fallback_matches[0]

    # Ambiguous matches must not be merged.

    return None


# ==========================================
# Find Knowledge Point Progress
# ==========================================

def find_knowledge_point_progress(
    course_progress: dict,
    knowledge_point: dict
) -> dict | None:

    identity = get_knowledge_point_identity(
        knowledge_point
    )

    matches = [

        item

        for item in course_progress[
            "knowledge_points"
        ]

        if get_knowledge_point_identity(item)
        == identity

    ]

    if len(matches) > 1:

        raise ValueError(
            "Duplicate knowledge point "
            "progress records."
        )

    return matches[0] if matches else None


# ==========================================
# Compare Assessment Time
# ==========================================

def get_assessment_order_key(
    assessment: dict
) -> tuple:

    timestamp = _validate_timestamp(
        assessment["assessed_at"],
        "assessment.assessed_at",
        required=True
    )

    assessment_id = assessment[
        "assessment_id"
    ]

    numeric_part = assessment_id.lstrip(
        "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        "abcdefghijklmnopqrstuvwxyz"
    )

    assessment_number = (

        int(numeric_part)

        if numeric_part.isdigit()

        else -1

    )

    return (
        timestamp,
        assessment["session_number"],
        assessment_number,
        assessment_id,
    )


# ==========================================
# Determine Newer Assessment
# ==========================================

def is_newer_assessment(
    existing: dict | None,
    candidate: dict
) -> bool:

    if existing is None:

        return True

    return (

        get_assessment_order_key(candidate)

        > get_assessment_order_key(existing)

    )


# ==========================================
# Get or Create Course Progress
# ==========================================

def get_or_create_course_progress(
    progress: dict,
    assessment: dict
) -> dict:

    # Use exact historical identity when applying
    # assessments. Do not silently merge courses
    # that may share the same name and course ID.

    course_progress = find_course_progress(
        progress,
        assessment,
        allow_fallback=False
    )

    if course_progress is not None:

        return course_progress

    course_progress = create_course_progress(

        course_no=assessment["course_no"],

        course_id=assessment.get("course_id"),

        course_name=assessment["course_name"],

    )

    progress["courses"].append(
        course_progress
    )

    return course_progress

# ==========================================
# Manual Preparation Status
# ==========================================

def is_manual_update_effective(
    item: dict
) -> bool:

    manual_update = item.get(
        "manual_update"
    )

    if manual_update is None:

        return False

    latest_assessment = item.get(
        "latest_assessment"
    )

    if latest_assessment is None:

        return True

    manual_time = _validate_timestamp(
        manual_update["updated_at"],
        "manual_update.updated_at",
        required=True,
    )

    assessment_time = _validate_timestamp(
        latest_assessment["assessed_at"],
        "latest_assessment.assessed_at",
        required=True,
    )

    return manual_time >= assessment_time


def apply_manual_preparation_status(
    item: dict,
    status: str,
    target_language: str,
    updated_at: str,
) -> None:

    if status not in PREPARATION_STATUSES:

        raise ValueError(
            "Invalid preparation status."
        )

    if target_language not in TARGET_LANGUAGES:

        raise ValueError(
            "Invalid target examination language."
        )

    item["manual_update"] = {
        "updated_at": updated_at,
        "target_language": target_language,
        "preparation_status": status,
    }

    item["preparation_status"] = status

# ==========================================
# Apply Course Assessment
# ==========================================

def apply_course_assessment(
    progress: dict,
    assessment: dict,
    session_number: int
) -> bool:

    validate_course_assessment(
        assessment
    )

    course_progress = (
        get_or_create_course_progress(
            progress,
            assessment
        )
    )

    latest_assessment = (
        create_latest_assessment_from_record(
            session_number,
            assessment
        )
    )

    if not is_newer_assessment(

        course_progress["latest_assessment"],

        latest_assessment

    ):

        return False

    course_progress["latest_assessment"] = (
        latest_assessment
    )

    if is_manual_update_effective(
        course_progress
    ):

        course_progress["preparation_status"] = (
            course_progress["manual_update"][
                "preparation_status"
            ]
        )

    else:

        course_progress["preparation_status"] = (
            assessment["preparation_status"]
        )

    return True

# ==========================================
# Apply Knowledge Point Assessment
# ==========================================

def apply_knowledge_assessment(
    progress: dict,
    assessment: dict,
    session_number: int
) -> bool:

    validate_knowledge_assessment(
        assessment
    )

    course_progress = (
        get_or_create_course_progress(
            progress,
            assessment
        )
    )

    knowledge_progress = (
        find_knowledge_point_progress(
            course_progress,
            assessment
        )
    )

    if knowledge_progress is None:

        knowledge_progress = (
            create_knowledge_point_progress(

                topic=assessment["topic"],

                topic_en=assessment["topic_en"],

                knowledge_point=assessment[
                    "knowledge_point"
                ],

                knowledge_point_en=assessment[
                    "knowledge_point_en"
                ],

            )
        )

        course_progress[
            "knowledge_points"
        ].append(
            knowledge_progress
        )

    latest_assessment = (
        create_latest_assessment_from_record(
            session_number,
            assessment
        )
    )

    if not is_newer_assessment(

        knowledge_progress["latest_assessment"],

        latest_assessment

    ):

        return False

    knowledge_progress["latest_assessment"] = (
        latest_assessment
    )

    if is_manual_update_effective(
        knowledge_progress
    ):

        knowledge_progress["preparation_status"] = (
            knowledge_progress["manual_update"][
                "preparation_status"
            ]
        )

    else:

        knowledge_progress["preparation_status"] = (
            assessment["preparation_status"]
        )

    # Refresh the English snapshot without
    # changing the Chinese knowledge identity.

    knowledge_progress["topic_en"] = (
        assessment["topic_en"]
    )

    knowledge_progress["knowledge_point_en"] = (
        assessment["knowledge_point_en"]
    )

    # Do not update the overall course status.

    return True


# ==========================================
# Update Progress Timestamp
# ==========================================

def update_progress_timestamp(
    progress: dict
) -> None:

    current_timestamp = (
        get_current_timestamp()
    )

    current_time = _validate_timestamp(
        current_timestamp,
        "current_timestamp",
        required=True
    )

    previous_time = _validate_timestamp(
        progress["updated_at"],
        "progress.updated_at",
        required=True
    )

    if current_time < previous_time:

        raise ValueError(
            "System time is earlier than the "
            "last preparation progress update."
        )

    progress["updated_at"] = (
        current_timestamp
    )


# ==========================================
# Apply Session Assessments
# ==========================================

def apply_session_assessments(
    progress: dict,
    session: dict
) -> dict:

    validate_preparation_progress(
        progress
    )

    validate_tutoring_session(
        session
    )

    if progress["student_id"] != session["student_id"]:

        raise ValueError(
            "Preparation progress and tutoring "
            "session student IDs do not match."
        )

    candidate = deepcopy(
        progress
    )

    session_number = session[
        "session_info"
    ]["session_number"]

    updated_courses = 0

    updated_knowledge_points = 0

    for assessment in session[
        "course_assessments"
    ]:

        changed = apply_course_assessment(

            progress=candidate,

            assessment=assessment,

            session_number=session_number,

        )

        if changed:

            updated_courses += 1

    for assessment in session[
        "knowledge_assessments"
    ]:

        changed = apply_knowledge_assessment(

            progress=candidate,

            assessment=assessment,

            session_number=session_number,

        )

        if changed:

            updated_knowledge_points += 1

    if candidate != progress:

        update_progress_timestamp(
            candidate
        )

    validate_preparation_progress(
        candidate
    )

    return {

        "progress": candidate,

        "updated_courses": updated_courses,

        "updated_knowledge_points": (
            updated_knowledge_points
        ),

        "changed": candidate != progress,

    }


# ==========================================
# Synchronize Persisted Session Assessments
# ==========================================

def sync_session_preparation_progress(
    student: dict,
    session_number: int
) -> dict:

    # Always acquire locks in this order:
    # tutoring lock -> preparation lock.

    with TUTORING_LOCK, PREPARATION_LOCK:

        session = load_tutoring_session(

            student=student,

            session_number=session_number,

        )

        if session is None:

            raise FileNotFoundError(
                "Tutoring session does not exist."
            )

        original_progress = (
            load_preparation_progress(
                student
            )
        )

        if original_progress is None:

            raise FileNotFoundError(
                "Preparation progress is missing. "
                "Rebuild the preparation record first."
            )

        result = apply_session_assessments(

            progress=original_progress,

            session=session,

        )

        if result["changed"]:

            saved_progress = (
                save_preparation_progress(

                    student=student,

                    progress=result["progress"],

                    expected_progress=original_progress,

                )
            )

            result["progress"] = (
                saved_progress
            )

        return result



# ==========================================
# Restore Manual Preparation Updates
# ==========================================

def restore_manual_item_update(
    original_item: dict,
    rebuilt_item: dict,
) -> None:

    manual_update = original_item.get(
        "manual_update"
    )

    if manual_update is None:

        return

    rebuilt_item["manual_update"] = deepcopy(
        manual_update
    )

    if is_manual_update_effective(
        rebuilt_item
    ):

        rebuilt_item["preparation_status"] = (
            manual_update["preparation_status"]
        )


def restore_manual_preparation_updates(
    original_progress: dict,
    rebuilt_progress: dict,
) -> None:

    for original_course in original_progress[
        "courses"
    ]:

        manual_points = [

            point

            for point in original_course[
                "knowledge_points"
            ]

            if point.get("manual_update") is not None

        ]

        if (
            original_course.get("manual_update") is None
            and not manual_points
        ):

            continue

        rebuilt_course = (
            get_or_create_course_progress(

                progress=rebuilt_progress,

                assessment=original_course,

            )
        )

        restore_manual_item_update(

            original_item=original_course,

            rebuilt_item=rebuilt_course,

        )

        for original_point in manual_points:

            rebuilt_point = (
                find_knowledge_point_progress(

                    rebuilt_course,

                    original_point,

                )
            )

            if rebuilt_point is None:

                rebuilt_point = (
                    create_knowledge_point_progress(

                        topic=original_point["topic"],

                        topic_en=original_point["topic_en"],

                        knowledge_point=original_point[
                            "knowledge_point"
                        ],

                        knowledge_point_en=original_point[
                            "knowledge_point_en"
                        ],

                    )
                )

                rebuilt_course[
                    "knowledge_points"
                ].append(
                    rebuilt_point
                )

            restore_manual_item_update(

                original_item=original_point,

                rebuilt_item=rebuilt_point,

            )


# ==========================================
# Rebuild Preparation Progress
# ==========================================

def rebuild_preparation_progress(
    student: dict,
    target_language: str | None = None
) -> dict:

    with TUTORING_LOCK, PREPARATION_LOCK:

        validate_student_directory(
            student
        )

        original_progress = (
            load_preparation_progress(
                student
            )
        )

        if original_progress is not None:

            if target_language is None:

                target_language = (
                    original_progress[
                        "target_language"
                    ]
                )

            elif target_language != original_progress[
                "target_language"
            ]:

                raise ValueError(
                    "Use the target language "
                    "change interface first."
                )

        elif target_language is None:

            raise ValueError(
                "Target language is required "
                "when rebuilding a missing record."
            )

        if target_language not in TARGET_LANGUAGES:

            raise ValueError(
                "Invalid target examination language."
            )

        sessions = load_all_tutoring_sessions(
            student
        )

        rebuilt_progress = (
            create_preparation_progress(

                student_id=student["student_id"],

                target_language=target_language,

            )
        )

        for session in sessions:

            result = apply_session_assessments(

                progress=rebuilt_progress,

                session=session,

            )

            rebuilt_progress = result[
                "progress"
            ]

        if original_progress is not None:

            restore_manual_preparation_updates(

                original_progress=original_progress,

                rebuilt_progress=rebuilt_progress,

            )

        update_progress_timestamp(
            rebuilt_progress
        )

        validate_preparation_progress(
            rebuilt_progress
        )

        # Create a new storage record only after
        # successfully rebuilding the full history.

        if original_progress is None:

            original_progress = (
                load_or_create_preparation_progress(

                    student=student,

                    target_language=target_language,

                )
            )

        # Avoid rewriting identical content.

        if (

            original_progress["courses"]

            == rebuilt_progress["courses"]

            and original_progress["target_language"]

            == rebuilt_progress["target_language"]

        ):

            return original_progress

        return save_preparation_progress(

            student=student,

            progress=rebuilt_progress,

            expected_progress=original_progress,

        )


# ==========================================
# Get Effective Preparation Status
# ==========================================


def get_effective_preparation_status(
    item: dict | None,
    target_language: str
) -> str:

    if target_language not in TARGET_LANGUAGES:

        raise ValueError(
            "Invalid target examination language."
        )

    if item is None:

        return UNASSESSED_STATUS

    latest_assessment = item.get(
        "latest_assessment"
    )

    manual_update = item.get(
        "manual_update"
    )

    if (
        latest_assessment is None
        and manual_update is None
    ):

        return UNASSESSED_STATUS

    if is_manual_update_effective(item):

        status = manual_update[
            "preparation_status"
        ]

        status_language = manual_update[
            "target_language"
        ]

    else:

        status = item[
            "preparation_status"
        ]

        status_language = latest_assessment[
            "assessment_language"
        ]

    if (
        status == "prepared_foreign"
        and status_language != target_language
    ):

        return "prepared"

    return status



# ==========================================
# Get Transcript Course Category
# ==========================================

def get_transcript_course_category(
    course: dict
) -> str:

    classification = course.get(
        "classification",
        {}
    )

    if classification.get("status") != "classified":

        return "Unclassified"

    category = classification.get(
        "course_category"
    ) or {}

    primary = category.get(
        "primary"
    )

    if primary not in CATEGORY_ORDER:

        return "Unclassified"

    return primary


# ==========================================
# Get Knowledge Base Index
# ==========================================

def build_knowledge_base_index(
    knowledge_base_courses: list
) -> dict:

    index = {}

    for course in knowledge_base_courses:

        course_id = course.get(
            "course_id"
        )

        if not course_id:

            raise ValueError(
                "Knowledge base course ID is missing."
            )

        if course_id in index:

            raise ValueError(
                f"Duplicate knowledge base course ID: "
                f"{course_id}"
            )

        index[course_id] = course

    return index


# ==========================================
# Resolve Current Course Progress
# ==========================================

def resolve_current_course_progress(
    progress: dict,
    course: dict,
    transcript_courses: list
) -> tuple:

    # Prefer the exact historical identity.

    exact_match = find_course_progress(

        progress=progress,

        course=course,

        allow_fallback=False,

    )

    if exact_match is not None:

        return exact_match, "exact"

    course_id = course.get(
        "course_id"
    )

    if course_id is None:

        return None, "unassessed"

    course_name = course[
        "course_name"
    ].strip()

    current_matches = [

        item

        for item in transcript_courses

        if (
            item.get("course_id") == course_id

            and item["course_name"].strip()
            == course_name
        )

    ]

    historical_matches = [

        item

        for item in progress["courses"]

        if (
            item.get("course_id") == course_id

            and item["course_name"].strip()
            == course_name
        )

    ]

    if not historical_matches:

        return None, "unassessed"

    if (

        len(current_matches) == 1

        and len(historical_matches) == 1

    ):

        return historical_matches[0], "renumbered"

    # Do not guess when multiple historical
    # or current courses share the same identity.

    return None, "review_required"


# ==========================================
# Build Current Knowledge Point Overview
# ==========================================

def get_knowledge_point_overview(
    knowledge_base_course: dict | None,
    course_progress: dict | None,
    target_language: str
) -> list:

    if knowledge_base_course is None:

        return []

    mind_map = knowledge_base_course.get(
        "mind_map"
    ) or []

    overview = []

    for module in mind_map:

        for child in module["children"]:

            knowledge_point = {

                "topic": module["topic"],

                "topic_en": module["topic_en"],

                "knowledge_point": child["name"],

                "knowledge_point_en": child["name_en"],

            }

            knowledge_progress = None

            if course_progress is not None:

                knowledge_progress = (
                    find_knowledge_point_progress(

                        course_progress,

                        knowledge_point,

                    )
                )

            status = (
                get_effective_preparation_status(

                    knowledge_progress,

                    target_language,

                )
            )

            knowledge_point[
                "preparation_status"
            ] = status

            knowledge_point[
                "latest_assessment"
            ] = (

                deepcopy(
                    knowledge_progress[
                        "latest_assessment"
                    ]
                )

                if knowledge_progress is not None

                else None

            )

            overview.append(
                knowledge_point
            )

    return overview


# ==========================================
# Build Current Course Overview
# ==========================================

def get_course_preparation_overview(
    student: dict,
    transcript: dict,
    knowledge_base_courses: list,
    progress: dict | None = None
) -> list:

    if transcript["student_id"] != student["student_id"]:

        raise ValueError(
            "Transcript student ID does not match."
        )

    if progress is None:

        progress = load_preparation_progress(
            student
        )

    if progress is None:

        raise FileNotFoundError(
            "Preparation progress is missing."
        )

    validate_preparation_progress(
        progress
    )

    if progress["student_id"] != student["student_id"]:

        raise ValueError(
            "Preparation progress student ID "
            "does not match."
        )

    target_language = progress[
        "target_language"
    ]

    knowledge_base_index = (
        build_knowledge_base_index(
            knowledge_base_courses
        )
    )

    transcript_courses = transcript[
        "courses"
    ]

    overview = []

    for course in transcript_courses:

        course_progress, match_status = (
            resolve_current_course_progress(

                progress=progress,

                course=course,

                transcript_courses=transcript_courses,

            )
        )

        course_id = course.get(
            "course_id"
        )

        knowledge_base_course = None

        if course.get("matching", {}).get(
            "status"
        ) == "matched":

            knowledge_base_course = (
                knowledge_base_index.get(
                    course_id
                )
            )

        knowledge_points = (
            get_knowledge_point_overview(

                knowledge_base_course=knowledge_base_course,

                course_progress=course_progress,

                target_language=target_language,

            )
        )

        overview.append({

            "course_no": course["course_no"],

            "course_id": course_id,

            "course_name": course["course_name"],

            "course_name_en": (
                knowledge_base_course.get("course_name_en") or ""
                if knowledge_base_course is not None
                else ""
            ),

            "course_category": (
                get_transcript_course_category(
                    course
                )
            ),

            "preparation_status": (
                get_effective_preparation_status(

                    course_progress,

                    target_language,

                )
            ),

            "progress_match_status": match_status,

            "latest_assessment": (

                deepcopy(
                    course_progress[
                        "latest_assessment"
                    ]
                )

                if course_progress is not None

                else None

            ),

            "knowledge_points": knowledge_points,

        })

    return overview


# ==========================================
# Calculate Status Statistics
# ==========================================


def calculate_status_statistics(
    items: list
) -> dict:

    status_counts = {

        status: 0

        for status in PREPARATION_STATUSES

    }

    status_counts[
        UNASSESSED_STATUS
    ] = 0

    for item in items:

        status = item[
            "preparation_status"
        ]

        if status not in status_counts:

            raise ValueError(
                f"Invalid preparation status: "
                f"{status}"
            )

        status_counts[status] += 1

    total = len(items)

    status_set_count = (

        total

        - status_counts[UNASSESSED_STATUS]

    )

    assessed_count = sum(

        item.get("latest_assessment") is not None

        for item in items

    )

    prepared_count = (

        status_counts["prepared"]

        + status_counts["prepared_cn"]

        + status_counts["prepared_foreign"]

    )

    chinese_ready_count = (

        status_counts["prepared_cn"]

        + status_counts["prepared_foreign"]

    )

    foreign_ready_count = (
        status_counts["prepared_foreign"]
    )

    def calculate_rate(count):

        if total == 0:

            return None

        return round(
            count / total * 100,
            2,
        )

    return {

        "total": total,

        "status_counts": status_counts,

        "status_set_count": status_set_count,

        "assessed_count": assessed_count,

        "prepared_count": prepared_count,

        "chinese_ready_count": chinese_ready_count,

        "foreign_ready_count": foreign_ready_count,

        "status_set_rate": (
            calculate_rate(status_set_count)
        ),

        "assessment_rate": (
            calculate_rate(assessed_count)
        ),

        "preparation_rate": (
            calculate_rate(prepared_count)
        ),

        "chinese_ready_rate": (
            calculate_rate(chinese_ready_count)
        ),

        "foreign_ready_rate": (
            calculate_rate(foreign_ready_count)
        ),

    }


# ==========================================
# Get Preparation Statistics
# ==========================================

def get_preparation_statistics(
    course_overview: list
) -> dict:

    all_knowledge_points = [

        knowledge_point

        for course in course_overview

        for knowledge_point in course[
            "knowledge_points"
        ]

    ]

    category_statistics = {}

    for category in CATEGORY_ORDER:

        category_courses = [

            course

            for course in course_overview

            if course["course_category"] == category

        ]

        category_knowledge_points = [

            knowledge_point

            for course in category_courses

            for knowledge_point in course[
                "knowledge_points"
            ]

        ]

        category_statistics[category] = {

            "courses": calculate_status_statistics(
                category_courses
            ),

            "knowledge_points": (
                calculate_status_statistics(
                    category_knowledge_points
                )
            ),

        }

    return {

        "courses": calculate_status_statistics(
            course_overview
        ),

        "knowledge_points": (
            calculate_status_statistics(
                all_knowledge_points
            )
        ),

        "category_statistics": category_statistics,

        "courses_with_knowledge_points": sum(

            bool(course["knowledge_points"])

            for course in course_overview

        ),

        "review_required_courses": [

            {

                "course_no": course["course_no"],

                "course_id": course["course_id"],

                "course_name": course["course_name"],

            }

            for course in course_overview

            if course["progress_match_status"]
            == "review_required"

        ],

    }


# ==========================================
# Update Course Preparation Status
# ==========================================

def update_course_preparation_status(
    student: dict,
    course_no: int,
    status: str,
) -> dict:

    if status not in PREPARATION_STATUSES:

        raise ValueError(
            "Invalid preparation status."
        )

    with PREPARATION_LOCK:

        student_dir = validate_student_directory(
            student
        )

        if student_dir.parent.name != "in_progress":

            raise ValueError(
                "Only in-progress students can "
                "update preparation progress."
            )

        transcript = load_transcript_analysis(
            student
        )

        if transcript is None:

            raise FileNotFoundError(
                "Transcript analysis is missing."
            )

        if transcript["student_id"] != student["student_id"]:

            raise ValueError(
                "Transcript student ID does not match."
            )

        transcript_courses = transcript[
            "courses"
        ]

        matching_courses = [

            course

            for course in transcript_courses

            if course["course_no"] == course_no

        ]

        if len(matching_courses) != 1:

            raise ValueError(
                "Cannot uniquely identify "
                "the selected transcript course."
            )

        course = matching_courses[0]

        original_progress = (
            load_preparation_progress(
                student
            )
        )

        if original_progress is None:

            raise FileNotFoundError(
                "Preparation progress is missing."
            )

        candidate = deepcopy(
            original_progress
        )

        course_progress, match_status = (
            resolve_current_course_progress(

                progress=candidate,

                course=course,

                transcript_courses=transcript_courses,

            )
        )

        if match_status == "review_required":

            raise ValueError(
                "Cannot uniquely identify the "
                "historical course progress."
            )

        target_language = candidate[
            "target_language"
        ]

        current_status = (
            get_effective_preparation_status(

                item=course_progress,

                target_language=target_language,

            )
        )

        if current_status == status:

            return original_progress

        if course_progress is None:

            course_progress = (
                get_or_create_course_progress(

                    progress=candidate,

                    assessment=course,

                )
            )

        update_progress_timestamp(
            candidate
        )

        apply_manual_preparation_status(

            item=course_progress,

            status=status,

            target_language=target_language,

            updated_at=candidate["updated_at"],

        )

        validate_preparation_progress(
            candidate
        )

        return save_preparation_progress(

            student=student,

            progress=candidate,

            expected_progress=original_progress,

        )


# ==========================================
# Update Knowledge Point Preparation Status
# ==========================================

def update_knowledge_point_preparation_status(
    student: dict,
    course_no: int,
    topic: str,
    knowledge_point: str,
    status: str,
) -> dict:

    if status not in PREPARATION_STATUSES:

        raise ValueError(
            "Invalid preparation status."
        )

    with PREPARATION_LOCK:

        student_dir = validate_student_directory(
            student
        )

        if student_dir.parent.name != "in_progress":

            raise ValueError(
                "Only in-progress students can "
                "update preparation progress."
            )

        transcript = load_transcript_analysis(
            student
        )

        if transcript is None:

            raise FileNotFoundError(
                "Transcript analysis is missing."
            )

        if transcript["student_id"] != student["student_id"]:

            raise ValueError(
                "Transcript student ID does not match."
            )

        transcript_courses = transcript[
            "courses"
        ]

        matching_courses = [

            course

            for course in transcript_courses

            if course["course_no"] == course_no

        ]

        if len(matching_courses) != 1:

            raise ValueError(
                "Cannot uniquely identify "
                "the selected transcript course."
            )

        course = matching_courses[0]

        course_id = course.get(
            "course_id"
        )

        if (
            course_id is None
            or course.get(
                "matching", {}
            ).get("status") != "matched"
        ):

            raise ValueError(
                "The selected course is not linked "
                "to the knowledge base."
            )

        knowledge_base_course = load_course(
            course_id
        )

        if knowledge_base_course is None:

            raise FileNotFoundError(
                "Knowledge base course is missing."
            )

        matching_points = []

        for module in knowledge_base_course[
            "mind_map"
        ]:

            if module["topic"].strip() != topic.strip():

                continue

            for child in module["children"]:

                if child["name"].strip() != knowledge_point.strip():

                    continue

                matching_points.append({

                    "topic": module["topic"],

                    "topic_en": module["topic_en"],

                    "knowledge_point": child["name"],

                    "knowledge_point_en": child["name_en"],

                })

        if len(matching_points) != 1:

            raise ValueError(
                "Cannot uniquely identify "
                "the selected knowledge point."
            )

        point = matching_points[0]

        original_progress = (
            load_preparation_progress(
                student
            )
        )

        if original_progress is None:

            raise FileNotFoundError(
                "Preparation progress is missing."
            )

        candidate = deepcopy(
            original_progress
        )

        course_progress, match_status = (
            resolve_current_course_progress(

                progress=candidate,

                course=course,

                transcript_courses=transcript_courses,

            )
        )

        if match_status == "review_required":

            raise ValueError(
                "Cannot uniquely identify "
                "the historical course progress."
            )

        if course_progress is None:

            course_progress = (
                get_or_create_course_progress(

                    progress=candidate,

                    assessment=course,

                )
            )

        point_progress = (
            find_knowledge_point_progress(

                course_progress=course_progress,

                knowledge_point=point,

            )
        )

        target_language = candidate[
            "target_language"
        ]

        current_status = (
            get_effective_preparation_status(

                item=point_progress,

                target_language=target_language,

            )
        )

        if current_status == status:

            return original_progress

        if point_progress is None:

            point_progress = (
                create_knowledge_point_progress(

                    topic=point["topic"],

                    topic_en=point["topic_en"],

                    knowledge_point=point[
                        "knowledge_point"
                    ],

                    knowledge_point_en=point[
                        "knowledge_point_en"
                    ],

                )
            )

            course_progress[
                "knowledge_points"
            ].append(
                point_progress
            )

        update_progress_timestamp(
            candidate
        )

        apply_manual_preparation_status(

            item=point_progress,

            status=status,

            target_language=target_language,

            updated_at=candidate["updated_at"],

        )

        validate_preparation_progress(
            candidate
        )

        return save_preparation_progress(

            student=student,

            progress=candidate,

            expected_progress=original_progress,

        )


# ==========================================
# Change Target Examination Language
# ==========================================

def change_target_language(
    student: dict,
    target_language: str
) -> dict:

    if target_language not in TARGET_LANGUAGES:

        raise ValueError(
            "Target language must be "
            "English or German."
        )

    with TUTORING_LOCK, PREPARATION_LOCK:

        student_dir = validate_student_directory(
            student
        )

        if student_dir.parent.name != "in_progress":

            raise ValueError(
                "Only in-progress students can "
                "change their target language."
            )

        sessions = load_all_tutoring_sessions(
            student
        )

        if any(

            session["session_info"]["status"]
            == "in_progress"

            for session in sessions

        ):

            raise ValueError(
                "Target language cannot be changed "
                "during an active tutoring session."
            )

        original_progress = (
            load_preparation_progress(
                student
            )
        )

        if original_progress is None:

            raise FileNotFoundError(
                "Preparation progress does not exist."
            )

        if (

            original_progress["target_language"]

            == target_language

        ):

            return original_progress

        candidate = deepcopy(
            original_progress
        )

        candidate["target_language"] = (
            target_language
        )

        # Preserve historical assessments.
        # Effective status is recalculated when
        # generating the current overview.

        update_progress_timestamp(
            candidate
        )

        return save_preparation_progress(

            student=student,

            progress=candidate,

            expected_progress=original_progress,

        )
