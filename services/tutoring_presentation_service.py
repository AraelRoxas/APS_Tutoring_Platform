
from copy import deepcopy

from models.tutoring_session import (
    get_phase_name,
    validate_tutoring_session,
)

from services.tutoring_session_service import (
    get_tutoring_session_title,
)

from services.preparation_progress_service import (
    get_preparation_statistics,
)

from models.teaching_material import (
    validate_teaching_material,
)

# ==========================================
# Constants
# ==========================================

TEACHER_MODE = "teacher"

PRESENTATION_MODE = "presentation"

TUTORING_DISPLAY_MODES = (
    TEACHER_MODE,
    PRESENTATION_MODE,
)


# ==========================================
# Public Field Definitions
# ==========================================

PUBLIC_STUDENT_FIELDS = (
    "name",
    "major",
)

PUBLIC_SESSION_FIELDS = (
    "session_number",
    "phase",
    "language",
    "status",
)

PUBLIC_COURSE_FIELDS = (
    "course_no",
    "course_name",
    "course_category",
    "preparation_status",
)

PUBLIC_KNOWLEDGE_FIELDS = (
    "topic",
    "topic_en",
    "knowledge_point",
    "knowledge_point_en",
    "preparation_status",
)

PUBLIC_STATISTICS_FIELDS = (
    "total",
    "status_set_count",
    "assessed_count",
    "prepared_count",
    "chinese_ready_count",
    "foreign_ready_count",
    "status_set_rate",
    "assessment_rate",
    "preparation_rate",
    "chinese_ready_rate",
    "foreign_ready_rate",
)

PUBLIC_STATUS_COUNT_FIELDS = (
    "unassessed",
    "not_prepared",
    "prepared",
    "needs_improvement",
    "prepared_cn",
    "prepared_foreign",
)

PUBLIC_SUMMARY_FIELDS = (
    "overall_performance",
    "strengths",
    "weaknesses",
    "improvement_suggestions",
)

PUBLIC_INTERACTIVE_COMPONENTS = (
    "student_overview",
    "transcript_overview",
    "preparation_progress",
    "course_mind_map",
    "course_assessment",
    "knowledge_assessment",
    "homework_review",
    "homework_summary",
)


# ==========================================
# Private Field Definitions
# ==========================================

PRIVATE_FIELDS = frozenset({

    "feedback",
    "assessment_metadata",
    "assessment_rules",

    "basic_knowledge",
    "language_expression",
    "knowledge_accuracy",
    "knowledge_analysis",
    "interaction",
    "attentiveness",
    "overall_score",
    "knowledge_score",

    "suggested_knowledge_score",
    "suggested_overall_score",
    "knowledge_override_reason",
    "overall_override_reason",

    "teacher_notes",
    "teaching_notes",
    "notes",
    "comment",
    "phase_comment",
    "latest_assessment",
    "manual_update",
    "progress_match_status",
    "review_required_courses",

    "course_assessments",
    "knowledge_assessments",
    "assessment_history",

    "recommendations",
    "feedback_recommendations",
    "generated_recommendations",

    "outputs",
    "feedback_excel",
    "summary_pdf",

    "folder_path",
    "file_path",
    "student_id",
    "student_code",
    "session_id",

})


# ==========================================
# Validate Display Mode
# ==========================================

def validate_display_mode(mode: str) -> str:

    if mode not in TUTORING_DISPLAY_MODES:

        raise ValueError(
            f"Invalid tutoring display mode: {mode}"
        )

    return mode


# ==========================================
# Check Presentation Mode
# ==========================================

def is_presentation_mode(mode: str) -> bool:

    validate_display_mode(mode)

    return mode == PRESENTATION_MODE


# ==========================================
# Project Public Fields
# ==========================================

def project_public_fields(
    source: dict,
    allowed_fields: tuple
) -> dict:

    if not isinstance(source, dict):

        raise ValueError(
            "Public data source must be a dictionary."
        )

    return {

        field: deepcopy(source[field])

        for field in allowed_fields

        if field in source

    }


# ==========================================
# Validate Public Data
# ==========================================

