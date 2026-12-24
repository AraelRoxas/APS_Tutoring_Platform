
from copy import deepcopy

from models.tutoring_session import (
    HOMEWORK_REVIEW_STATUSES,
    get_phase_name,
    validate_tutoring_session,
)

from repositories.tutoring_repository import (
    TUTORING_LOCK,
    load_tutoring_session,
)

from services.tutoring_session_service import (
    validate_tutoring_student,
    save_active_tutoring_session,
)

from services.tutoring_assessment_service import (
    get_session_assessment_history,
    get_session_assessment_statistics,
    get_knowledge_assessment_identity,
)

from services.preparation_progress_service import (
    get_course_identity,
    get_assessment_order_key,
)

# ==========================================
# Constants
# ==========================================

SUMMARY_FIELDS = (

    "overall_performance",

    "strengths",

    "weaknesses",

    "improvement_suggestions",

)

SUMMARY_FIELD_LABELS = {

    "overall_performance": "整体表现",

    "strengths": "学生优势",

    "weaknesses": "存在不足",

    "improvement_suggestions": "改进建议",

}

HOMEWORK_REVIEW_LABELS = {

    "pending": "未完成",

    "partial": "部分完成",

    "completed": "已完成",

}

PREPARATION_LABELS = {

    "not_prepared": "未准备",

    "prepared": "已准备",

    "needs_improvement": "待优化",

    "prepared_cn": "已中文准备",

    "prepared_foreign": "已外语准备",

}


# ==========================================
# Validate Text
# ==========================================

def normalize_summary_text(
    value: str,
    field: str,
    required: bool = False
) -> str:

    if not isinstance(value, str):

        raise ValueError(
            f"{field} must be a string."
        )

    value = value.strip()

    if required and not value:

        raise ValueError(
            f"{field} cannot be empty."
        )

    return value


# ==========================================
# Load Active Summary Session
# ==========================================

def load_active_summary_session(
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
            "Reload it before continuing."
        )

    if session["session_info"]["status"] != (
        "in_progress"
    ):

        raise ValueError(
            "Only active tutoring sessions "
            "can update summary information."
        )

    return current_student, session


# ==========================================
# Get Latest Session Assessments
# ==========================================

def get_latest_session_assessments(
    session: dict,
    assessment_type: str
) -> list:

    validate_tutoring_session(session)

    if assessment_type == "course":

        records = session[
            "course_assessments"
        ]

        identity_function = get_course_identity

    elif assessment_type == "knowledge":

        records = session[
            "knowledge_assessments"
        ]

        identity_function = (
            get_knowledge_assessment_identity
        )

    else:

        raise ValueError(
            "Invalid assessment type."
        )

    session_number = session[
        "session_info"
    ]["session_number"]

    latest_records = {}

    for record in records:

        identity = identity_function(
            record
        )

        candidate = deepcopy(record)

        candidate["session_number"] = (
            session_number
        )

        existing = latest_records.get(
            identity
        )

        if (

            existing is None

            or get_assessment_order_key(candidate)

            > get_assessment_order_key(existing)

        ):

            latest_records[identity] = (
                candidate
            )

    return list(
        latest_records.values()
    )


# ==========================================
# Get Preparation Status Distribution
# ==========================================

def get_assessment_status_distribution(
    assessments: list
) -> dict:

    distribution = {

        status: 0

        for status in PREPARATION_LABELS

    }

    for assessment in assessments:

        status = assessment[
            "preparation_status"
        ]

        if status not in distribution:

            raise ValueError(
                f"Invalid preparation status: {status}"
            )

        distribution[status] += 1

    return distribution


# ==========================================
# Get Assessment Summary
# ==========================================

