
import sys

from pathlib import Path

import streamlit as st


# ==========================================
# 1. Project Root
# ==========================================

PROJECT_ROOT = Path(
    __file__
).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:

    sys.path.insert(
        0,
        str(PROJECT_ROOT),
    )


from services.teaching_material_builder import (
    build_teaching_material,
)

from views.tutoring.teaching.slide_renderer import (
    render_teaching_slide,
)

from views.tutoring.teaching.teaching_theme import (
    apply_teaching_theme,
)


# ==========================================
# 2. Page Configuration
# ==========================================

st.set_page_config(
    page_title="APS Teaching Material Preview",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="collapsed",
)


# ==========================================
# 3. Constants
# ==========================================

PHASE_LABELS = {
    1: "Phase 01 · 介绍",
    2: "Phase 02 · 实践",
    3: "Phase 03 · 中文模拟",
    4: "Phase 04 · 外语模拟",
}

PREVIEW_MODES = {
    "presentation": "宽屏演示",
    "standard": "标准课件",
}

PHASE_KEY = "aps_preview_phase"

MODE_KEY = "aps_preview_mode"


# ==========================================
# 4. Preview Layout
# ==========================================

def apply_preview_layout() -> None:

    apply_teaching_theme()

    st.html(
        """
        <style>

        [data-testid="stSidebar"],
        [data-testid="stSidebarCollapsedControl"],
        [data-testid="collapsedControl"],
        [data-testid="stSidebarCollapseButton"],
        [data-testid="stHeader"],
        [data-testid="stToolbar"],
        [data-testid="stDecoration"] {
            display: none !important;
        }

        [data-testid="stMainBlockContainer"],
        .block-container {
            width: 100% !important;
            max-width: 100% !important;

            padding-top: 0.75rem !important;
            padding-bottom: 0.75rem !important;

            padding-left: clamp(
                12px, 1.5vw, 28px
            ) !important;

            padding-right: clamp(
                12px, 1.5vw, 28px
            ) !important;
        }

        [data-testid="stAppViewContainer"] {
            background: #F4F7FC;
        }

        .st-key-aps_presentation_header
        [data-testid="stVerticalBlock"] {
            gap: 4px;
        }

        </style>
        """
    )


# ==========================================
# 5. Load Source Material
# ==========================================

def load_preview_material(
    phase: int,
) -> dict | None:

    try:

        return build_teaching_material(
            phase=phase,
            check_assets=True,
        )

    except FileNotFoundError as error:

        st.error(
            "课件源文件或资源文件不存在。"
        )

        st.exception(error)

        return None

    except Exception as error:

        st.error(
            "课件源文件加载失败。"
        )

        st.exception(error)

        return None


# ==========================================
# 6. Preview Slide State
# ==========================================

def get_preview_slide_key(
    phase: int,
) -> str:

    return f"aps_preview_slide_{phase}"


def initialize_preview_slide(
    material: dict,
) -> str:

    phase = material["phase"]

    key = get_preview_slide_key(
        phase
    )

    slide_ids = [

        slide["slide_id"]

        for slide in material["slides"]

    ]

    if not slide_ids:

        raise ValueError(
            "No preview slides available."
        )

    if (
        key not in st.session_state
        or st.session_state[key] not in slide_ids
    ):

        st.session_state[key] = slide_ids[0]

    return key


# ==========================================
# 7. Preview Navigation Callback
# ==========================================

def navigate_preview_slide(
    slide_ids: list,
    state_key: str,
    direction: str,
) -> None:

    current_slide_id = (
        st.session_state[state_key]
    )

    current_index = slide_ids.index(
        current_slide_id
    )

    if direction == "first":

        target_index = 0

    elif direction == "previous":

        target_index = max(
            0,
            current_index - 1,
        )

    elif direction == "next":

        target_index = min(
            len(slide_ids) - 1,
            current_index + 1,
        )

    elif direction == "last":

        target_index = len(slide_ids) - 1

    else:

        raise ValueError(
            "Invalid preview direction."
        )

    st.session_state[state_key] = (
        slide_ids[target_index]
    )


# ==========================================
# 8. Render Preview Header
# ==========================================

