
import streamlit as st

from html import escape

from models.teaching_material import (
    validate_slide_content,
)

from repositories.teaching_material_repository import (
    get_teaching_asset_path,
)

import base64
import mimetypes

# ==========================================
# 1. Component Constants
# ==========================================

ICON_SYMBOLS = {
    "book-open": "📖",
    "graduation-cap": "🎓",
    "languages": "💬",
    "message-circle": "💬",
    "clipboard-list": "📋",
    "network": "🔗",
    "brain": "🧠",
    "target": "🎯",
    "flask-conical": "🧪",
    "calculator": "🔢",
    "chart-line": "📈",
    "workflow": "🔄",
    "clock": "◷",
    "check-circle": "✓",
    "mic": "🎙",
    "lightbulb": "💡",
    "library": "📚",
}


# ==========================================
# 2. HTML Utilities
# ==========================================

def safe_text(value: str) -> str:
    """Escape text before inserting it into HTML."""

    return escape(
        str(value),
        quote=True,
    ).replace("\n", "<br>")


def get_icon_symbol(
    icon_name: str,
) -> str:
    """Return a supported icon symbol."""

    return ICON_SYMBOLS.get(
        icon_name,
        "◆",
    )


# ==========================================
# 3. Resolve Asset Path
# ==========================================

def resolve_content_asset(
    asset_path: str,
):
    """Resolve source teaching assets."""

    return get_teaching_asset_path(
        asset_path=asset_path,
        require_exists=True,
    )

# ==========================================
# 4. Render Bilingual Text
# ==========================================

def render_bilingual_text(
    text: str,
    text_en: str = "",
) -> None:

    html = (
        '<div class="aps-bilingual-text">'
        f'<div class="aps-text-cn">'
        f'{safe_text(text)}</div>'
    )

    if text_en:

        html += (
            '<div class="aps-text-en">'
            f'{safe_text(text_en)}</div>'
        )

    html += "</div>"

    st.markdown(
        html,
        unsafe_allow_html=True,
    )


# ==========================================
# 5. Text Component
# ==========================================

def render_text_content(
    content: dict,
    context: dict,
    
) -> None:

    render_bilingual_text(
        text=content["text"],
        text_en=content.get(
            "text_en",
            "",
        ),
    )


# ==========================================
# 6. Bullet List Component
# ==========================================

def render_bullet_list_content(
    content: dict,
    context: dict,
    
) -> None:

    items_html = []

    for item in content["items"]:

        item_html = (
            '<li class="aps-bullet-item">'
            '<div class="aps-text-cn">'
            f'{safe_text(item["text"])}'
            '</div>'
        )

        if item.get("text_en"):

            item_html += (
                '<div class="aps-text-en">'
                f'{safe_text(item["text_en"])}'
                '</div>'
            )

        item_html += "</li>"

        items_html.append(item_html)

    html = (
        '<ul class="aps-bullet-list">'
        + "".join(items_html)
        + "</ul>"
    )

    st.markdown(
        html,
        unsafe_allow_html=True,
    )


# ==========================================
# 7. Determine Card Columns
# ==========================================


def determine_card_columns(
    layout: str,
    item_count: int,
    columns_override: int | None = None,
) -> int:

    if item_count <= 0:
        raise ValueError(
            "Card items cannot be empty."
        )

    if columns_override is not None:

        if (
            type(columns_override) is not int
            or not 1 <= columns_override <= 5
        ):
            raise ValueError(
                "Invalid card column count."
            )

        return min(
            columns_override,
            item_count,
        )

    default_columns = {
        "cover": 4,
        "agenda": 3,
        "process": 4,
        "content": 3,
        "comparison": 5,
        "example": 1,
        "interactive": 2,
        "summary": 3,
    }

    return min(
        default_columns.get(layout, 3),
        item_count,
    )


# ==========================================
# 8. Embedded Card Assets
# ==========================================

def build_card_asset_html(
    asset_path: str,
    context: dict,
) -> str:

    path = resolve_content_asset(
        asset_path=asset_path,
    )

    mime_type, _ = mimetypes.guess_type(
        str(path)
    )

    allowed_types = {
        "image/png",
        "image/jpeg",
        "image/svg+xml",
        "image/webp",
    }

    if mime_type not in allowed_types:
        raise ValueError(
            "Unsupported card image type."
        )

    encoded = base64.b64encode(
        path.read_bytes()
    ).decode("ascii")

    source = (
        f"data:{mime_type};base64,{encoded}"
    )

    return (
        '<div class="aps-card-asset">'
        f'<img src="{source}" '
        'alt="Teaching illustration">'
        '</div>'
    )


