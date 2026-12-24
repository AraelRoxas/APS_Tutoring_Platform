
import streamlit as st

from services.tutoring_presentation_service import (
    PRESENTATION_MODE,
)

from models.tutoring_session import (
    TUTORING_PHASES,
)

from views.tutoring.workspace_state import (
    clear_workspace_state,
    refresh_workspace_context,
    is_workspace_session_stale,
    get_workspace_sync_error,
    set_workspace_message,
    set_workspace_mode,
)


# ==========================================
# Constants
# ==========================================

LANGUAGE_LABELS = {
    "zh": "中文",
    "en": "英语",
    "de": "德语",
}

# ==========================================
# Render Session Title
# ==========================================

def render_session_title(
    context: dict
) -> None:

    student = context["student"]

    progress = context[
        "preparation_progress"
    ]

    target_language = progress[
        "target_language"
    ]

    student_code = (
        student.get("student_code")
        or "无编号"
    )

    major = (
        student.get("major")
        or "未记录"
    )

    language_label = LANGUAGE_LABELS.get(
        target_language,
        target_language,
    )

    title_column, status_column = st.columns(
        [5, 1]
    )

    with title_column:

        st.caption(
            "APS TUTORING WORKSPACE"
        )

        st.header(
            context["session_title"]
        )

        st.caption(

            f"{major} · "
            f"{student_code} · "
            f"目标语言：{language_label}"

        )

    with status_column:

        st.success(
            "辅导进行中"
        )

# ==========================================
# Render Phase Progress
# ==========================================

def render_workspace_phase_progress(
    context: dict
) -> None:

    session = context["session"]

    progress = context["tutoring_progress"]

    current_phase = session["session_info"]["phase"]

    completed_phases = set(
        progress["completed_phases"]
    )

    columns = st.columns(
        len(TUTORING_PHASES),
        gap="small",
    )

    for column, (phase, phase_info) in zip(
        columns,
        sorted(TUTORING_PHASES.items()),
    ):

        if phase in completed_phases:

            background = "#1E3A8A"
            text_color = "#FFFFFF"
            border_color = "#1E3A8A"
            current_label = ""

        elif phase == current_phase:

            background = "#DBEAFE"
            text_color = "#1E3A8A"
            border_color = "#93C5FD"

            current_label = """
            <span style="
                position: absolute;
                top: 8px;
                right: 10px;
                font-size: 11px;
                font-weight: 600;
                color: #1E3A8A;
            ">
                当前阶段
            </span>
            """

        else:

            background = "#FFFFFF"
            text_color = "#64748B"
            border_color = "#E2E8F0"
            current_label = ""

        with column:

            st.html(
                f"""
                <div style="
                    position: relative;
                    background-color: {background};
                    color: {text_color};
                    border: 1px solid {border_color};
                    border-radius: 8px;
                    padding: 10px 12px;
                    min-height: 76px;
                    box-sizing: border-box;
                ">

                    {current_label}

                    <div style="
                        font-size: 11px;
                        font-weight: 500;
                        margin-bottom: 8px;
                    ">
                        PHASE {phase:02d}
                    </div>

                    <div style="
                        font-size: 15px;
                        font-weight: 600;
                        line-height: 1.4;
                    ">
                        {phase_info['name']} ·
                        {phase_info['name_en']}
                    </div>

                </div>
                """
            )


# ==========================================
# Render Save Status
# ==========================================

def render_workspace_save_status() -> None:

    sync_error = get_workspace_sync_error()

    try:

        if is_workspace_session_stale():

            st.warning(
                "辅导记录已更新，请刷新数据。"
            )

        elif sync_error is not None:

            st.warning(
                "Session 已保存，复习进度待同步。"
            )

        else:

            st.caption(
                "✓ 当前 Session 与保存记录一致"
            )

    except Exception:

        st.warning(
            "暂时无法确认辅导记录状态。"
        )


# ==========================================
# Refresh Workspace
# ==========================================

def handle_workspace_refresh() -> None:

    try:

        refresh_workspace_context()

        set_workspace_message(

            message="辅导数据已刷新。",

            level="success",

        )

        st.rerun()

    except Exception as exc:

        st.error(

            f"刷新辅导数据失败：{exc}"

        )


# ==========================================
# Render Workspace Controls
# ==========================================


def render_workspace_controls() -> None:

    status_col, refresh_col, presentation_col, exit_col = (
        st.columns([3, 1, 1, 1])
    )

    with status_col:

        render_workspace_save_status()

    with refresh_col:

        if st.button(

            "刷新数据",

            key="aps_workspace_header_refresh",

            use_container_width=True,

        ):

            handle_workspace_refresh()

    with presentation_col:

        if st.button(

            "学生演示",

            key="aps_workspace_header_presentation",

            use_container_width=True,

            help="切换至不包含教师内部评分的演示页面。",

        ):

            set_workspace_mode(
                PRESENTATION_MODE
            )

            st.rerun()

    with exit_col:

        if st.button(

            "返回列表",

            key="aps_workspace_header_exit",

            use_container_width=True,

            help="返回学生选择，不结束本次辅导。",

        ):

            clear_workspace_state()

            st.rerun()



# ==========================================
# Render Active Workspace Header
# ==========================================

def render_active_workspace_header(
    context: dict
) -> None:

    render_session_title(
        context
    )

    render_workspace_phase_progress(
        context
    )

    render_workspace_controls()

    st.divider()
