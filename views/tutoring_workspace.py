
import streamlit as st

from views.tutoring.workspace_header import (
    render_active_workspace_header,
)

from services.tutoring_presentation_service import (
    PRESENTATION_MODE,
)

from views.tutoring.presentation_view import (
    render_presentation_view,
)

from models.tutoring_session import (
    TUTORING_PHASES,
)

from repositories.preparation_repository import (
    load_preparation_progress,
)

from services.tutoring_session_service import (
    get_available_tutoring_students,
)

from services.tutoring_lifecycle_service import (
    get_tutoring_lifecycle_context,
)

from views.tutoring.workspace_state import (
    initialize_workspace_state,
    clear_workspace_state,
    is_workspace_active,
    get_workspace_context,
    start_or_resume_workspace,
    refresh_workspace_context,
    is_workspace_session_stale,
    pop_workspace_message,
    get_workspace_sync_error,
    get_workspace_mode,
    get_workspace_completion_result,
)

from views.tutoring.workspace_tabs import (
    render_workspace_tabs,
)

from views.tutoring.completion_view import (
    render_completion_result_view,
)

# ==========================================
# Constants
# ==========================================
LANGUAGE_LABELS = {
    "en": "英语",
    "de": "德语",
}


PHASE_STATUS_LABELS = {
    "completed": "已完成",
    "current": "当前阶段",
    "pending": "待开始",
}

# ==========================================
# Render Page Header
# ==========================================

def render_workspace_header() -> None:

    st.title("APS 辅导工作台")

    st.caption("APS Tutoring Workspace")

    st.divider()


# ==========================================
# Render Student Selector
# ==========================================

def render_student_selector(
    students: list
) -> dict | None:

    if not students:

        st.info(
            "当前没有处于辅导中的学生。"
        )

        return None

    student_map = {

        student["student_id"]: student

        for student in students

    }

    def format_student(student_id):

        student = student_map[student_id]

        name = student["name"]

        major = student.get(
            "major",
            "未记录",
        )

        code = student.get(
            "student_code"
        ) or ""

        label = f"{name} · {major}"

        if code:

            label += f" · {code}"

        return label

    selected_id = st.selectbox(

        label="选择辅导学生",

        options=list(student_map),

        format_func=format_student,

        index=None,

        placeholder="请选择学生",

        key="aps_tutoring_student_selector",

    )

    if selected_id is None:

        return None

    return student_map[selected_id]


# ==========================================
# Render Student Information
# ==========================================

def render_student_information(
    student: dict,
    lifecycle_context: dict
) -> None:

    statistics = lifecycle_context[
        "statistics"
    ]

    next_stage = lifecycle_context[
        "next_stage"
    ]

    with st.container(border=True):

        st.subheader(
            student["name"]
        )

        st.caption(
            f"{student.get('major', '未记录')} · "
            f"{student.get('student_code') or '无编号'}"
        )

        col1, col2, col3, col4 = st.columns(4)

        col1.metric(

            "已完成辅导",

            statistics["completed_sessions"],

        )

        col2.metric(

            "当前阶段",

            next_stage["next_phase_name"]
            or "全部完成",

        )

        col3.metric(

            "已完成阶段",

            f"{statistics['completed_phase_count']}"
            f"/{statistics['total_phases']}",

        )

        col4.metric(

            "阶段完成率",

            f"{statistics['phase_completion_rate']:.0f}%",

        )

        st.progress(

            statistics["phase_completion_rate"]
            / 100,

        )


# ==========================================
# Render Phase Progress
# ==========================================

def render_phase_progress(
    lifecycle_context: dict
) -> None:

    st.markdown("#### 教学阶段进度")

    phase_progress = lifecycle_context[
        "statistics"
    ]["phase_progress"]

    columns = st.columns(
        len(TUTORING_PHASES)
    )

    for column, phase in zip(
        columns,
        phase_progress,
    ):

        with column:

            with st.container(border=True):

                st.caption(
                    f"PHASE {phase['phase']:02d}"
                )

                st.markdown(
                    f"**{phase['name']}**"
                )

                st.caption(
                    phase["name_en"]
                )

                status = phase["status"]

                if status == "completed":

                    st.success("已完成")

                elif status == "current":

                    st.info("当前阶段")

                else:

                    st.caption("待开始")

                st.caption(

                    f"辅导次数："
                    f"{phase['completed_session_count']}",

                )


# ==========================================
# Render Target Language Selector
# ==========================================

def render_target_language(
    student: dict
) -> str:

    progress = load_preparation_progress(
        student
    )

    if progress is not None:

        target_language = progress[
            "target_language"
        ]

        st.caption(

            "目标考试语言："
            + LANGUAGE_LABELS.get(
                target_language,
                target_language,
            )

        )

        return target_language

    return st.radio(

        label="目标考试语言",

        options=["en", "de"],

        format_func=lambda value: (
            LANGUAGE_LABELS[value]
        ),

        horizontal=True,

        key=(
            "aps_target_language_"
            + student["student_id"]
        ),

    )