def get_assessment_summary(
    session: dict
) -> dict:

    statistics = (
        get_session_assessment_statistics(
            session
        )
    )

    latest_courses = (
        get_latest_session_assessments(

            session=session,

            assessment_type="course",

        )
    )

    latest_knowledge = (
        get_latest_session_assessments(

            session=session,

            assessment_type="knowledge",

        )
    )

    attention_statuses = (

        "not_prepared",

        "needs_improvement",

    )

    courses_requiring_attention = [

        deepcopy(record)

        for record in latest_courses

        if record["preparation_status"]
        in attention_statuses

    ]

    knowledge_requiring_attention = [

        deepcopy(record)

        for record in latest_knowledge

        if record["preparation_status"]
        in attention_statuses

    ]

    return {

        "statistics": statistics,

        "latest_course_assessments": (
            latest_courses
        ),

        "latest_knowledge_assessments": (
            latest_knowledge
        ),

        "course_status_distribution": (
            get_assessment_status_distribution(
                latest_courses
            )
        ),

        "knowledge_status_distribution": (
            get_assessment_status_distribution(
                latest_knowledge
            )
        ),

        "courses_requiring_attention": (
            courses_requiring_attention
        ),

        "knowledge_requiring_attention": (
            knowledge_requiring_attention
        ),

    }


# ==========================================
# Load Previous Completed Session
# ==========================================

def load_previous_completed_session(
    student: dict,
    session_number: int
) -> dict | None:

    if (

        type(session_number) is not int

        or session_number < 1

    ):

        raise ValueError(
            "Invalid session number."
        )

    if session_number == 1:

        return None

    previous_session = load_tutoring_session(

        student=student,

        session_number=session_number - 1,

    )

    if previous_session is None:

        raise FileNotFoundError(
            "Previous tutoring session "
            "does not exist."
        )

    validate_tutoring_session(
        previous_session
    )

    if previous_session[
        "session_info"
    ]["status"] != "completed":

        raise ValueError(
            "Previous tutoring session "
            "has not been completed."
        )

    return previous_session


# ==========================================
# Get Previous Homework
# ==========================================

def get_previous_homework(
    student: dict,
    session: dict
) -> list:

    validate_tutoring_session(session)

    if student["student_id"] != session["student_id"]:

        raise ValueError(
            "Session student ID does not match."
        )

    session_number = session[
        "session_info"
    ]["session_number"]

    previous_session = (
        load_previous_completed_session(

            student=student,

            session_number=session_number,

        )
    )

    if previous_session is None:

        return []

    previous_number = previous_session[
        "session_info"
    ]["session_number"]

    review_index = {

        (
            review["source_session_number"],
            review["task_id"],
        ): review

        for review in session["homework_review"]

    }

    homework = []

    for task in previous_session[
        "homework"
    ]["tasks"]:

        identity = (

            previous_number,

            task["task_id"],

        )

        review = review_index.get(
            identity
        )

        homework.append({

            "source_session_number": (
                previous_number
            ),

            "task_id": task["task_id"],

            "content": task["content"],

            "reviewed": review is not None,

            "status": (

                review["status"]

                if review is not None

                else None

            ),

            "comment": (

                review["comment"]

                if review is not None

                else ""

            ),

        })

    return homework


# ==========================================
# Get Homework Review Statistics
# ==========================================

def get_homework_review_statistics(
    student: dict,
    session: dict
) -> dict:

    homework = get_previous_homework(

        student=student,

        session=session,

    )

    distribution = {

        status: 0

        for status in HOMEWORK_REVIEW_STATUSES

    }

    reviewed_count = 0

    for task in homework:

        if task["reviewed"]:

            reviewed_count += 1

            distribution[
                task["status"]
            ] += 1

    total_count = len(homework)

    return {

        "total_count": total_count,

        "reviewed_count": reviewed_count,

        "unreviewed_count": (
            total_count - reviewed_count
        ),

        "completed_count": (
            distribution["completed"]
        ),

        "partial_count": (
            distribution["partial"]
        ),

        "pending_count": (
            distribution["pending"]
        ),

        "completion_rate": (

            round(

                distribution["completed"]
                / total_count * 100,

                2,

            )

            if total_count > 0

            else None

        ),

        "all_reviewed": (
            reviewed_count == total_count
        ),

    }


# ==========================================
# Save Homework Review
# ==========================================

