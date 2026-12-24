
from copy import deepcopy

import streamlit as st

from models.tutoring_session import (
    validate_tutoring_session,
)

from repositories.tutoring_repository import (
    load_tutoring_session,
)

from services.tutoring_session_service import (
    validate_tutoring_student,
    resume_tutoring_session,
    get_tutoring_session_title,
    get_tutoring_progress,
)

from services.tutoring_lifecycle_service import (
    enter_tutoring_workspace,
)

from services.teaching_material_service import (
    get_source_teaching_material,
    resolve_source_slide_id,
)

from services.tutoring_presentation_service import (
    TEACHER_MODE,
    validate_display_mode,
)

from repositories.preparation_repository import (
    load_preparation_progress,
)

from repositories.tutoring_assessment_rule_repository import (
    get_session_assessment_rules,
)


# ==========================================
# Constants
# ==========================================

WORKSPACE_CONTEXT_KEY = "aps_tutoring_context"

WORKSPACE_STUDENT_KEY = "aps_tutoring_student"

WORKSPACE_ACTIVE_KEY = "aps_tutoring_active"

WORKSPACE_MODE_KEY = "aps_tutoring_mode"

WORKSPACE_TAB_KEY = "aps_tutoring_tab"

WORKSPACE_QUESTION_KEY = "aps_tutoring_question"

WORKSPACE_MESSAGE_KEY = "aps_tutoring_message"

WORKSPACE_SYNC_ERROR_KEY = "aps_tutoring_sync_error"

WORKSPACE_TEACHING_SLIDE_KEY = "aps_teaching_current_slide"

WORKSPACE_COMPLETION_KEY = "aps_tutoring_completion"


WORKSPACE_TABS = (

    "teaching",

    "transcript",

    "preparation",

    "assessment",

    "scoring",

    "summary",

)


# ==========================================
# Initialize Workspace State
# ==========================================

def initialize_workspace_state() -> None:

    defaults = {

        WORKSPACE_CONTEXT_KEY: None,

        WORKSPACE_STUDENT_KEY: None,

        WORKSPACE_ACTIVE_KEY: False,

        WORKSPACE_MODE_KEY: TEACHER_MODE,

        WORKSPACE_TAB_KEY: "teaching",

        WORKSPACE_QUESTION_KEY: None,

        WORKSPACE_MESSAGE_KEY: None,

        WORKSPACE_SYNC_ERROR_KEY: None,

        WORKSPACE_TEACHING_SLIDE_KEY: None,

        WORKSPACE_COMPLETION_KEY: None,

    }

    for key, value in defaults.items():

        if key not in st.session_state:

            st.session_state[key] = deepcopy(
                value
            )

# ==========================================
# Clear Workspace State
# ==========================================

def clear_workspace_state() -> None:

    st.session_state[WORKSPACE_CONTEXT_KEY] = None

    st.session_state[WORKSPACE_STUDENT_KEY] = None

    st.session_state[WORKSPACE_ACTIVE_KEY] = False

    st.session_state[WORKSPACE_MODE_KEY] = TEACHER_MODE

    st.session_state[WORKSPACE_TAB_KEY] = "teaching"

    st.session_state[WORKSPACE_QUESTION_KEY] = None

    st.session_state[WORKSPACE_MESSAGE_KEY] = None

    st.session_state[WORKSPACE_SYNC_ERROR_KEY] = None

    st.session_state[WORKSPACE_TEACHING_SLIDE_KEY] = None

    st.session_state[WORKSPACE_COMPLETION_KEY] = None


# ==========================================
# Check Workspace Status
# ==========================================

def is_workspace_active() -> bool:

    initialize_workspace_state()

    return (

        st.session_state[WORKSPACE_ACTIVE_KEY]

        and st.session_state[
            WORKSPACE_CONTEXT_KEY
        ] is not None

    )


# ==========================================
# Validate Workspace Context
# ==========================================

