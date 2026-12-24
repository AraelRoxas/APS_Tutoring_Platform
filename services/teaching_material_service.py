from copy import deepcopy

from services.teaching_material_builder import (
    build_teaching_material,
)


# ==========================================
# Load Source Teaching Material
# ==========================================

def get_source_teaching_material(
    phase: int
) -> dict | None:

    try:

        return build_teaching_material(
            phase=phase,
            check_assets=True,
        )

    except FileNotFoundError:

        return None


# ==========================================
# Build Slide Index
# ==========================================

def build_slide_index(
    material: dict
) -> dict:

    slide_index = {}

    for index, slide in enumerate(
        material["slides"]
    ):

        slide_id = slide["slide_id"]

        if slide_id in slide_index:

            raise ValueError(
                f"Duplicate slide ID: {slide_id}"
            )

        slide_index[slide_id] = index

    return slide_index


# ==========================================
# Get Slide by ID
# ==========================================

def get_slide_by_id(
    material: dict,
    slide_id: str
) -> dict:

    slide_index = build_slide_index(
        material
    )

    if slide_id not in slide_index:

        raise ValueError(
            f"Slide does not exist: {slide_id}"
        )

    index = slide_index[slide_id]

    return deepcopy(
        material["slides"][index]
    )


# ==========================================
# Get Source Slide Overview
# ==========================================

def get_source_slide_overview(
    material: dict
) -> list:

    return [

        {
            "slide_number": index + 1,

            "slide_id": slide["slide_id"],

            "title": slide["title"],

            "title_en": slide["title_en"],

            "layout": slide["layout"],

            "is_interactive": (
                slide["interactive_component"]
                is not None
            ),
        }

        for index, slide in enumerate(
            material["slides"]
        )

    ]


# ==========================================
# Resolve Source Slide ID
# ==========================================

def resolve_source_slide_id(
    material: dict,
    slide_id: str | None = None
) -> str:

    slides = material["slides"]

    if not slides:

        raise ValueError(
            "Teaching material has no slides."
        )

    slide_index = build_slide_index(
        material
    )

    if slide_id in slide_index:

        return slide_id

    return slides[0]["slide_id"]


# ==========================================
# Get Source Slide Position
# ==========================================

def get_source_slide_position(
    material: dict,
    slide_id: str | None = None
) -> dict:

    current_slide_id = resolve_source_slide_id(

        material=material,

        slide_id=slide_id,

    )

    slides = material["slides"]

    slide_index = build_slide_index(
        material
    )

    current_index = slide_index[
        current_slide_id
    ]

    total_slides = len(slides)

    return {

        "current_slide_id": current_slide_id,

        "current_slide_number": (
            current_index + 1
        ),

        "total_slides": total_slides,

        "has_previous": (
            current_index > 0
        ),

        "has_next": (
            current_index < total_slides - 1
        ),

    }