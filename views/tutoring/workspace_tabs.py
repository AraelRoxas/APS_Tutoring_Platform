
import streamlit as st

from views.tutoring.workspace_state import (
    WORKSPACE_TABS,
    get_workspace_tab,
    set_workspace_tab,
    get_current_session,
)


# ==========================================
# Constants
# ==========================================

TAB_LABELS = {
    "teaching": "教学课件",
    "transcript": "成绩单分析",
    "preparation": "复习进度",
    "assessment": "专业抽查",
    "scoring": "标准评分",
    "summary": "课堂总结",
}


# ==========================================
# Render Workspace Navigation
# ==========================================

def render_workspace_navigation() -> str:

    current_tab = get_workspace_tab()

    session = get_current_session()

    navigation_key = (
        "aps_workspace_navigation_"
        + session["session_id"]
    )

    if current_tab not in WORKSPACE_TABS:

        current_tab = "teaching"

        set_workspace_tab(current_tab)

    if navigation_key not in st.session_state:

        st.session_state[navigation_key] = current_tab

    selected_tab = st.radio(

        label="辅导功能区域",

        options=WORKSPACE_TABS,

        format_func=lambda tab: TAB_LABELS[tab],

        horizontal=True,

        label_visibility="collapsed",

        key=navigation_key,

    )

    if selected_tab != current_tab:

        set_workspace_tab(selected_tab)

    return selected_tab


# ==========================================
# Render Selected Workspace View
# ==========================================

def render_workspace_view(
    selected_tab: str
) -> None:

    if selected_tab == "teaching":

        from views.tutoring.teaching_view import (
            render_teaching_view,
        )

        render_teaching_view()

    elif selected_tab == "transcript":

        from views.tutoring.transcript_view import (
            render_transcript_view,
        )

        render_transcript_view()

    elif selected_tab == "preparation":

        from views.tutoring.preparation_view import (
            render_preparation_view,
        )

        render_preparation_view()

    elif selected_tab == "assessment":

        from views.tutoring.assessment_view import (
            render_assessment_view,
        )

        render_assessment_view()

    elif selected_tab == "scoring":

        from views.tutoring.scoring_view import (
            render_scoring_view,
        )

        render_scoring_view()

    elif selected_tab == "summary":

        from views.tutoring.summary_view import (
            render_summary_view,
        )

        render_summary_view()

    else:

        raise ValueError(
            f"Unsupported workspace tab: {selected_tab}"
        )


# ==========================================
# Render Workspace Tabs
# ==========================================

def render_workspace_tabs() -> None:

    selected_tab = render_workspace_navigation()

    st.divider()

    try:

        render_workspace_view(
            selected_tab
        )

    except Exception as exc:

        st.error(

            f"加载{TAB_LABELS[selected_tab]}失败：{exc}"

        )
