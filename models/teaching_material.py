
from pathlib import PurePosixPath

from models.tutoring_session import (
    TUTORING_PHASES,
    _validate_text,
    _validate_list,
    _validate_required_fields,
)


# ============================================================
# 1. Constants
# ============================================================

TEACHING_MATERIAL_SCHEMA_VERSION = "1.0"

SLIDE_LAYOUTS = (
    "cover",
    "agenda",
    "process",
    "content",
    "comparison",
    "example",
    "interactive",
    "summary",
)

CONTENT_TYPES = (
    "text",
    "bullet_list",
    "cards",
    "process",
    "table",
    "image",
    "formula",
    "mind_map",
    "callout",
)

INTERACTIVE_COMPONENTS = (
    "student_overview",
    "transcript_overview",
    "preparation_progress",
    "course_mind_map",
    "course_assessment",
    "knowledge_assessment",
    "homework_review",
    "homework_summary",
)

SUPPORTED_IMAGE_EXTENSIONS = (
    ".png",
    ".jpg",
    ".jpeg",
    ".svg",
    ".webp",
)

CALLOUT_TYPES = (
    "info",
    "tip",
    "important",
    "warning",
)


# ============================================================
# 2. Utility Functions
# ============================================================

def _validate_non_empty_list(value, field: str):
    """Validate a non-empty list."""

    _validate_list(value, field)

    if not value:
        raise ValueError(f"{field} cannot be empty.")


def _validate_optional_text_fields(data: dict, fields):
    """Validate optional text fields."""

    for field in fields:
        if field in data:
            _validate_text(data[field], field)


def validate_asset_path(asset_path: str) -> bool:
    """Validate a relative teaching asset path."""

    _validate_text(
        asset_path,
        "asset_path",
        required=True,
    )

    if "\\" in asset_path or ":" in asset_path:
        raise ValueError(
            "Asset paths must use relative POSIX paths."
        )

    path = PurePosixPath(asset_path)

    if path.is_absolute() or ".." in path.parts:
        raise ValueError(
            "Asset path cannot reference external directories."
        )

    if path.suffix.lower() not in SUPPORTED_IMAGE_EXTENSIONS:
        raise ValueError(
            "Unsupported teaching image format."
        )

    return True


# ============================================================
# 3. Teaching Material Creation
# ============================================================

def create_teaching_material(
    phase: int,
    title: str,
    title_en: str,
    description: str = "",
) -> dict:
    """Create an empty teaching material."""

    material = {
        "schema_version": TEACHING_MATERIAL_SCHEMA_VERSION,
        "phase": phase,
        "title": title,
        "title_en": title_en,
        "description": description,
        "slides": [],
    }

    validate_teaching_material(material)

    return material


# ============================================================
# 4. Slide Creation
# ============================================================

def create_teaching_slide(
    slide_id: str,
    layout: str,
    title: str,
    title_en: str,
    subtitle: str = "",
    subtitle_en: str = "",
    content: list | None = None,
    interactive_component: str | None = None,
    teacher_notes: str = "",
) -> dict:
    """Create a teaching slide."""

    slide = {
        "slide_id": slide_id,
        "layout": layout,
        "title": title,
        "title_en": title_en,
        "subtitle": subtitle,
        "subtitle_en": subtitle_en,
        "content": content if content is not None else [],
        "interactive_component": interactive_component,
        "teacher_notes": teacher_notes,
    }

    validate_teaching_slide(slide)

    return slide


# ============================================================
# 5. Text Content Validation
# ============================================================

def validate_text_content(content: dict) -> bool:
    """Validate a text content block."""

    _validate_required_fields(
        content,
        ("type", "text"),
        "Text content",
    )

    _validate_text(
        content["text"],
        "text",
        required=True,
    )

    _validate_optional_text_fields(
        content,
        ("text_en",),
    )

    return True


# ============================================================
# 6. Bullet List Validation
# ============================================================

def validate_bullet_list_content(content: dict) -> bool:
    """Validate a bilingual bullet list."""

    _validate_required_fields(
        content,
        ("type", "items"),
        "Bullet list content",
    )

    _validate_non_empty_list(
        content["items"],
        "items",
    )

    for item in content["items"]:

        _validate_required_fields(
            item,
            ("text",),
            "Bullet list item",
        )

        _validate_text(
            item["text"],
            "text",
            required=True,
        )

        _validate_optional_text_fields(
            item,
            ("text_en",),
        )

    return True


