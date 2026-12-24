import streamlit as st

from services.teaching_material_builder import (
    build_teaching_material,
)

from services.teaching_material_service import (
    get_slide_by_id,
)

from views.tutoring.workspace_state import (
    get_current_session,
    initialize_teaching_slide_state,
)

from views.tutoring.teaching.slide_renderer import (
    render_teaching_slide,
)

from views.tutoring.teaching.navigation import (
    render_teacher_navigation,
)

from views.tutoring.teaching.teaching_theme import (
    apply_teaching_theme,
)


# ==========================================
# 1. Render Teaching View Header
# ==========================================

def render_teaching_view_header() -> None:

    st.subheader(
        "教学课件"
    )

    st.caption(
        "Teaching Materials"
    )


# ==========================================
# 2. Render Teacher Notes
# ==========================================

def render_slide_teacher_notes(
    slide: dict,
) -> None:

    notes = slide.get(
        "teacher_notes",
        "",
    )

    with st.expander(
        "教师讲解备注 · Teacher Notes",
        expanded=False,
    ):

        if notes.strip():

            st.text(notes)

        else:

            st.caption(
                "当前页面没有教师讲解备注。"
            )


# ==========================================
# 3. Render Source Teaching Material
# ==========================================

def render_source_teaching_material(
    material: dict,
) -> None:

    current_slide_id = (
        initialize_teaching_slide_state(
            material
        )
    )

    current_slide = get_slide_by_id(

        material=material,

        slide_id=current_slide_id,

    )

    st.caption(
        f'{material["title"]} · '
        f'{len(material["slides"])} 页'
    )

    render_teaching_slide(

        material=material,

        slide_id=current_slide_id,

        presentation=False,

    )

    render_teacher_navigation(
        material=material,
    )

    render_slide_teacher_notes(
        current_slide
    )


# ==========================================
# 4. Main Teaching View
# ==========================================

def render_teaching_view() -> None:

    render_teaching_view_header()

    session = get_current_session()

    if session is None:

        st.warning(
            "当前没有进行中的辅导记录。"
        )

        return

    phase = session[
        "session_info"
    ]["phase"]

    apply_teaching_theme()

    try:

        material = build_teaching_material(

            phase=phase,

            check_assets=True,

        )

        render_source_teaching_material(
            material
        )

    except FileNotFoundError as error:

        st.warning(
            f"当前辅导阶段（Phase {phase}）"
            "缺少课件源文件或图片资源。"
        )

        st.caption(
            str(error)
        )

    except Exception as error:

        st.error(
            f"教学课件加载失败：{error}"
        )