def save_homework_review(
    student: dict,
    session_number: int,
    expected_session: dict,
    source_session_number: int,
    task_id: str,
    status: str,
    comment: str = ""
) -> dict:

    if status not in HOMEWORK_REVIEW_STATUSES:

        raise ValueError(
            "Invalid homework review status."
        )

    task_id = normalize_summary_text(

        task_id,

        "task_id",

        required=True,

    )

    comment = normalize_summary_text(

        comment,

        "comment",

    )

    with TUTORING_LOCK:

        current_student, existing = (
            load_active_summary_session(

                student=student,

                session_number=session_number,

                expected_session=expected_session,

            )
        )

        previous_homework = get_previous_homework(

            student=current_student,

            session=existing,

        )

        matches = [

            task

            for task in previous_homework

            if (

                task["source_session_number"]
                == source_session_number

                and task["task_id"] == task_id

            )

        ]

        if len(matches) != 1:

            raise ValueError(
                "The homework task does not "
                "exist in the previous session."
            )

        candidate = deepcopy(existing)

        reviews = candidate[
            "homework_review"
        ]

        review_record = {

            "source_session_number": (
                source_session_number
            ),

            "task_id": task_id,

            "status": status,

            "comment": comment,

        }

        # Update the existing review instead
        # of creating duplicate review records.

        for index, review in enumerate(reviews):

            if (

                review["source_session_number"]
                == source_session_number

                and review["task_id"] == task_id

            ):

                reviews[index] = review_record

                break

        else:

            reviews.append(
                review_record
            )

        return save_active_tutoring_session(

            student=current_student,

            session=candidate,

            expected_session=existing,

        )


# ==========================================
# Update Session Summary
# ==========================================

def update_session_summary(
    student: dict,
    session_number: int,
    expected_session: dict,
    overall_performance: str,
    strengths: str,
    weaknesses: str,
    improvement_suggestions: str
) -> dict:

    summary = {

        "overall_performance": (
            overall_performance
        ),

        "strengths": strengths,

        "weaknesses": weaknesses,

        "improvement_suggestions": (
            improvement_suggestions
        ),

    }

    for field in SUMMARY_FIELDS:

        summary[field] = (
            normalize_summary_text(

                summary[field],

                field,

            )
        )

    with TUTORING_LOCK:

        current_student, existing = (
            load_active_summary_session(

                student=student,

                session_number=session_number,

                expected_session=expected_session,

            )
        )

        candidate = deepcopy(existing)

        candidate["summary"] = summary

        return save_active_tutoring_session(

            student=current_student,

            session=candidate,

            expected_session=existing,

        )


# ==========================================
# Generate Homework Task ID
# ==========================================

def generate_homework_task_id(
    session: dict
) -> str:

    maximum_number = 0

    for task in session["homework"]["tasks"]:

        task_id = task["task_id"]

        if not task_id.startswith("HW"):

            raise ValueError(
                "Invalid homework task ID."
            )

        numeric_part = task_id[2:]

        if not numeric_part.isdigit():

            raise ValueError(
                "Invalid homework task number."
            )

        maximum_number = max(

            maximum_number,

            int(numeric_part),

        )

    return f"HW{maximum_number + 1:03d}"


# ==========================================
# Add Homework Task
# ==========================================

def add_homework_task(
    student: dict,
    session_number: int,
    expected_session: dict,
    content: str
) -> dict:

    content = normalize_summary_text(

        content,

        "homework content",

        required=True,

    )

    with TUTORING_LOCK:

        current_student, existing = (
            load_active_summary_session(

                student=student,

                session_number=session_number,

                expected_session=expected_session,

            )
        )

        candidate = deepcopy(existing)

        tasks = candidate["homework"]["tasks"]

        if any(

            task["content"].strip() == content

            for task in tasks

        ):

            raise ValueError(
                "This homework task already exists."
            )

        task = {

            "task_id": generate_homework_task_id(
                candidate
            ),

            "content": content,

        }

        tasks.append(task)

        return save_active_tutoring_session(

            student=current_student,

            session=candidate,

            expected_session=existing,

        )


# ==========================================
# Update Homework Task
# ==========================================