def validate_workspace_context(
    context: dict
) -> None:

    required_fields = (

        "student",

        "session",

        "session_title",

        "assessment_rules",

        "preparation_progress",

        "tutoring_progress",

    )

    if not isinstance(context, dict):

        raise ValueError(
            "Workspace context must be a dictionary."
        )

    for field in required_fields:

        if field not in context:

            raise ValueError(
                f"Missing workspace field: {field}"
            )

    student = context["student"]

    session = context["session"]

    validate_tutoring_session(session)

    if student["student_id"] != session["student_id"]:

        raise ValueError(
            "Workspace student and session mismatch."
        )

    if session["session_info"]["status"] != "in_progress":

        raise ValueError(
            "Workspace requires an active session."
        )

    progress = context["preparation_progress"]

    if progress is None:

        raise ValueError(
            "Preparation progress is missing."
        )

    if progress["student_id"] != student["student_id"]:

        raise ValueError(
            "Preparation progress student mismatch."
        )


# ==========================================
# Set Workspace Context
# ==========================================

def set_workspace_context(
    context: dict
) -> None:

    initialize_workspace_state()

    validate_workspace_context(context)

    previous_context = st.session_state[
        WORKSPACE_CONTEXT_KEY
    ]

    new_context = deepcopy(context)

    # Remove legacy teaching material
    # from the workspace context.

    new_context.pop(
        "teaching_material",
        None,
    )

    # Reset slide state when the workspace
    # switches to another student or session.

    if previous_context is not None:

        previous_session = previous_context[
            "session"
        ]

        new_session = new_context[
            "session"
        ]

        previous_identity = (

            previous_session["student_id"],

            previous_session["session_id"],

            previous_session[
                "session_info"
            ]["phase"],

        )

        new_identity = (

            new_session["student_id"],

            new_session["session_id"],

            new_session[
                "session_info"
            ]["phase"],

        )

        if previous_identity != new_identity:

            clear_teaching_slide_state()

    else:

        clear_teaching_slide_state()

    st.session_state[
        WORKSPACE_CONTEXT_KEY
    ] = new_context

    st.session_state[
        WORKSPACE_STUDENT_KEY
    ] = new_context["student"]["student_id"]

    st.session_state[
        WORKSPACE_ACTIVE_KEY
    ] = True


# ==========================================
# Get Workspace Context
# ==========================================

def get_workspace_context() -> dict:

    if not is_workspace_active():

        raise ValueError(
            "No active tutoring workspace."
        )

    return deepcopy(

        st.session_state[
            WORKSPACE_CONTEXT_KEY
        ]

    )


# ==========================================
# Get Current Student
# ==========================================

def get_current_student() -> dict:

    return get_workspace_context()[
        "student"
    ]


# ==========================================
# Get Current Session
# ==========================================

def get_current_session() -> dict:

    return get_workspace_context()[
        "session"
    ]


# ==========================================
# Get Current Session Number
# ==========================================

def get_current_session_number() -> int:

    session = get_current_session()

    return session[
        "session_info"
    ]["session_number"]


# ==========================================
# Get Current Preparation Progress
# ==========================================

def get_current_preparation_progress() -> dict:

    return get_workspace_context()[
        "preparation_progress"
    ]


# ==========================================
# Get Current Teaching Material
# ==========================================

def get_current_teaching_material() -> dict | None:

    # Compatibility interface.
    # Teaching materials are now loaded
    # directly from source files.

    return get_current_source_teaching_material()


# ==========================================
# Get Current Assessment Rules
# ==========================================

def get_current_assessment_rules() -> dict:

    return get_workspace_context()[
        "assessment_rules"
    ]


# ==========================================
# Build Workspace Context
# ==========================================

def build_workspace_context(
    student: dict,
    session: dict
) -> dict:

    student = validate_tutoring_student(
        student
    )

    validate_tutoring_session(session)

    if student["student_id"] != session["student_id"]:

        raise ValueError(
            "Student and session mismatch."
        )

    context = {

        "student": student,

        "session": session,

        "session_title": get_tutoring_session_title(
            student,
            session,
        ),

        "assessment_rules": (
            get_session_assessment_rules(
                session
            )
        ),

        "preparation_progress": (
            load_preparation_progress(
                student
            )
        ),

        "tutoring_progress": (
            get_tutoring_progress(
                student
            )
        ),

    }

    validate_workspace_context(context)

    return context


