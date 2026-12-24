from copy import deepcopy

import streamlit as st

from models.teaching_material import (
    validate_teaching_slide,
    validate_teaching_material,
)

from views.tutoring.teaching.teaching_theme import (
    apply_teaching_theme,
)


# ==========================================
# 1. Public Slide Fields
# ==========================================

PUBLIC_SLIDE_FIELDS = (
    "slide_id",
    "layout",
    "title",
    "title_en",
    "subtitle",
    "subtitle_en",
    "content",
    "interactive_component",
)


# ==========================================
# 2. Validate Slide Position
# ==========================================

def validate_slide_position(
    slide_number: int,
    total_slides: int,
) -> None:

    if type(total_slides) is not int:
        raise ValueError(
            "Total slides must be an integer."
        )

    if total_slides < 1:
        raise ValueError(
            "Total slides must be positive."
        )

    if type(slide_number) is not int:
        raise ValueError(
            "Slide number must be an integer."
        )

    if not 1 <= slide_number <= total_slides:
        raise ValueError(
            "Slide number is out of range."
        )


# ==========================================
# 3. Prepare Public Slide
# ==========================================

def prepare_public_slide(
    slide: dict,
) -> dict:
    """Prepare static slide content for rendering."""

    validate_teaching_slide(slide)

    return {
        field: deepcopy(slide[field])
        for field in PUBLIC_SLIDE_FIELDS
    }


# ==========================================
# 4. Prepare Render Context
# ==========================================

def prepare_slide_render_context(
    material: dict,
    slide_id: str,
) -> dict:
    """Prepare the rendering context of a slide."""

    validate_teaching_material(
        material,
        require_ready=True,
    )

    slides = material["slides"]

    for index, slide in enumerate(slides):

        if slide["slide_id"] != slide_id:
            continue

        slide_number = index + 1

        total_slides = len(slides)

        validate_slide_position(
            slide_number,
            total_slides,
        )

        return {

            "phase": material["phase"],

            "material_title": material["title"],

            "material_title_en": material["title_en"],

            "slide": prepare_public_slide(slide),

            "slide_number": slide_number,

            "total_slides": total_slides,

            "has_previous": index > 0,

            "has_next": index < total_slides - 1,

        }

    raise ValueError(
        f"Slide not found: {slide_id}"
    )


# ==========================================
# 5. Render Teaching Slide
# ==========================================

def render_teaching_slide(
    material: dict,
    slide_id: str,
    presentation: bool = False,
) -> None:
    """Render a teaching slide using its layout."""

    from views.tutoring.teaching.layout_renderer import (
        render_slide_layout,
    )

    if type(presentation) is not bool:

        raise ValueError(
            "Presentation must be a boolean."
        )

    context = prepare_slide_render_context(
        material,
        slide_id,
    )

    context["presentation"] = presentation

    apply_teaching_theme()

    with st.container(
        key="aps_teaching_canvas"
    ):

        render_slide_layout(
            context=context,
        )