def update_homework_task(
    student: dict,
    session_number: int,
    expected_session: dict,
    task_id: str,
    content: str
) -> dict:

    content = normalize_summary_text(

        content,

        "homework content",

        required=True,

    )

    with TUTORING_LOCK:

        current_student, existing = (
            load_active_summary_session(

                student=student,

                session_number=session_number,

                expected_session=expected_session,

            )
        )

        candidate = deepcopy(existing)

        tasks = candidate["homework"]["tasks"]

        if any(

            task["task_id"] != task_id

            and task["content"].strip() == content

            for task in tasks

        ):

            raise ValueError(
                "Duplicate homework content."
            )

        for task in tasks:

            if task["task_id"] == task_id:

                task["content"] = content

                break

        else:

            raise ValueError(
                "Homework task does not exist."
            )

        return save_active_tutoring_session(

            student=current_student,

            session=candidate,

            expected_session=existing,

        )


# ==========================================
# Remove Homework Task
# ==========================================

def remove_homework_task(
    student: dict,
    session_number: int,
    expected_session: dict,
    task_id: str
) -> dict:

    with TUTORING_LOCK:

        current_student, existing = (
            load_active_summary_session(

                student=student,

                session_number=session_number,

                expected_session=expected_session,

            )
        )

        candidate = deepcopy(existing)

        tasks = candidate["homework"]["tasks"]

        remaining_tasks = [

            task

            for task in tasks

            if task["task_id"] != task_id

        ]

        if len(remaining_tasks) == len(tasks):

            raise ValueError(
                "Homework task does not exist."
            )

        candidate["homework"]["tasks"] = (
            remaining_tasks
        )

        return save_active_tutoring_session(

            student=current_student,

            session=candidate,

            expected_session=existing,

        )


# ==========================================
# Update Homework Instructions
# ==========================================

def update_homework_instructions(
    student: dict,
    session_number: int,
    expected_session: dict,
    precautions: str,
    next_session_plan: str
) -> dict:

    precautions = normalize_summary_text(

        precautions,

        "precautions",

    )

    next_session_plan = normalize_summary_text(

        next_session_plan,

        "next_session_plan",

    )

    with TUTORING_LOCK:

        current_student, existing = (
            load_active_summary_session(

                student=student,

                session_number=session_number,

                expected_session=expected_session,

            )
        )

        candidate = deepcopy(existing)

        candidate["homework"][
            "precautions"
        ] = precautions

        candidate["homework"][
            "next_session_plan"
        ] = next_session_plan

        return save_active_tutoring_session(

            student=current_student,

            session=candidate,

            expected_session=existing,

        )

def format_session_number(number: int) -> str:

    digits = "零一二三四五六七八九"

    if 1 <= number <= 9:
        return digits[number]

    if number == 10:
        return "十"

    if 11 <= number <= 19:
        return "十" + digits[number % 10]

    if 20 <= number <= 99:

        tens, units = divmod(number, 10)

        return (
            digits[tens]
            + "十"
            + (digits[units] if units else "")
        )

    return str(number)

def clean_feedback_text(content: str) -> str:

    content = " ".join(content.split())

    return content.strip(
        " \t\r\n，。；、：！？,.;:!?"
    )

# ==========================================
# Generate Company Feedback Draft
# ==========================================