# ==========================================
# Start or Resume Workspace
# ==========================================

def start_or_resume_workspace(
    student: dict,
    target_language: str = "en",
) -> dict:

    context = enter_tutoring_workspace(

        student=student,

        target_language=target_language,

    )

    validate_workspace_context(context)

    clear_workspace_state()

    set_workspace_context(context)

    return get_workspace_context()


# ==========================================
# Refresh Workspace Context
# ==========================================

def refresh_workspace_context() -> dict:

    current_context = get_workspace_context()

    student = current_context["student"]

    current_session = current_context["session"]

    student = validate_tutoring_student(
        student
    )

    session_number = current_session[
        "session_info"
    ]["session_number"]

    persisted_session = load_tutoring_session(

        student=student,

        session_number=session_number,

    )

    if persisted_session is None:

        raise ValueError(
            "Current tutoring session no longer exists."
        )

    if (
        persisted_session["session_id"]
        != current_session["session_id"]
    ):

        raise ValueError(
            "Persisted session identity has changed."
        )

    if (
        persisted_session["session_info"]["status"]
        != "in_progress"
    ):

        raise ValueError(
            "Current tutoring session is no longer active."
        )

    context = build_workspace_context(

        student=student,

        session=persisted_session,

    )

    set_workspace_context(context)

    return get_workspace_context()


# ==========================================
# Recover Workspace
# ==========================================

def recover_workspace(
    student: dict
) -> dict:

    student = validate_tutoring_student(
        student
    )

    session = resume_tutoring_session(
        student
    )

    context = build_workspace_context(

        student=student,

        session=session,

    )

    clear_workspace_state()

    set_workspace_context(context)

    return get_workspace_context()


# ==========================================
# Check Stale Session
# ==========================================

def is_workspace_session_stale() -> bool:

    context = get_workspace_context()

    student = context["student"]

    session = context["session"]

    persisted_session = load_tutoring_session(

        student=student,

        session_number=session[
            "session_info"
        ]["session_number"],

    )

    return persisted_session != session


# ==========================================
# Apply Saved Session
# ==========================================

def apply_saved_session(
    saved_session: dict
) -> dict:

    validate_tutoring_session(
        saved_session
    )

    context = get_workspace_context()

    student = context["student"]

    current_session = context["session"]

    if (
        saved_session["session_id"]
        != current_session["session_id"]
    ):

        raise ValueError(
            "Cannot replace workspace with another session."
        )

    if (
        saved_session["student_id"]
        != student["student_id"]
    ):

        raise ValueError(
            "Saved session student mismatch."
        )

    persisted_session = load_tutoring_session(

        student=student,

        session_number=saved_session[
            "session_info"
        ]["session_number"],

    )

    if persisted_session != saved_session:

        raise ValueError(
            "Saved session is not the latest "
            "persisted version. Refresh the workspace."
        )

    new_context = build_workspace_context(

        student=student,

        session=persisted_session,

    )

    set_workspace_context(
        new_context
    )

    return get_workspace_context()


# ==========================================
# Apply Assessment Result
# ==========================================

def apply_assessment_result(
    result: dict
) -> dict:

    if result.get("assessment_saved") is not True:

        raise ValueError(
            "Assessment was not saved successfully."
        )

    context = apply_saved_session(
        result["session"]
    )

    if result.get("progress_synced") is True:

        set_workspace_sync_error(None)

    else:

        set_workspace_sync_error(

            str(
                result.get("sync_error")
                or "Preparation progress sync failed."
            )

        )

    return context


# ==========================================
# Workspace Display Mode
# ==========================================

def set_workspace_mode(
    mode: str
) -> None:

    initialize_workspace_state()

    validate_display_mode(mode)

    st.session_state[
        WORKSPACE_MODE_KEY
    ] = mode


def get_workspace_mode() -> str:

    initialize_workspace_state()

    return st.session_state[
        WORKSPACE_MODE_KEY
    ]


# ==========================================
# Workspace Tab
# ==========================================

def set_workspace_tab(
    tab: str
) -> None:

    initialize_workspace_state()

    if tab not in WORKSPACE_TABS:

        raise ValueError(
            f"Invalid workspace tab: {tab}"
        )

    st.session_state[
        WORKSPACE_TAB_KEY
    ] = tab