def validate_public_payload(
    payload,
    path: str = "root"
) -> bool:

    if isinstance(payload, dict):

        for key, value in payload.items():

            current_path = f"{path}.{key}"

            if key in PRIVATE_FIELDS:

                raise ValueError(
                    "Private field detected in "
                    f"public payload: {current_path}"
                )

            validate_public_payload(
                value,
                current_path,
            )

    elif isinstance(payload, list):

        for index, value in enumerate(payload):

            validate_public_payload(
                value,
                f"{path}[{index}]",
            )

    elif payload is not None:

        if type(payload) not in (
            str,
            int,
            float,
            bool,
        ):

            raise ValueError(
                "Unsupported public data type "
                f"at {path}."
            )

    return True


# ==========================================
# Validate Student Session Identity
# ==========================================

def validate_presentation_identity(
    student: dict,
    session: dict
) -> None:

    validate_tutoring_session(session)

    if student["student_id"] != session["student_id"]:

        raise ValueError(
            "Student and tutoring session "
            "identities do not match."
        )


# ==========================================
# Get Public Student Information
# ==========================================

def get_public_student_information(
    student: dict
) -> dict:

    result = project_public_fields(

        source=student,

        allowed_fields=PUBLIC_STUDENT_FIELDS,

    )

    validate_public_payload(result)

    return result


# ==========================================
# Get Public Session Information
# ==========================================

def get_public_session_information(
    student: dict,
    session: dict
) -> dict:

    validate_presentation_identity(
        student,
        session,
    )

    result = project_public_fields(

        source=session["session_info"],

        allowed_fields=PUBLIC_SESSION_FIELDS,

    )

    phase = session["session_info"]["phase"]

    result["phase_name"] = get_phase_name(
        phase
    )

    result["phase_name_en"] = get_phase_name(
        phase,
        language="en",
    )

    result["title"] = get_tutoring_session_title(

        student=student,

        session=session,

    )

    validate_public_payload(result)

    return result

# ==========================================
# Get Public Knowledge Point
# ==========================================

def get_public_knowledge_point(
    knowledge_point: dict
) -> dict:

    result = project_public_fields(

        source=knowledge_point,

        allowed_fields=PUBLIC_KNOWLEDGE_FIELDS,

    )

    validate_public_payload(result)

    return result


# ==========================================
# Get Public Course Progress
# ==========================================

def get_public_course_progress(
    course: dict
) -> dict:

    result = project_public_fields(

        source=course,

        allowed_fields=PUBLIC_COURSE_FIELDS,

    )

    result["knowledge_points"] = [

        get_public_knowledge_point(point)

        for point in course.get(
            "knowledge_points",
            [],
        )

    ]

    validate_public_payload(result)

    return result


# ==========================================
# Get Public Preparation Overview
# ==========================================

def get_public_preparation_overview(
    course_overview: list
) -> list:

    if not isinstance(course_overview, list):

        raise ValueError(
            "Course overview must be a list."
        )

    result = [

        get_public_course_progress(course)

        for course in course_overview

    ]

    validate_public_payload(result)

    return result


# ==========================================
# Project Public Status Statistics
# ==========================================

def project_public_status_statistics(
    statistics: dict,
) -> dict:

    result = project_public_fields(

        source=statistics,

        allowed_fields=PUBLIC_STATISTICS_FIELDS,

    )

    result["status_counts"] = (
        project_public_fields(

            source=statistics["status_counts"],

            allowed_fields=PUBLIC_STATUS_COUNT_FIELDS,

        )
    )

    validate_public_payload(
        result
    )

    return result


# ==========================================
# Get Public Preparation Statistics
# ==========================================


def get_public_preparation_statistics(
    course_overview: list
) -> dict:

    public_overview = (
        get_public_preparation_overview(
            course_overview
        )
    )

    statistics = get_preparation_statistics(
        course_overview
    )

    result = {

        "courses": (
            project_public_status_statistics(
                statistics["courses"]
            )
        ),

        "knowledge_points": (
            project_public_status_statistics(
                statistics["knowledge_points"]
            )
        ),

        "category_statistics": {},

        "courses_with_knowledge_points": sum(

            bool(course["knowledge_points"])

            for course in public_overview

        ),

    }

    for category, category_stats in (
        statistics["category_statistics"].items()
    ):

        result["category_statistics"][category] = {

            "courses": (
                project_public_status_statistics(
                    category_stats["courses"]
                )
            ),

            "knowledge_points": (
                project_public_status_statistics(
                    category_stats["knowledge_points"]
                )
            ),

        }

    validate_public_payload(
        result
    )

    return result