def generate_feedback_recommendations(
    session: dict
) -> str:

    validate_tutoring_session(session)

    info = session["session_info"]

    session_number = info["session_number"]

    phase = info["phase"]

    summary = session["summary"]

    homework = session["homework"]

    assessment_summary = get_assessment_summary(
        session
    )

    paragraphs = []

    # ==========================================
    # 1. 辅导开场说明
    # ==========================================

    number_text = format_session_number(
        session_number
    )

    phase_openings = {
        1: "介绍了APS考试的流程、重点和复习方法",
        2: "针对学生的专业课程开展了复习指导",
        3: "开展了中文模拟面试及专业知识考查",
        4: "开展了外语模拟面试及专业知识表达训练",
    }

    opening = (
        f"第{number_text}次辅导，"
        f"{phase_openings[phase]}。"
    )

    # ==========================================
    # 2. 个性化学习反馈
    # ==========================================

    overall = clean_feedback_text(
        summary["overall_performance"]
    )

    strengths = clean_feedback_text(
        summary["strengths"]
    )

    weaknesses = clean_feedback_text(
        summary["weaknesses"]
    )

    suggestions = clean_feedback_text(
        summary["improvement_suggestions"]
    )

    feedback_parts = []

    if overall:
        feedback_parts.append(overall)

    if strengths:
        feedback_parts.append(strengths)

    if weaknesses:

        if feedback_parts:

            if not weaknesses.startswith(
                ("但", "不过", "然而", "仍", "目前")
            ):
                weaknesses = "但" + weaknesses

        feedback_parts.append(weaknesses)

    feedback_text = ""

    if feedback_parts:

        feedback_text = (
            "，".join(feedback_parts) + "。"
        )

    if suggestions:

        feedback_text += suggestions + "。"

    paragraphs.append(
        opening + feedback_text
    )

    # ==========================================
    # 3. 课程抽查情况
    # ==========================================

    assessed_courses = assessment_summary[
        "latest_course_assessments"
    ]

    course_names = list(dict.fromkeys(
        record["course_name"]
        for record in assessed_courses
    ))

    if course_names:

        paragraphs.append(
            "辅导中对学生准备的课程进行了抽查："
            + "、".join(course_names)
            + "。"
        )

    # ==========================================
    # 4. 需要优化的课程
    # ==========================================

    attention_courses = assessment_summary[
        "courses_requiring_attention"
    ]

    attention_course_names = list(dict.fromkeys(
        record["course_name"]
        for record in attention_courses
    ))

    if attention_course_names:

        paragraphs.append(
            "以下课程抽查未通过，需要进行优化："
            + "、".join(attention_course_names)
            + "。"
        )

    # ==========================================
    # 5. 课后作业
    # ==========================================

    tasks = homework["tasks"]

    task_contents = [
        clean_feedback_text(task["content"])
        for task in tasks
    ]

    task_contents = [
        content
        for content in task_contents
        if content
    ]

    if task_contents:

        task_items = [
            f"{index}.{content}"
            for index, content in enumerate(
                task_contents,
                start=1,
            )
        ]

        paragraphs.append(
            "作业：" + "；".join(task_items) + "。"
        )

    return "\n\n".join(paragraphs)


# ==========================================
# Generate Recommendations from Summary
# ==========================================

def generate_recommendations_from_summary(
    session: dict,
    summary: dict,
) -> str:

    validate_tutoring_session(session)

    if not isinstance(summary, dict):

        raise ValueError(
            "Summary must be a dictionary."
        )

    if set(summary) != set(SUMMARY_FIELDS):

        raise ValueError(
            "Invalid summary fields."
        )

    candidate = deepcopy(session)

    candidate["summary"] = {

        field: normalize_summary_text(

            summary[field],

            field,

        )

        for field in SUMMARY_FIELDS

    }

    return generate_feedback_recommendations(
        candidate
    )


# ==========================================
# Save Confirmed Feedback Recommendations
# ==========================================

def save_feedback_recommendations(
    student: dict,
    session_number: int,
    expected_session: dict,
    recommendations: str
) -> dict:

    recommendations = normalize_summary_text(

        recommendations,

        "recommendations",

        required=True,

    )

    with TUTORING_LOCK:

        current_student, existing = (
            load_active_summary_session(

                student=student,

                session_number=session_number,

                expected_session=expected_session,

            )
        )

        candidate = deepcopy(existing)

        candidate["feedback"][
            "recommendations"
        ] = recommendations

        return save_active_tutoring_session(

            student=current_student,

            session=candidate,

            expected_session=existing,

        )


# ==========================================
# Save Session Summary and Recommendations
# ==========================================