# ==========================================
# 9. Build Single Card HTML
# ==========================================

def build_card_html(
    item: dict,
    context: dict,
    
    step_number: int | None = None,
) -> str:

    parts = [
        '<article class="aps-teaching-card">'
    ]

    if step_number is not None:

        parts.append(
            '<div class="aps-step-number">'
            f'{step_number:02d}'
            '</div>'
        )

    elif item.get("icon"):

        symbol = get_icon_symbol(
            item["icon"]
        )

        parts.append(
            '<div class="aps-card-icon">'
            f'{safe_text(symbol)}'
            '</div>'
        )

    parts.append(
        '<div class="aps-card-title">'
        f'{safe_text(item["title"])}'
        '</div>'
    )

    if item.get("title_en"):

        parts.append(
            '<div class="aps-card-title-en">'
            f'{safe_text(item["title_en"])}'
            '</div>'
        )

    if item.get("asset_path"):

        parts.append(
            build_card_asset_html(
                asset_path=item["asset_path"],
                context=context,
                
            )
        )

    parts.append(
        '<div class="aps-card-description">'
        '<div class="aps-text-cn">'
        f'{safe_text(item["description"])}'
        '</div>'
    )

    if item.get("description_en"):

        parts.append(
            '<div class="aps-text-en">'
            f'{safe_text(item["description_en"])}'
            '</div>'
        )

    parts.append("</div>")
    parts.append("</article>")

    return "".join(parts)


# ==========================================
# 10. Render Card Grid
# ==========================================

def render_card_grid(
    items: list,
    context: dict,
    
    is_process: bool = False,
) -> None:

    column_count = determine_card_columns(
        layout=context["slide"]["layout"],
        item_count=len(items),
        columns_override=context.get(
            "card_columns_override"
        ),
    )

    classes = [
        "aps-card-grid",
        f"aps-grid-cols-{column_count}",
    ]

    if is_process:
        classes.append("aps-process-grid")

    if column_count == 5:
        classes.append("aps-compact-grid")

    if column_count == 1:
        classes.append("aps-stacked-grid")

    cards = []

    for index, item in enumerate(items):

        cards.append(
            build_card_html(
                item=item,
                context=context,
                
                step_number=(
                    index + 1
                    if is_process
                    else None
                ),
            )
        )

    class_names = " ".join(classes)

    html = (
        f'<div class="{class_names}">'
        + "".join(cards)
        + "</div>"
    )

    st.html(html)


# ==========================================
# 11. Cards Component
# ==========================================

def render_cards_content(
    content: dict,
    context: dict,
    
) -> None:

    render_card_grid(
        items=content["items"],
        context=context,
        
        is_process=False,
    )


# ==========================================
# 12. Process Component
# ==========================================

def render_process_content(
    content: dict,
    context: dict,
    
) -> None:

    process_context = context.copy()

    process_context.setdefault(
        "card_columns_override",
        4,
    )

    render_card_grid(
        items=content["items"],
        context=process_context,
        
        is_process=True,
    )

# ==========================================
# 11. Table Component
# ==========================================

def render_table_content(
    content: dict,
    context: dict,
    
) -> None:

    header_html = "".join(
        f"<th>{safe_text(header)}</th>"
        for header in content["headers"]
    )

    rows_html = []

    for row in content["rows"]:

        cells = "".join(
            f"<td>{safe_text(cell)}</td>"
            for cell in row
        )

        rows_html.append(
            f"<tr>{cells}</tr>"
        )

    html = (
        '<div class="aps-table-wrapper">'
        '<table class="aps-teaching-table">'
        f'<thead><tr>{header_html}</tr></thead>'
        '<tbody>'
        + "".join(rows_html)
        + "</tbody></table></div>"
    )

    st.markdown(
        html,
        unsafe_allow_html=True,
    )

    if (
        content.get("caption")
        or content.get("caption_en")
    ):

        render_bilingual_text(
            text=content.get("caption", ""),
            text_en=content.get(
                "caption_en",
                "",
            ),
        )