# ==========================================
# Get Public Transcript
# ==========================================

def get_public_transcript(
    student: dict,
    transcript: dict
) -> dict:

    if transcript["student_id"] != student["student_id"]:

        raise ValueError(
            "Transcript student ID does not match."
        )

    courses = []

    for course in transcript["courses"]:

        classification = course.get(
            "classification",
            {},
        )

        category = classification.get(
            "course_category",
            {},
        )

        if classification.get("status") != "classified":

            primary = "Unclassified"

            secondary = None

        else:

            primary = category.get("primary")

            secondary = category.get("secondary")

        courses.append({

            "course_no": course["course_no"],

            "course_name": course["course_name"],

            "grade": course.get("grade"),

            "category": primary,

            "subcategory": secondary,

        })

    result = {

        "course_count": len(courses),

        "courses": courses,

    }

    validate_public_payload(result)

    return result


# ==========================================
# Get Public Course Knowledge Map
# ==========================================


def get_public_course_mind_map(
    knowledge_base_course: dict
) -> dict:

    result = {

        "course_name": knowledge_base_course[
            "course_name"
        ],

        "course_name_en": (
            knowledge_base_course.get(
                "course_name_en"
            ) or ""
        ),

        "course_introduction": (
            knowledge_base_course.get(
                "course_introduction"
            ) or ""
        ),

        "knowledge_domains": deepcopy(
            knowledge_base_course.get(
                "knowledge_domains",
                [],
            )
        ),

        "course_tags": deepcopy(
            knowledge_base_course.get(
                "course_tags",
                [],
            )
        ),

        "mind_map": [],

    }

    for module in knowledge_base_course.get(
        "mind_map",
        [],
    ):

        public_module = {

            "topic": module["topic"],

            "topic_en": module["topic_en"],

            "children": [],

        }

        for point in module.get(
            "children",
            [],
        ):

            public_module["children"].append({

                "name": point["name"],

                "name_en": point["name_en"],

            })

        result["mind_map"].append(
            public_module
        )

    validate_public_payload(
        result
    )

    return result



# ==========================================
# Get Public Assessment Question
# ==========================================

def get_public_assessment_question(
    assessment_type: str,
    question: dict
) -> dict:

    if assessment_type == "course":

        result = project_public_fields(

            question,

            (
                "course_no",
                "course_name",
            ),

        )

    elif assessment_type == "knowledge":

        result = project_public_fields(

            question,

            (
                "course_no",
                "course_name",
                "topic",
                "topic_en",
                "knowledge_point",
                "knowledge_point_en",
            ),

        )

    else:

        raise ValueError(
            "Invalid assessment type."
        )

    result["assessment_type"] = (
        assessment_type
    )

    validate_public_payload(result)

    return result


# ==========================================
# Get Public Homework
# ==========================================

def get_public_homework(
    session: dict
) -> dict:

    validate_tutoring_session(session)

    homework = session["homework"]

    result = {

        "tasks": [

            {

                "task_id": task["task_id"],

                "content": task["content"],

            }

            for task in homework["tasks"]

        ],

        "precautions": homework["precautions"],

        "next_session_plan": (
            homework["next_session_plan"]
        ),

    }

    validate_public_payload(result)

    return result


# ==========================================
# Get Public Homework Review
# ==========================================

def get_public_homework_review(
    previous_homework: list
) -> list:

    result = [

        project_public_fields(

            task,

            (
                "source_session_number",
                "task_id",
                "content",
                "reviewed",
                "status",
            ),

        )

        for task in previous_homework

    ]

    validate_public_payload(result)

    return result


# ==========================================
# Get Public Session Summary
# ==========================================

def get_public_session_summary(
    session: dict,
    teacher_confirmed: bool = False
) -> dict:

    validate_tutoring_session(session)

    if type(teacher_confirmed) is not bool:

        raise ValueError(
            "Teacher confirmation must be boolean."
        )

    if not teacher_confirmed:

        return {}

    result = project_public_fields(

        source=session["summary"],

        allowed_fields=PUBLIC_SUMMARY_FIELDS,

    )

    validate_public_payload(result)

    return result


# ==========================================
# Validate Public Interactive Component
# ==========================================

