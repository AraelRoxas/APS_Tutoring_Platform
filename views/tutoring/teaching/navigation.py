import streamlit as st

from services.teaching_material_service import (
    get_source_slide_overview,
    get_source_slide_position,
)

from views.tutoring.workspace_state import (
    get_current_session,
    get_current_source_teaching_material,
    initialize_teaching_slide_state,
    set_current_teaching_slide_id,
)


# ==========================================
# 1. Navigation Constants
# ==========================================

NAVIGATION_PREFIX = "aps_teaching_navigation"

NAVIGATION_DIRECTIONS = (
    "first",
    "previous",
    "next",
    "last",
    "goto",
)


# ==========================================
# 2. Navigation Widget Key
# ==========================================

def get_navigation_key(
    session: dict,
    name: str,
    mode: str = "teacher",
) -> str:

    session_id = session["session_id"]

    return (
        f"{NAVIGATION_PREFIX}_"
        f"{session_id}_"
        f"{mode}_"
        f"{name}"
    )


# ==========================================
# 3. Handle Slide Navigation
# ==========================================

def handle_slide_navigation(
    material: dict,
    direction: str,
    target_slide_id: str | None = None,
) -> None:

    if direction not in NAVIGATION_DIRECTIONS:

        raise ValueError(
            "Invalid navigation direction."
        )

    current_slide_id = (
        initialize_teaching_slide_state(
            material
        )
    )

    slide_ids = [
        slide["slide_id"]
        for slide in material["slides"]
    ]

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

        if target_slide_id not in slide_ids:

            raise ValueError(
                "Target slide does not exist."
            )

        target_index = slide_ids.index(
            target_slide_id
        )

    set_current_teaching_slide_id(
        slide_ids[target_index]
    )

    st.rerun()


# ==========================================
# 4. Render Missing Teaching Material
# ==========================================

def render_missing_teaching_material(
    session: dict,
    presentation: bool = False,
) -> None:

    phase = session[
        "session_info"
    ]["phase"]

    st.info(
        f"当前辅导阶段（Phase {phase}）"
        "尚无可用的教学课件。"
    )

    if not presentation:

        st.caption(
            "请检查当前阶段的课件源文件"
            "及相关图片资源。"
        )


# ==========================================
# 5. Render Common Slide Navigation
# ==========================================

def render_slide_navigation(
    session: dict,
    material: dict,
    presentation: bool = False,
) -> None:

    mode = (
        "presentation"
        if presentation
        else "teacher"
    )

    current_slide_id = (
        initialize_teaching_slide_state(
            material
        )
    )

    position = get_source_slide_position(

        material=material,

        slide_id=current_slide_id,

    )

    current_number = position[
        "current_slide_number"
    ]

    total_slides = position[
        "total_slides"
    ]

    has_previous = position[
        "has_previous"
    ]

    has_next = position[
        "has_next"
    ]

    columns = st.columns(
        [1, 2, 3, 2, 1],
        gap="small",
    )

    # First slide

    with columns[0]:

        if st.button(

            "⏮",

            key=get_navigation_key(
                session,
                "first",
                mode,
            ),

            help="首页",

            disabled=not has_previous,

            use_container_width=True,

        ):

            handle_slide_navigation(

                material=material,

                direction="first",

            )

    # Previous slide

    with columns[1]:

        if st.button(

            "‹ 上一页",

            key=get_navigation_key(
                session,
                "previous",
                mode,
            ),

            disabled=not has_previous,

            use_container_width=True,

        ):

            handle_slide_navigation(

                material=material,

                direction="previous",

            )

    # Current page number

    with columns[2]:

        st.html(
            '<div class="aps-navigation-page">'
            f'{current_number:02d}'
            ' / '
            f'{total_slides:02d}'
            '</div>'
        )

    # Next slide

    with columns[3]:

        if st.button(

            "下一页 ›",

            key=get_navigation_key(
                session,
                "next",
                mode,
            ),

            disabled=not has_next,

            use_container_width=True,

        ):

            handle_slide_navigation(

                material=material,

                direction="next",

            )

    # Last slide

    with columns[4]:

        if st.button(

            "⏭",

            key=get_navigation_key(
                session,
                "last",
                mode,
            ),

            help="末页",

            disabled=not has_next,

            use_container_width=True,

        ):

            handle_slide_navigation(

                material=material,

                direction="last",

            )


# ==========================================
# 6. Render Slide Selector
# ==========================================

def render_slide_selector(
    session: dict,
    material: dict,
) -> None:

    overview = get_source_slide_overview(
        material
    )

    if not overview:

        return

    current_slide_id = (
        initialize_teaching_slide_state(
            material
        )
    )

    slide_ids = [
        slide["slide_id"]
        for slide in overview
    ]

    slide_lookup = {
        slide["slide_id"]: slide
        for slide in overview
    }

    def format_slide_option(
        slide_id: str,
    ) -> str:

        slide = slide_lookup[
            slide_id
        ]

        return (
            f'{slide["slide_number"]:02d}'
            f' · {slide["title"]}'
        )

    selector_column, button_column = (
        st.columns(
            [5, 1],
            gap="small",
        )
    )

    with selector_column:

        selected_slide_id = st.selectbox(

            "跳转至指定页面",

            options=slide_ids,

            index=slide_ids.index(
                current_slide_id
            ),

            format_func=format_slide_option,

            key=get_navigation_key(
                session,
                f"selector_{current_slide_id}",
            ),

            label_visibility="collapsed",

        )

    with button_column:

        if st.button(

            "跳转",

            key=get_navigation_key(
                session,
                "goto",
            ),

            disabled=(
                selected_slide_id
                == current_slide_id
            ),

            use_container_width=True,

        ):

            handle_slide_navigation(

                material=material,

                direction="goto",

                target_slide_id=selected_slide_id,

            )


# ==========================================
# 7. Render Teacher Navigation
# ==========================================

def render_teacher_navigation(
    material: dict | None = None,
) -> None:

    session = get_current_session()

    if material is None:

        material = (
            get_current_source_teaching_material()
        )

    if material is None:

        render_missing_teaching_material(
            session=session,
        )

        return

    with st.container(
        key="aps_teacher_navigation"
    ):

        render_slide_navigation(

            session=session,

            material=material,

            presentation=False,

        )

        render_slide_selector(

            session=session,

            material=material,

        )


# ==========================================
# 8. Render Presentation Navigation
# ==========================================

def render_presentation_navigation(
    material: dict | None = None,
) -> None:

    session = get_current_session()

    if material is None:

        material = (
            get_current_source_teaching_material()
        )

    if material is None:

        render_missing_teaching_material(

            session=session,

            presentation=True,

        )

        return

    with st.container(
        key="aps_presentation_slide_navigation"
    ):

        render_slide_navigation(

            session=session,

            material=material,

            presentation=True,

        )