# ==========================================
# 12. Image Component
# ==========================================

def render_image_content(
    content: dict,
    context: dict,
) -> None:

    asset = resolve_content_asset(
        asset_path=content["asset_path"],
    )

    st.image(
        str(asset),
        use_container_width=True,
    )

    if (
        content.get("caption")
        or content.get("caption_en")
    ):

        render_bilingual_text(
            text=content.get("caption", ""),
            text_en=content.get(
                "caption_en",
                "",
            ),
        )

# ==========================================
# 13. Formula Component
# ==========================================

def render_formula_content(
    content: dict,
    context: dict,
    
) -> None:

    st.latex(
        content["latex"]
    )

    if (
        content.get("description")
        or content.get("description_en")
    ):

        render_bilingual_text(
            text=content.get(
                "description",
                "",
            ),
            text_en=content.get(
                "description_en",
                "",
            ),
        )


# ==========================================
# 14. Mind Map Component
# ==========================================

def render_mind_map_content(
    content: dict,
    context: dict,
    
) -> None:

    root_html = (
        '<div class="aps-mind-map-root">'
        f'{safe_text(content["root"])}'
        '<div class="aps-text-en">'
        f'{safe_text(content["root_en"])}'
        '</div></div>'
    )

    branches_html = []

    for branch in content["branches"]:

        children_html = []

        for child in branch["children"]:

            children_html.append(
                '<div class="aps-mind-map-child">'
                f'{safe_text(child["name"])}'
                '<div class="aps-text-en">'
                f'{safe_text(child["name_en"])}'
                '</div></div>'
            )

        branch_html = (
            '<div class="aps-mind-map-branch">'
            '<div class="aps-mind-map-topic">'
            f'{safe_text(branch["topic"])}'
            '<div class="aps-text-en">'
            f'{safe_text(branch["topic_en"])}'
            '</div></div>'
            + "".join(children_html)
            + "</div>"
        )

        branches_html.append(branch_html)

    html = (
        '<div class="aps-mind-map">'
        + root_html
        + '<div class="aps-mind-map-branches">'
        + "".join(branches_html)
        + "</div></div>"
    )

    st.markdown(
        html,
        unsafe_allow_html=True,
    )


# ==========================================
# 15. Callout Component
# ==========================================

def render_callout_content(
    content: dict,
    context: dict,
    
) -> None:

    variant = content["variant"]

    html = (
        '<div class="aps-callout '
        f'aps-callout-{safe_text(variant)}">'
    )

    if content.get("title"):

        html += (
            '<div class="aps-callout-title">'
            f'{safe_text(content["title"])}'
            '</div>'
        )

    if content.get("title_en"):

        html += (
            '<div class="aps-text-en">'
            f'{safe_text(content["title_en"])}'
            '</div>'
        )

    html += (
        '<div class="aps-text-cn">'
        f'{safe_text(content["text"])}'
        '</div>'
    )

    if content.get("text_en"):

        html += (
            '<div class="aps-text-en">'
            f'{safe_text(content["text_en"])}'
            '</div>'
        )

    html += "</div>"

    st.markdown(
        html,
        unsafe_allow_html=True,
    )


# ==========================================
# 16. Component Dispatcher
# ==========================================

CONTENT_RENDERERS = {
    "text": render_text_content,
    "bullet_list": render_bullet_list_content,
    "cards": render_cards_content,
    "process": render_process_content,
    "table": render_table_content,
    "image": render_image_content,
    "formula": render_formula_content,
    "mind_map": render_mind_map_content,
    "callout": render_callout_content,
}


def render_slide_content(
    content: dict,
    context: dict,
    
) -> None:
    """Render a validated teaching content block."""

    validate_slide_content(content)

    content_type = content["type"]

    renderer = CONTENT_RENDERERS.get(
        content_type
    )

    if renderer is None:

        raise ValueError(
            f"Unsupported content renderer: "
            f"{content_type}"
        )

    renderer(
        content=content,
        context=context,
        
    )


def render_slide_contents(
    contents: list,
    context: dict,
    
) -> None:
    """Render all content blocks in their source order."""

    for content in contents:

        render_slide_content(
            content=content,
            context=context,
            
        )