def validate_public_interactive_component(
    component: str | None
) -> bool:

    if component is None:

        return True

    if component not in PUBLIC_INTERACTIVE_COMPONENTS:

        raise ValueError(
            "Interactive component is not "
            f"allowed in presentation mode: {component}"
        )

    return True


# ==========================================
# Get Public Slide Header
# ==========================================

def get_public_slide_header(
    slide: dict
) -> dict:

    result = project_public_fields(

        source=slide,

        allowed_fields=(

            "slide_id",

            "layout",

            "title",

            "title_en",

            "subtitle",

            "subtitle_en",

            "interactive_component",

        ),

    )

    validate_public_interactive_component(

        result.get("interactive_component")

    )

    validate_public_payload(result)

    return result



# ==========================================
# Public Teaching Content Fields
# ==========================================

PUBLIC_CONTENT_FIELDS = {
    "text": (
        "type",
        "text",
        "text_en",
    ),
    "bullet_list": (
        "type",
        "items",
    ),
    "cards": (
        "type",
        "items",
    ),
    "process": (
        "type",
        "items",
    ),
    "table": (
        "type",
        "headers",
        "rows",
        "caption",
        "caption_en",
    ),
    "image": (
        "type",
        "asset_path",
        "caption",
        "caption_en",
        "alt",
    ),
    "formula": (
        "type",
        "latex",
        "description",
        "description_en",
    ),
    "mind_map": (
        "type",
        "root",
        "root_en",
        "branches",
    ),
    "callout": (
        "type",
        "variant",
        "title",
        "title_en",
        "text",
        "text_en",
    ),
}


# ==========================================
# Get Public Teaching Content
# ==========================================

def get_public_teaching_content(
    content: dict,
) -> dict:

    content_type = content["type"]

    if content_type not in PUBLIC_CONTENT_FIELDS:

        raise ValueError(
            "Unsupported public teaching "
            "content type."
        )

    result = project_public_fields(

        source=content,

        allowed_fields=PUBLIC_CONTENT_FIELDS[
            content_type
        ],

    )

    if content_type == "bullet_list":

        result["items"] = [

            project_public_fields(
                item,
                (
                    "text",
                    "text_en",
                ),
            )

            for item in content["items"]

        ]

    elif content_type in (
        "cards",
        "process",
    ):

        result["items"] = [

            project_public_fields(
                item,
                (
                    "title",
                    "title_en",
                    "description",
                    "description_en",
                    "icon",
                    "asset_path",
                ),
            )

            for item in content["items"]

        ]

    elif content_type == "mind_map":

        result["branches"] = []

        for branch in content["branches"]:

            public_branch = (
                project_public_fields(
                    branch,
                    (
                        "topic",
                        "topic_en",
                    ),
                )
            )

            public_branch["children"] = [

                project_public_fields(
                    child,
                    (
                        "name",
                        "name_en",
                    ),
                )

                for child in branch["children"]

            ]

            result["branches"].append(
                public_branch
            )

    validate_public_payload(result)

    return result


# ==========================================
# Get Public Teaching Slide
# ==========================================

def get_public_teaching_slide(
    slide: dict,
) -> dict:

    result = get_public_slide_header(
        slide
    )

    result["content"] = [

        get_public_teaching_content(
            content
        )

        for content in slide["content"]

    ]

    validate_public_payload(result)

    return result


# ==========================================
# Get Public Teaching Material
# ==========================================
def get_public_teaching_material(
    material: dict,
) -> dict:

    validate_teaching_material(

        material,

        require_ready=True,

    )

    result = project_public_fields(

        source=material,

        allowed_fields=(

            "schema_version",

            "phase",

            "title",

            "title_en",

        ),

    )

    result["description"] = ""

    result["slides"] = [

        get_public_teaching_slide(
            slide
        )

        for slide in material["slides"]

    ]

    validate_public_payload(
        result
    )

    return result


# ==========================================
# Build Presentation Render Material
# ==========================================

def build_presentation_render_material(
    material: dict,
) -> dict:

    public_material = (
        get_public_teaching_material(
            material
        )
    )

    validate_public_payload(
        public_material
    )

    render_material = deepcopy(
        public_material
    )

    for slide in render_material["slides"]:

        # Required by the teaching material
        # schema. Never copy private notes.

        slide["teacher_notes"] = ""

    validate_teaching_material(

        render_material,

        require_ready=True,

    )

    return render_material