# ==========================================
# Open Tutoring Workspace
# ==========================================

def open_tutoring_workspace(
    student: dict,
    target_language: str
) -> None:

    start_or_resume_workspace(

        student=student,

        target_language=target_language,

    )

    st.rerun()

# ==========================================
# Render Tutoring Entry
# ==========================================

def render_tutoring_entry(
    student: dict,
    lifecycle_context: dict
) -> None:

    next_stage = lifecycle_context[
        "next_stage"
    ]

    if next_stage["all_phases_completed"]:

        st.success(
            "该学生已经完成全部四个辅导阶段。"
        )

        return

    if not lifecycle_context[
        "can_start_or_resume"
    ]:

        st.warning(
            "当前学生无法进入辅导工作台。"
        )

        return

    session_number = next_stage[
        "next_session_number"
    ]

    phase_name = next_stage[
        "next_phase_name"
    ]

    has_active_session = next_stage[
        "has_active_session"
    ]

    with st.container(border=True):

        st.subheader(

            f"{student['name']}"
            f"第{session_number}次APS专业辅导"

        )

        st.caption(
            f"当前教学阶段：{phase_name}"
        )

        if has_active_session:

            st.info(
                "检测到未结束的辅导记录，"
                "可以继续上次辅导。"
            )

            button_label = "继续辅导"

        else:

            if next_stage["action"] == "repeat":

                st.warning(
                    "上一辅导阶段尚未完成，"
                    "本次将继续该阶段。"
                )

            else:

                st.caption(
                    "当前没有未结束的辅导记录。"
                )

            button_label = "开始辅导"

        target_language = render_target_language(
            student
        )

        if st.button(

            button_label,

            type="primary",

            use_container_width=True,

            key="aps_enter_tutoring_workspace",

        ):

            try:

                open_tutoring_workspace(

                    student=student,

                    target_language=target_language,

                )

            except Exception as exc:

                st.error(
                    f"进入辅导工作台失败：{exc}"
                )


# ==========================================
# Render Active Workspace
# ==========================================

def render_active_workspace(
    context: dict
) -> None:

    render_active_workspace_header(
        context
    )

    render_workspace_tabs()


# ==========================================
# Main Workspace
# ==========================================



def render_tutoring_workspace() -> None:

    initialize_workspace_state()

    # ======================================
    # Tutoring Completion Result
    # ======================================

    completion_result = (
        get_workspace_completion_result()
    )

    if completion_result is not None:

        render_completion_result_view()

        return

    # ======================================
    # Student Presentation Mode
    # ======================================

    if (

        is_workspace_active()

        and get_workspace_mode() == PRESENTATION_MODE

    ):

        try:

            if is_workspace_session_stale():

                refresh_workspace_context()

            render_presentation_view()

        except Exception:

            st.error(
                "演示内容暂时无法加载。"
            )

            if st.button(

                "退出演示",

                key="aps_presentation_recovery_exit",

            ):

                clear_workspace_state()

                st.rerun()

        return

    # ======================================
    # Workspace Page Header
    # ======================================

    if not is_workspace_active():

        render_workspace_header()

    # ======================================
    # Active Teacher Workspace
    # ======================================

    if is_workspace_active():

        try:

            if is_workspace_session_stale():

                refresh_workspace_context()

                st.info(
                    "已同步最新的辅导记录。"
                )

            context = get_workspace_context()

        except Exception as exc:

            st.error(
                f"辅导状态加载失败：{exc}"
            )

            if st.button(

                "返回学生选择",

                key="aps_workspace_recovery_exit",

            ):

                clear_workspace_state()

                st.rerun()

            return

        message = pop_workspace_message()

        if message is not None:

            message_renderer = {

                "success": st.success,

                "info": st.info,

                "warning": st.warning,

                "error": st.error,

            }

            message_renderer[
                message["level"]
            ](
                message["message"]
            )

        sync_error = get_workspace_sync_error()

        if sync_error is not None:

            st.warning(

                "抽查记录已保存，"
                "但复习进度尚未完成同步。"

            )

        render_active_workspace(
            context
        )

        return

    # ======================================
    # Student Selection
    # ======================================

    try:

        students = (
            get_available_tutoring_students()
        )

    except Exception as exc:

        st.error(
            f"加载学生列表失败：{exc}"
        )

        return

    selected_student = render_student_selector(
        students
    )

    if selected_student is None:

        return

    # ======================================
    # Student Lifecycle Information
    # ======================================

    try:

        lifecycle_context = (
            get_tutoring_lifecycle_context(
                selected_student
            )
        )

        render_student_information(

            student=selected_student,

            lifecycle_context=lifecycle_context,

        )

        render_phase_progress(
            lifecycle_context
        )

        st.divider()

        render_tutoring_entry(

            student=selected_student,

            lifecycle_context=lifecycle_context,

        )

    except Exception as exc:

        st.error(
            f"加载辅导信息失败：{exc}"
        )




# ==========================================
# Page Entry
# ==========================================

render_tutoring_workspace()
