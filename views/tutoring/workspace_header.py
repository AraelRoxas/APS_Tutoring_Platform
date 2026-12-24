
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
# Format Elapsed Time
# ==========================================

def format_elapsed_time(
    elapsed_seconds: int
) -> str:

    hours, remainder = divmod(
        elapsed_seconds,
        3600,
    )

    minutes, seconds = divmod(
        remainder,
        60,
    )

    return (
        f"{hours:02d}:"
        f"{minutes:02d}:"
        f"{seconds:02d}"
    )


# ==========================================
# Render Session Timer
# ==========================================

@st.fragment(run_every="1s")
def render_session_timer(
    started_at: str,
    ended_at: str | None = None,
) -> None:

    elapsed_seconds = calculate_elapsed_seconds(
        started_at=started_at,
        ended_at=ended_at,
    )

    st.metric(

        label="本次辅导时长",

        value=format_elapsed_time(
            elapsed_seconds
        ),

    )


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
# Render Session Metrics
# ==========================================

def render_session_metrics(
    context: dict
) -> None:

    session = context["session"]

    info = session["session_info"]

    progress = context["tutoring_progress"]

    phase = info["phase"]

    phase_name = TUTORING_PHASES[
        phase
    ]["name"]

    completed_phase_count = progress[
        "completed_phase_count"
    ]

    total_phases = len(
        TUTORING_PHASES
    )

    completion_rate = (
        completed_phase_count
        / total_phases
        * 100
    )

    col1, col2, col3 = st.columns(3)

    with col1:

        st.metric(

            label="当前阶段",

            value=phase_name,

        )

        st.caption(

            TUTORING_PHASES[
                phase
            ]["name_en"]

        )

    with col2:

        st.metric(

            label="辅导次数",

            value=f"{info['session_number']:02d}",

        )

        st.caption("Session No.")

    with col3:

        st.metric(

            label="阶段完成率",

            value=f"{completion_rate:.0f}%",

        )

        st.caption(

            f"{completed_phase_count}"
            f" / {total_phases} 阶段"

        )

# ==========================================
# Render Phase Progress
# ==========================================

def render_workspace_phase_progress(
    context: dict
) -> None:

    session = context["session"]

    progress = context[
        "tutoring_progress"
    ]

    current_phase = session[
        "session_info"
    ]["phase"]

    completed_phases = set(
        progress["completed_phases"]
    )

    columns = st.columns(
        len(TUTORING_PHASES)
    )

    for column, (phase, phase_info) in zip(

        columns,

        sorted(TUTORING_PHASES.items()),

    ):

        with column:

            with st.container(border=True):

                st.caption(
                    f"PHASE {phase:02d}"
                )

                st.markdown(

                    f"**{phase_info['name']}**"

                )

                st.caption(
                    phase_info["name_en"]
                )

                if phase in completed_phases:

                    st.progress(1.0)

                    st.success("已完成")

                elif phase == current_phase:

                    st.info("进行中")

                else:

                    st.progress(0.0)

                    st.caption("待开始")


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

    with st.container(border=True):

        render_session_metrics(
            context
        )

        st.divider()

        render_workspace_phase_progress(
            context
        )

    render_workspace_controls()

    st.divider()