# ============================================================
# 7. Cards and Process Validation
# ============================================================

def validate_cards_content(content: dict) -> bool:
    """Validate cards or process steps."""

    _validate_required_fields(
        content,
        ("type", "items"),
        "Cards or process content",
    )

    _validate_non_empty_list(
        content["items"],
        "items",
    )

    for item in content["items"]:

        _validate_required_fields(
            item,
            ("title", "title_en", "description"),
            "Card or process item",
        )

        _validate_text(
            item["title"],
            "title",
            required=True,
        )

        _validate_text(
            item["title_en"],
            "title_en",
        )

        _validate_text(
            item["description"],
            "description",
        )

        _validate_optional_text_fields(
            item,
            (
                "description_en",
                "icon",
            ),
        )

        if "asset_path" in item:
            validate_asset_path(item["asset_path"])

    return True


# ============================================================
# 8. Table Content Validation
# ============================================================

def validate_table_content(content: dict) -> bool:
    """Validate a teaching table."""

    _validate_required_fields(
        content,
        ("type", "headers", "rows"),
        "Table content",
    )

    headers = content["headers"]
    rows = content["rows"]

    _validate_non_empty_list(headers, "headers")
    _validate_non_empty_list(rows, "rows")

    for header in headers:
        _validate_text(
            header,
            "table header",
            required=True,
        )

    column_count = len(headers)

    for row in rows:

        _validate_list(row, "table row")

        if len(row) != column_count:
            raise ValueError(
                "Table row length must match "
                "the number of headers."
            )

        for cell in row:
            _validate_text(cell, "table cell")

    _validate_optional_text_fields(
        content,
        ("caption", "caption_en"),
    )

    return True


# ============================================================
# 9. Image Content Validation
# ============================================================

def validate_image_content(content: dict) -> bool:
    """Validate a teaching image."""

    _validate_required_fields(
        content,
        ("type", "asset_path"),
        "Image content",
    )

    validate_asset_path(
        content["asset_path"]
    )

    _validate_optional_text_fields(
        content,
        (
            "caption",
            "caption_en",
            "alt",
        ),
    )

    return True


# ============================================================
# 10. Formula Content Validation
# ============================================================

def validate_formula_content(content: dict) -> bool:
    """Validate a mathematical formula block."""

    _validate_required_fields(
        content,
        ("type", "latex"),
        "Formula content",
    )

    _validate_text(
        content["latex"],
        "latex",
        required=True,
    )

    _validate_optional_text_fields(
        content,
        (
            "description",
            "description_en",
        ),
    )

    return True


# ============================================================
# 11. Mind Map Content Validation
# ============================================================

def validate_mind_map_content(content: dict) -> bool:
    """Validate a two-level teaching mind map."""

    _validate_required_fields(
        content,
        ("type", "root", "root_en", "branches"),
        "Mind map content",
    )

    _validate_text(
        content["root"],
        "root",
        required=True,
    )

    _validate_text(
        content["root_en"],
        "root_en",
    )

    _validate_non_empty_list(
        content["branches"],
        "branches",
    )

    topic_names = set()

    for branch in content["branches"]:

        _validate_required_fields(
            branch,
            ("topic", "topic_en", "children"),
            "Mind map branch",
        )

        _validate_text(
            branch["topic"],
            "topic",
            required=True,
        )

        _validate_text(
            branch["topic_en"],
            "topic_en",
        )

        topic = branch["topic"].strip()

        if topic in topic_names:
            raise ValueError(
                f"Duplicate mind map topic: {topic}"
            )

        topic_names.add(topic)

        _validate_list(
            branch["children"],
            "children",
        )

        child_names = set()

        for child in branch["children"]:

            _validate_required_fields(
                child,
                ("name", "name_en"),
                "Mind map child",
            )

            _validate_text(
                child["name"],
                "name",
                required=True,
            )

            _validate_text(
                child["name_en"],
                "name_en",
            )

            name = child["name"].strip()

            if name in child_names:
                raise ValueError(
                    f"Duplicate mind map child: {name}"
                )

            if "children" in child:
                raise ValueError(
                    "Third-level mind map nodes "
                    "are not supported."
                )

            child_names.add(name)

    return True


# ============================================================
# 12. Callout Content Validation
# ============================================================