def save_session_summary(
    student: dict,
    session_number: int,
    expected_session: dict,
    summary: dict,
    recommendations: str,
) -> dict:

    if not isinstance(summary, dict):

        raise ValueError(
            "Summary must be a dictionary."
        )

    if set(summary) != set(SUMMARY_FIELDS):

        raise ValueError(
            "Invalid summary fields."
        )

    normalized_summary = {

        field: normalize_summary_text(

            summary[field],

            field,

        )

        for field in SUMMARY_FIELDS

    }

    recommendations = normalize_summary_text(

        recommendations,

        "recommendations",

    )

    with TUTORING_LOCK:

        current_student, existing = (
            load_active_summary_session(

                student=student,

                session_number=session_number,

                expected_session=expected_session,

            )
        )

        candidate = deepcopy(existing)

        # Update the student learning summary.

        candidate["summary"] = (
            normalized_summary
        )

        # Update company feedback recommendations.

        candidate["feedback"][
            "recommendations"
        ] = recommendations

        # Validate the complete session.

        validate_tutoring_session(
            candidate
        )

        # Avoid unnecessary disk writes.

        if candidate == existing:

            return existing

        # Save all summary information together.

        return save_active_tutoring_session(

            student=current_student,

            session=candidate,

            expected_session=existing,

        )


# ==========================================
# Get Summary Readiness
# ==========================================

def get_summary_readiness(
    student: dict,
    session: dict
) -> dict:

    validate_tutoring_session(session)

    if student["student_id"] != session["student_id"]:

        raise ValueError(
            "Session student ID does not match."
        )

    errors = []

    warnings = []

    completed_fields = []

    missing_fields = []

    for field in SUMMARY_FIELDS:

        if session["summary"][field].strip():

            completed_fields.append(field)

        else:

            missing_fields.append(field)

    if not session["feedback"][
        "recommendations"
    ].strip():

        errors.append(
            "Feedback recommendations "
            "have not been saved."
        )

    if missing_fields:

        warnings.append(
            "Some session summary fields are empty."
        )

    homework_statistics = (
        get_homework_review_statistics(

            student=student,

            session=session,

        )
    )

    if homework_statistics["unreviewed_count"] > 0:

        warnings.append(
            "Some previous homework tasks "
            "have not been reviewed."
        )

    if not session["homework"]["tasks"]:

        warnings.append(
            "No new homework tasks have been assigned."
        )

    return {

        "is_ready": not errors,

        "errors": errors,

        "warnings": warnings,

        "completed_summary_fields": (
            completed_fields
        ),

        "missing_summary_fields": (
            missing_fields
        ),

        "homework_review_statistics": (
            homework_statistics
        ),

        "recommendations_confirmed": bool(

            session["feedback"][
                "recommendations"
            ].strip()

        ),

    }


# ==========================================
# Get Teacher Summary Context
# ==========================================

def get_summary_context(
    student: dict,
    session: dict
) -> dict:

    validate_tutoring_session(session)

    if student["student_id"] != session["student_id"]:

        raise ValueError(
            "Session student ID does not match."
        )

    session_info = session[
        "session_info"
    ]

    session_number = session_info[
        "session_number"
    ]

    phase = session_info["phase"]

    return {

        "session_id": session["session_id"],

        "session_number": session_number,

        "phase": phase,

        "phase_name": get_phase_name(phase),

        "title": (

            f"{student['name']}"

            f"第{session_number}次APS专业辅导"

        ),

        "session_status": session_info[
            "status"
        ],

        "assessment_summary": (
            get_assessment_summary(session)
        ),

        "assessment_history": (
            get_session_assessment_history(
                session
            )
        ),

        "previous_homework": (
            get_previous_homework(

                student=student,

                session=session,

            )
        ),

        "homework_review_statistics": (
            get_homework_review_statistics(

                student=student,

                session=session,

            )
        ),

        "summary": deepcopy(
            session["summary"]
        ),

        "homework": deepcopy(
            session["homework"]
        ),

        "feedback_recommendations": (
            session["feedback"][
                "recommendations"
            ]
        ),

        "generated_recommendations": (
            generate_feedback_recommendations(
                session
            )
        ),

        "readiness": (
            get_summary_readiness(

                student=student,

                session=session,

            )
        ),

    }