def get_workspace_tab() -> str:

    initialize_workspace_state()

    return st.session_state[
        WORKSPACE_TAB_KEY
    ]


# ==========================================
# Current Assessment Question
# ==========================================

def set_current_question(
    question: dict | None
) -> None:

    initialize_workspace_state()

    if question is not None:

        if not isinstance(question, dict):

            raise ValueError(
                "Question must be a dictionary."
            )

    st.session_state[
        WORKSPACE_QUESTION_KEY
    ] = deepcopy(question)


def get_current_question() -> dict | None:

    initialize_workspace_state()

    return deepcopy(

        st.session_state[
            WORKSPACE_QUESTION_KEY
        ]

    )


def clear_current_question() -> None:

    set_current_question(None)


# ==========================================
# Workspace Message
# ==========================================

def set_workspace_message(
    message: str,
    level: str = "success"
) -> None:

    initialize_workspace_state()

    if level not in (

        "success",

        "info",

        "warning",

        "error",

    ):

        raise ValueError(
            f"Invalid message level: {level}"
        )

    st.session_state[
        WORKSPACE_MESSAGE_KEY
    ] = {

        "message": message,

        "level": level,

    }


def pop_workspace_message() -> dict | None:

    initialize_workspace_state()

    message = st.session_state[
        WORKSPACE_MESSAGE_KEY
    ]

    st.session_state[
        WORKSPACE_MESSAGE_KEY
    ] = None

    return message


# ==========================================
# Preparation Sync Error
# ==========================================

def set_workspace_sync_error(
    error: str | None
) -> None:

    initialize_workspace_state()

    st.session_state[
        WORKSPACE_SYNC_ERROR_KEY
    ] = error


def get_workspace_sync_error() -> str | None:

    initialize_workspace_state()

    return st.session_state[
        WORKSPACE_SYNC_ERROR_KEY
    ]

# ==========================================
# Current Source Teaching Material
# ==========================================

def get_current_source_teaching_material() -> dict | None:

    session = get_current_session()

    phase = session[
        "session_info"
    ]["phase"]

    return get_source_teaching_material(
        phase=phase
    )


# ==========================================
# Current Teaching Slide State
# ==========================================

def get_current_teaching_slide_id() -> str | None:

    initialize_workspace_state()

    return st.session_state[
        WORKSPACE_TEACHING_SLIDE_KEY
    ]


def set_current_teaching_slide_id(
    slide_id: str | None
) -> None:

    initialize_workspace_state()

    if slide_id is not None:

        if not isinstance(slide_id, str):

            raise ValueError(
                "Slide ID must be a string."
            )

        if not slide_id.strip():

            raise ValueError(
                "Slide ID cannot be empty."
            )

    st.session_state[
        WORKSPACE_TEACHING_SLIDE_KEY
    ] = slide_id


# ==========================================
# Initialize Teaching Slide State
# ==========================================

def initialize_teaching_slide_state(
    material: dict
) -> str:

    current_slide_id = (
        get_current_teaching_slide_id()
    )

    resolved_slide_id = resolve_source_slide_id(

        material=material,

        slide_id=current_slide_id,

    )

    set_current_teaching_slide_id(
        resolved_slide_id
    )

    return resolved_slide_id


# ==========================================
# Clear Teaching Slide State
# ==========================================

def clear_teaching_slide_state() -> None:

    set_current_teaching_slide_id(None)


# ==========================================
# Tutoring Completion Result
# ==========================================

def set_workspace_completion_result(
    result: dict
) -> None:

    clear_workspace_state()

    st.session_state[
        WORKSPACE_COMPLETION_KEY
    ] = deepcopy(result)


def get_workspace_completion_result() -> dict | None:

    initialize_workspace_state()

    return deepcopy(
        st.session_state[
            WORKSPACE_COMPLETION_KEY
        ]
    )


def clear_workspace_completion_result() -> None:

    initialize_workspace_state()

    st.session_state[
        WORKSPACE_COMPLETION_KEY
    ] = None
