
import streamlit as st

from services.tutoring_presentation_service import (
    TEACHER_MODE,
    build_presentation_render_material,
)

from views.tutoring.workspace_state import (
    get_current_student,
    get_current_session,
    get_current_source_teaching_material,
    initialize_teaching_slide_state,
    set_workspace_mode,
)

from views.tutoring.teaching.slide_renderer import (
    render_teaching_slide,
)

from views.tutoring.teaching.navigation import (
    render_presentation_navigation
    as render_slide_presentation_navigation,
    render_missing_teaching_material,
)

from views.tutoring.teaching.teaching_theme import (
    apply_teaching_theme,
)


# ==========================================
# 1. Constants
# ==========================================

PRESENTATION_SECTIONS = {
    "teaching": "教学课件",
    "transcript": "成绩单分析",
    "preparation": "复习进度",
    "assessment": "专业抽查",
    "scoring": "标准评分",
    "summary": "课堂总结",
}


# ==========================================
# 2. Return to Teacher Mode
# ==========================================

def return_to_teacher_mode() -> None:

    set_workspace_mode(
        TEACHER_MODE
    )

    st.rerun()


# ==========================================
# 3. Render Presentation Navigation
# ==========================================

def render_presentation_navigation() -> str:

    student = get_current_student()

    session = get_current_session()

    navigation_key = (
        "aps_presentation_navigation_"
        f"{student['student_id']}_"
        f"{session['session_id']}"
    )

    return st.radio(
        label="演示内容",
        options=list(PRESENTATION_SECTIONS),
        format_func=lambda section: (
            PRESENTATION_SECTIONS[section]
        ),
        horizontal=True,
        label_visibility="collapsed",
        key=navigation_key,
    )


# ==========================================
# 4. Render Presentation Header
# ==========================================

def render_presentation_header(
    context: dict,
) -> str:

    session = context["session"]

    with st.container(
        key="aps_presentation_header"
    ):

        title_col, exit_col = st.columns(
            [6, 1],
            gap="small",
        )

        with title_col:

            st.caption(
                f'{session["title"]} · '
                f'{session["phase_name"]}'
            )

            section = (
                render_presentation_navigation()
            )

        with exit_col:

            if st.button(
                "返回教师模式",
                key="aps_exit_presentation",
                use_container_width=True,
            ):

                return_to_teacher_mode()

    return section


# ==========================================
# 5. Render Teaching Presentation
# ==========================================

def render_teaching_presentation() -> None:

    session = get_current_session()

    material = (
        get_current_source_teaching_material()
    )

    if material is None:

        render_missing_teaching_material(
            session=session,
            presentation=True,
        )

        return

    current_slide_id = (
        initialize_teaching_slide_state(
            material
        )
    )

    public_material = (
        build_presentation_render_material(
            material
        )
    )

    with st.container(
        key="aps_presentation_stage"
    ):

        render_teaching_slide(
            material=public_material,
            slide_id=current_slide_id,
            presentation=True,
        )

        render_slide_presentation_navigation(
            material=public_material,
        )


# ==========================================
# 6. Render Transcript Presentation
# ==========================================

def render_transcript_presentation() -> None:

    from views.tutoring.transcript_view import (
        render_transcript_view,
    )

    render_transcript_view(
        presentation=True
    )


# ==========================================
# 7. Render Preparation Presentation
# ==========================================

def render_preparation_presentation() -> None:

    from views.tutoring.preparation_view import (
        render_preparation_view,
    )

    render_preparation_view()


# ==========================================
# 8. Render Assessment Presentation
# ==========================================

def render_assessment_presentation() -> None:

    from views.tutoring.assessment_view import (
        render_assessment_view,
    )

    render_assessment_view()


# ==========================================
# 9. Render Scoring Presentation
# ==========================================

def render_scoring_presentation() -> None:

    from views.tutoring.scoring_view import (
        render_scoring_view,
    )

    render_scoring_view()


# ==========================================
# 10. Render Summary Presentation
# ==========================================

def render_summary_presentation() -> None:

    from views.tutoring.summary_view import (
        render_summary_view,
    )

    render_summary_view()


# ==========================================
# 11. Render Presentation Content
# ==========================================

def render_presentation_content(
    section: str,
) -> None:

    renderers = {
        "teaching": render_teaching_presentation,
        "transcript": render_transcript_presentation,
        "preparation": render_preparation_presentation,
        "assessment": render_assessment_presentation,
        "scoring": render_scoring_presentation,
        "summary": render_summary_presentation,
    }

    renderer = renderers.get(
        section
    )

    if renderer is None:

        raise ValueError(
            "Invalid presentation section."
        )

    renderer()



# ==========================================
# 12. Main Presentation View
# ==========================================

def render_presentation_view() -> None:

    section = None

    try:

        apply_teaching_theme()

        from services.tutoring_presentation_service import (
            get_student_presentation_context,
        )

        context = get_student_presentation_context(
            student=get_current_student(),
            session=get_current_session(),
            current_slide=None,
            show_summary=False,
            show_homework=False,
        )

        header_context = {
            "session": {
                "title": context["session"]["title"],
                "phase_name": context["session"]["phase_name"],
            }
        }

        section = render_presentation_header(
            header_context
        )

        render_presentation_content(
            section=section,
        )

    except Exception as exc:

        section_name = PRESENTATION_SECTIONS.get(
            section,
            "演示页面初始化",
        )

        st.error(
            f"演示内容加载失败：{section_name}"
        )

        st.caption(
            f"异常类型：{type(exc).__name__}"
        )

        st.exception(exc)

        if st.button(
            "返回教师模式",
            key="aps_presentation_error_exit",
        ):

            return_to_teacher_mode()