def validate_callout_content(content: dict) -> bool:
    """Validate an informational callout."""

    _validate_required_fields(
        content,
        ("type", "variant", "text"),
        "Callout content",
    )

    if content["variant"] not in CALLOUT_TYPES:
        raise ValueError(
            "Invalid callout variant."
        )

    _validate_text(
        content["text"],
        "text",
        required=True,
    )

    _validate_optional_text_fields(
        content,
        (
            "title",
            "title_en",
            "text_en",
        ),
    )

    return True


# ============================================================
# 13. Content Dispatcher
# ============================================================

CONTENT_VALIDATORS = {
    "text": validate_text_content,
    "bullet_list": validate_bullet_list_content,
    "cards": validate_cards_content,
    "process": validate_cards_content,
    "table": validate_table_content,
    "image": validate_image_content,
    "formula": validate_formula_content,
    "mind_map": validate_mind_map_content,
    "callout": validate_callout_content,
}


def validate_slide_content(content: dict) -> bool:
    """Validate a slide content block."""

    _validate_required_fields(
        content,
        ("type",),
        "Slide content",
    )

    content_type = content["type"]

    if content_type not in CONTENT_TYPES:
        raise ValueError(
            f"Unsupported content type: {content_type}"
        )

    validator = CONTENT_VALIDATORS[content_type]

    return validator(content)


# ============================================================
# 14. Slide Validation
# ============================================================

def validate_teaching_slide(slide: dict) -> bool:
    """Validate a complete teaching slide."""

    required_fields = (
        "slide_id",
        "layout",
        "title",
        "title_en",
        "subtitle",
        "subtitle_en",
        "content",
        "interactive_component",
        "teacher_notes",
    )

    _validate_required_fields(
        slide,
        required_fields,
        "Teaching slide",
    )

    _validate_text(
        slide["slide_id"],
        "slide_id",
        required=True,
    )

    if slide["layout"] not in SLIDE_LAYOUTS:
        raise ValueError(
            f"Invalid slide layout: {slide['layout']}"
        )

    _validate_text(
        slide["title"],
        "title",
        required=True,
    )

    for field in (
        "title_en",
        "subtitle",
        "subtitle_en",
        "teacher_notes",
    ):
        _validate_text(slide[field], field)

    _validate_list(
        slide["content"],
        "content",
    )

    for content in slide["content"]:
        validate_slide_content(content)

    component = slide["interactive_component"]

    if component is not None:

        if component not in INTERACTIVE_COMPONENTS:
            raise ValueError(
                f"Unsupported interactive component: "
                f"{component}"
            )

    if slide["layout"] == "interactive":

        if component is None:
            raise ValueError(
                "Interactive slides require "
                "an interactive component."
            )

    elif component is not None:
        raise ValueError(
            "Interactive components require "
            "the interactive slide layout."
        )

    return True


# ============================================================
# 15. Complete Material Validation
# ============================================================

def validate_teaching_material(
    material: dict,
    require_ready: bool = False,
) -> bool:
    """Validate a complete teaching material."""

    required_fields = (
        "schema_version",
        "phase",
        "title",
        "title_en",
        "description",
        "slides",
    )

    _validate_required_fields(
        material,
        required_fields,
        "Teaching material",
    )

    if (
        material["schema_version"]
        != TEACHING_MATERIAL_SCHEMA_VERSION
    ):
        raise ValueError(
            "Unsupported teaching material schema version."
        )

    for field in (
        "title",
        "title_en",
    ):
        _validate_text(
            material[field],
            field,
            required=True,
        )

    _validate_text(
        material["description"],
        "description",
    )

    phase = material["phase"]

    if type(phase) is not int or phase not in TUTORING_PHASES:
        raise ValueError(
            "Teaching material phase must be from 1 to 4."
        )

    slides = material["slides"]

    _validate_list(slides, "slides")

    if require_ready and not slides:
        raise ValueError(
            "A ready teaching material requires "
            "at least one slide."
        )

    slide_ids = set()

    for slide in slides:

        validate_teaching_slide(slide)

        slide_id = slide["slide_id"]

        if slide_id in slide_ids:
            raise ValueError(
                f"Duplicate slide ID: {slide_id}"
            )

        slide_ids.add(slide_id)

        if require_ready:
            if (
                slide["layout"] not in ("cover", "interactive")
                and not slide["content"]
            ):
                raise ValueError(
                    f"Slide {slide_id} has no teaching content."
                )

    return True
