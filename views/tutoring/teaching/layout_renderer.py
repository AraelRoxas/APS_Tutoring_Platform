
import streamlit as st

from views.tutoring.teaching.content_renderer import (
    render_slide_content,
    render_slide_contents,
)

from html import escape

from models.tutoring_session import (
    TUTORING_PHASES,
)

# ==========================================
# 1. Layout Configuration
# ==========================================

LAYOUT_CONFIG = {
    "cover": {
        "columns": 1,
        "alignment": "center",
    },
    "agenda": {
        "columns": 3,
        "alignment": "start",
    },
    "process": {
        "columns": 4,
        "alignment": "start",
    },
    "content": {
        "columns": 3,
        "alignment": "start",
    },
    "comparison": {
        "columns": 2,
        "alignment": "start",
    },
    "example": {
        "columns": 2,
        "alignment": "start",
    },
    "interactive": {
        "columns": 1,
        "alignment": "start",
    },
    "summary": {
        "columns": 2,
        "alignment": "start",
    },
}


# ==========================================
# 2. Get Layout Configuration
# ==========================================

def get_layout_config(
    layout: str,
) -> dict:

    if layout not in LAYOUT_CONFIG:
        raise ValueError(
            f"Unsupported slide layout: {layout}"
        )

    return LAYOUT_CONFIG[layout].copy()


# ==========================================
# 3. Render Slide Header
# ==========================================


def render_slide_header(
    context: dict,
) -> None:

    slide = context["slide"]

    phase = context["phase"]

    phase_name_en = TUTORING_PHASES[
        phase
    ]["name_en"].upper()

    title = escape(
        slide["title"]
    )

    title_en = escape(
        slide["title_en"]
    )

    subtitle = escape(
        slide["subtitle"]
    )

    subtitle_en = escape(
        slide["subtitle_en"]
    )

    html = (
        '<div class="aps-slide-brand">'
        '<span>APS Tutoring Platform</span>'
        '<span class="aps-slide-phase">'
        f'PHASE {phase:02d} · '
        f'{escape(phase_name_en)}'
        '</span>'
        '</div>'
        '<div class="aps-slide-title">'
        f'{title}'
        '</div>'
    )

    if title_en:

        html += (
            '<div class="aps-slide-title-en">'
            f'{title_en}'
            '</div>'
        )

    html += (
        '<div class="aps-title-accent"></div>'
    )

    if subtitle:

        html += (
            '<div class="aps-slide-subtitle">'
            f'{subtitle}'
            '</div>'
        )

    if subtitle_en:

        html += (
            '<div class="aps-text-en">'
            f'{subtitle_en}'
            '</div>'
        )

    st.html(html)



# ==========================================
# 4. Render Slide Footer
# ==========================================


def render_slide_footer(
    context: dict,
) -> None:

    slide_number = context["slide_number"]

    total_slides = context["total_slides"]

    html = (
        '<div class="aps-slide-footer">'
        '<span>APS Professional Interview</span>'
        '<strong>'
        f'{slide_number:02d} / {total_slides:02d}'
        '</strong>'
        '<span></span>'
        '</div>'
    )

    st.html(html)



# ==========================================
# 5. Render Slide Body
# ==========================================

def render_slide_body(
    context: dict,
) -> None:

    slide = context["slide"]

    layout = slide["layout"]

    contents = slide["content"]

    get_layout_config(layout)

    if not contents:

        if layout == "cover":
            return

        if layout == "interactive":

            st.info(
                "交互组件将在后续开发中接入。"
            )

            return

        raise ValueError(
            "The slide has no teaching content."
        )

    # ======================================
    # Example Layout
    # ======================================

    if layout == "example":

        main_indices = [
            index
            for index, content in enumerate(contents)
            if content["type"] != "callout"
        ]

        if len(main_indices) == 2:

            first_index, second_index = main_indices

            # Only group adjacent content blocks.
            # Preserve the original content order.

            if second_index == first_index + 1:

                render_slide_contents(
                    contents=contents[:first_index],
                    context=context,
                )

                left, right = st.columns(
                    [3, 2],
                    gap="medium",
                )

                left_context = context.copy()

                left_context[
                    "card_columns_override"
                ] = 1

                right_context = context.copy()

                right_context[
                    "card_columns_override"
                ] = 1

                with left:

                    render_slide_content(
                        content=contents[first_index],
                        context=left_context,
                    )

                with right:

                    render_slide_content(
                        content=contents[second_index],
                        context=right_context,
                    )

                render_slide_contents(
                    contents=contents[second_index + 1:],
                    context=context,
                )

                return

    # ======================================
    # Image and Cards Layout
    # ======================================

    if layout == "content":

        for index in range(len(contents) - 1):

            if (
                contents[index]["type"] == "image"
                and contents[index + 1]["type"] == "cards"
            ):

                render_slide_contents(
                    contents=contents[:index],
                    context=context,
                )

                left, right = st.columns(
                    [5, 6],
                    gap="medium",
                )

                with left:

                    render_slide_content(
                        content=contents[index],
                        context=context,
                    )

                with right:

                    card_context = context.copy()

                    card_context[
                        "card_columns_override"
                    ] = 2

                    render_slide_content(
                        content=contents[index + 1],
                        context=card_context,
                    )

                render_slide_contents(
                    contents=contents[index + 2:],
                    context=context,
                )

                return

    # ======================================
    # Standard Layout
    # ======================================

    render_slide_contents(
        contents=contents,
        context=context,
    )

# ==========================================
# 6. Render Complete Slide Layout
# ==========================================

def render_slide_layout(
    context: dict,
) -> None:

    presentation = context.get(
        "presentation",
        False,
    )

    render_slide_header(context)

    render_slide_body(
        context=context,
    )

    if not presentation:

        render_slide_footer(context)