# ==========================================
# Get Student Presentation Context
# ==========================================

def get_student_presentation_context(
    student: dict,
    session: dict,
    transcript: dict | None = None,
    course_overview: list | None = None,
    current_slide: dict | None = None,
    assessment_type: str | None = None,
    current_question: dict | None = None,
    show_summary: bool = False,
    show_homework: bool = False
) -> dict:

    validate_presentation_identity(

        student=student,

        session=session,

    )

    if type(show_summary) is not bool:

        raise ValueError(
            "show_summary must be boolean."
        )

    if type(show_homework) is not bool:

        raise ValueError(
            "show_homework must be boolean."
        )

    result = {

        "mode": PRESENTATION_MODE,

        "student": get_public_student_information(
            student
        ),

        "session": get_public_session_information(

            student=student,

            session=session,

        ),

        "current_slide": None,

        "transcript": None,

        "preparation_overview": [],

        "preparation_statistics": None,

        "current_question": None,

        "summary": {},

        "homework": None,

    }

    if transcript is not None:

        result["transcript"] = (
            get_public_transcript(

                student=student,

                transcript=transcript,

            )
        )

    if course_overview is not None:

        result["preparation_overview"] = (
            get_public_preparation_overview(
                course_overview
            )
        )

        result["preparation_statistics"] = (
            get_public_preparation_statistics(
                course_overview
            )
        )

    if current_slide is not None:

        result["current_slide"] = (
            get_public_slide_header(
                current_slide
            )
        )

    if current_question is not None:

        if assessment_type is None:

            raise ValueError(
                "Assessment type is required."
            )

        result["current_question"] = (
            get_public_assessment_question(

                assessment_type=assessment_type,

                question=current_question,

            )
        )

    if show_summary:

        result["summary"] = (
            get_public_session_summary(

                session=session,

                teacher_confirmed=True,

            )
        )

    if show_homework:

        result["homework"] = (
            get_public_homework(session)
        )

    validate_public_payload(result)

    return result


# ==========================================
# Get Student Report Context
# ==========================================

def get_student_report_context(
    student: dict,
    session: dict,
    course_overview: list | None = None,
    teacher_confirmed: bool = False
) -> dict:

    validate_presentation_identity(

        student=student,

        session=session,

    )

    if session["session_info"]["status"] != "completed":

        raise ValueError(
            "Only completed sessions can "
            "generate student reports."
        )

    if teacher_confirmed is not True:

        raise ValueError(
            "The teacher must confirm the "
            "student-facing report content."
        )

    result = {

        "student": get_public_student_information(
            student
        ),

        "session": get_public_session_information(

            student=student,

            session=session,

        ),

        "summary": get_public_session_summary(

            session=session,

            teacher_confirmed=True,

        ),

        "homework": get_public_homework(
            session
        ),

        "session_assessment_results": {

            "courses": [],

            "knowledge_points": [],

        },

        "preparation_overview": [],

        "preparation_statistics": None,

    }

    result["session"]["started_at"] = (
        session["session_info"]["started_at"]
    )

    result["session"]["ended_at"] = (
        session["session_info"]["ended_at"]
    )

    result["session"]["duration_minutes"] = (
        session["session_info"]["duration_minutes"]
    )

    result["session"]["phase_completed"] = (
        session["session_info"]["phase_completed"]
    )

    if course_overview is not None:

        result["preparation_overview"] = (
            get_public_preparation_overview(
                course_overview
            )
        )

        result["preparation_statistics"] = (
            get_public_preparation_statistics(
                course_overview
            )
        )

    # Use the latest assessment for each item
    # within this session, without exposing
    # internal scores or teacher comments.

    from services.tutoring_summary_service import (
        get_latest_session_assessments,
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

    result["session_assessment_results"]["courses"] = [

        project_public_fields(

            record,

            (
                "course_no",
                "course_name",
                "preparation_status",
                "assessment_language",
            ),

        )

        for record in latest_courses

    ]

    result["session_assessment_results"][
        "knowledge_points"
    ] = [

        project_public_fields(

            record,

            (
                "course_no",
                "course_name",
                "topic",
                "topic_en",
                "knowledge_point",
                "knowledge_point_en",
                "preparation_status",
                "assessment_language",
            ),

        )

        for record in latest_knowledge

    ]

    validate_public_payload(result)

    return result