def render_preview_header() -> tuple:

    with st.container(
        key="aps_presentation_header"
    ):

        st.caption(
            "APS Teaching Material Preview"
            " · 源课件开发预览"
        )

        phase_col, mode_col = st.columns(
            [2, 1],
            gap="small",
        )

        with phase_col:

            phase = st.selectbox(

                "辅导阶段",

                options=list(PHASE_LABELS),

                format_func=lambda value: (
                    PHASE_LABELS[value]
                ),

                key=PHASE_KEY,

            )

        with mode_col:

            mode = st.selectbox(

                "预览模式",

                options=list(PREVIEW_MODES),

                format_func=lambda value: (
                    PREVIEW_MODES[value]
                ),

                key=MODE_KEY,

            )

    return phase, mode


# ==========================================
# 9. Render Slide Selector
# ==========================================

def render_preview_slide_selector(
    material: dict,
    state_key: str,
) -> str:

    slides = material["slides"]

    slide_ids = [

        slide["slide_id"]

        for slide in slides

    ]

    slide_labels = {

        slide["slide_id"]: (
            f'{index + 1:02d}'
            f' · {slide["title"]}'
        )

        for index, slide in enumerate(
            slides
        )

    }

    return st.selectbox(

        "选择预览页面",

        options=slide_ids,

        format_func=lambda slide_id: (
            slide_labels[slide_id]
        ),

        key=state_key,

        label_visibility="collapsed",

    )


# ==========================================
# 10. Render Preview Navigation
# ==========================================

def render_preview_navigation(
    material: dict,
    state_key: str,
) -> None:

    slide_ids = [

        slide["slide_id"]

        for slide in material["slides"]

    ]

    current_slide_id = (
        st.session_state[state_key]
    )

    current_index = slide_ids.index(
        current_slide_id
    )

    total_slides = len(slide_ids)

    has_previous = current_index > 0

    has_next = (
        current_index < total_slides - 1
    )

    with st.container(
        key="aps_presentation_slide_navigation"
    ):

        first, previous, page, next_col, last = (
            st.columns(
                [1, 2, 3, 2, 1],
                gap="small",
            )
        )

        with first:

            st.button(

                "«",

                key="aps_preview_first",

                disabled=not has_previous,

                use_container_width=True,

                on_click=navigate_preview_slide,

                args=(
                    slide_ids,
                    state_key,
                    "first",
                ),

            )

        with previous:

            st.button(

                "‹ 上一页",

                key="aps_preview_previous",

                disabled=not has_previous,

                use_container_width=True,

                on_click=navigate_preview_slide,

                args=(
                    slide_ids,
                    state_key,
                    "previous",
                ),

            )

        with page:

            st.html(
                '<div class="aps-navigation-page">'
                f'{current_index + 1:02d}'
                ' / '
                f'{total_slides:02d}'
                '</div>'
            )

        with next_col:

            st.button(

                "下一页 ›",

                key="aps_preview_next",

                disabled=not has_next,

                use_container_width=True,

                on_click=navigate_preview_slide,

                args=(
                    slide_ids,
                    state_key,
                    "next",
                ),

            )

        with last:

            st.button(

                "»",

                key="aps_preview_last",

                disabled=not has_next,

                use_container_width=True,

                on_click=navigate_preview_slide,

                args=(
                    slide_ids,
                    state_key,
                    "last",
                ),

            )


# ==========================================
# 11. Render Preview Teacher Notes
# ==========================================

def render_preview_teacher_notes(
    material: dict,
    slide_id: str,
) -> None:

    slide = next(

        slide

        for slide in material["slides"]

        if slide["slide_id"] == slide_id

    )

    notes = slide.get(
        "teacher_notes",
        "",
    )

    with st.expander(
        "教师讲解备注",
        expanded=False,
    ):

        if notes.strip():

            st.text(notes)

        else:

            st.caption(
                "当前页面没有教师备注。"
            )


# ==========================================
# 12. Main Preview Application
# ==========================================

def render_teaching_preview() -> None:

    apply_preview_layout()

    phase, mode = render_preview_header()

    material = load_preview_material(
        phase
    )

    if material is None:

        return

    state_key = initialize_preview_slide(
        material
    )

    slide_id = render_preview_slide_selector(
        material,
        state_key,
    )

    if mode == "presentation":

        with st.container(
            key="aps_presentation_stage"
        ):

            render_teaching_slide(

                material=material,

                slide_id=slide_id,

                presentation=True,

            )

            render_preview_navigation(
                material,
                state_key,
            )

    else:

        render_teaching_slide(

            material=material,

            slide_id=slide_id,

            presentation=False,

        )

        render_preview_navigation(
            material,
            state_key,
        )

        render_preview_teacher_notes(
            material,
            slide_id,
        )

render_teaching_preview()
