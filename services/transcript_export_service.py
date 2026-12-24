from models.transcript import (
    validate_transcript
)

from services.transcript_service import (
    get_transcript_table,
    build_course_index,
    get_linked_course
)

import math
import re
import unicodedata

from io import BytesIO

from openpyxl import Workbook

from openpyxl.styles import (
    Font,
    PatternFill,
    Border,
    Side,
    Alignment
)

from openpyxl.utils import get_column_letter
import os

from pathlib import Path

# ==========================================
# Excel Export Columns
# ==========================================

EXPORT_COLUMNS = [
    "ID",
    "Course Name",
    "Score",
    "Category",
    "Major Families",
    "Knowledge Domains",
    "Commonality",
    "Course Introduction",
    "Mind Map"
]

# ==========================================
# Excel Formatting Configuration
# ==========================================

CATEGORY_COLORS = {
    "General Elective": "FFFFFF",
    "Major-related Course": "DCE6F1",
    "Major Course": "FDE9D9",
    "Practical Course": "EBF1DE",
    "Graduation Project": "FAF9DF"
}

DEFAULT_CATEGORY_COLOR = "F2F2F2"

TITLE_COLOR = "DAEEF3"

HEADER_COLOR = "FFFFFF"

BORDER_COLOR = "808080"

FONT_NAME = "Calibri"

FONT_SIZE = 11

# ==========================================
# Excel File Configuration
# ==========================================

EXCEL_MIME_TYPE = (
    "application/vnd.openxmlformats-officedocument."
    "spreadsheetml.sheet"
)

EXCEL_FILE_PREFIX = "APS_Course_Analysis"

# ==========================================
# Excel Column Widths
# ==========================================

COLUMN_WIDTHS = {
    "A": 6,
    "B": 26,
    "C": 8,
    "D": 20,
    "E": 22,
    "F": 28,
    "G": 14,
    "H": 75,
    "I": 20
}


# ==========================================
# Excel Row Configuration
# ==========================================

TITLE_ROW = 1

STUDENT_INFO_ROW = 2

HEADER_ROW = 3

DATA_START_ROW = 4

MIN_ROW_HEIGHT = 24

MAX_ROW_HEIGHT = 409

LINE_HEIGHT = 15

COURSE_ROW_HEIGHT = 13.5

# ==========================================
# Format Export Value
# ==========================================

def format_export_value(value):

    if value is None:

        return "—"

    if isinstance(value, str):

        value = value.strip()

        return value if value else "—"

    return value


# ==========================================
# Format Bilingual Text
# ==========================================

def format_bilingual_text(
    name: str,
    name_en: str
) -> str:

    name = (name or "").strip()

    name_en = (name_en or "").strip()

    if name and name_en:

        return f"{name} ({name_en})"

    return name or name_en


# ==========================================
# Format Mind Map for Excel
# ==========================================

def format_mind_map_for_excel(
    mind_map: list | None
) -> str:

    if not mind_map:

        return "—"

    sections = []

    for index, module in enumerate(
        mind_map,
        start=1
    ):

        topic = format_bilingual_text(
            module.get("topic"),
            module.get("topic_en")
        )

        if not topic:

            continue

        lines = [
            f"{index}. {topic}"
        ]

        children = [
            format_bilingual_text(
                child.get("name"),
                child.get("name_en")
            )
            for child in module.get(
                "children", []
            )
        ]

        children = [
            child
            for child in children
            if child
        ]

        for child_index, child in enumerate(
            children
        ):

            prefix = (
                "└─"
                if child_index == len(children) - 1
                else "├─"
            )

            lines.append(
                f"    {prefix} {child}"
            )

        sections.append(
            "\n".join(lines)
        )

    return (
        "\n\n".join(sections)
        if sections
        else "—"
    )


# ==========================================
# Build Transcript Export Rows
# ==========================================

def build_transcript_export_rows(
    transcript: dict,
    knowledge_base_courses: list,
    commonality_map: dict | None = None,
    major_family_map: dict | None = None
) -> list:

    validate_transcript(transcript)

    # --------------------------------------
    # Build Existing Transcript Table
    # --------------------------------------

    table = get_transcript_table(
        transcript=transcript,
        knowledge_base_courses=knowledge_base_courses,
        commonality_map=commonality_map,
        major_family_map=major_family_map
    )

    # --------------------------------------
    # Build Course Index
    # --------------------------------------

    course_index = build_course_index(
        knowledge_base_courses
    )

    transcript_course_index = {
        course["course_no"]: course
        for course in transcript["courses"]
    }

    export_rows = []

    # --------------------------------------
    # Build Export Rows
    # --------------------------------------

    for row in table:

        course_no = row["Course No."]

        transcript_course = (
            transcript_course_index[course_no]
        )

        linked_course = get_linked_course(
            transcript_course=transcript_course,
            course_index=course_index
        )

        classification = transcript_course[
            "classification"
        ]

        # ----------------------------------
        # Get Primary Category
        # ----------------------------------

        primary_category = None

        if classification["status"] == "classified":

            primary_category = classification[
                "course_category"
            ].get("primary")

        # ----------------------------------
        # Format Mind Map
        # ----------------------------------

        if row["Mind Map"] == "-":

            mind_map = "-"

        elif linked_course is not None:

            mind_map = format_mind_map_for_excel(
                linked_course.get("mind_map")
            )

        else:

            mind_map = "—"

        # ----------------------------------
        # Build Excel Row
        # ----------------------------------

        export_row = {

            "ID": course_no,

            "Course Name": row["Course Name"],

            "Score": format_export_value(
                transcript_course.get("grade")
            ),

            "Category": format_export_value(
                row["Course Category"]
                if classification["status"] == "classified"
                else None
            ),

            "Major Families": format_export_value(
                row["Major Families"]
            ),

            "Knowledge Domains": format_export_value(
                row["Knowledge Domain"]
            ),

            "Commonality": format_export_value(
                row["Course Commonality"]
            ),

            "Course Introduction": format_export_value(
                row["Course Introduction"]
            ),

            "Mind Map": mind_map,

            # Internal formatting metadata
            "primary_category": primary_category
        }

        export_rows.append(export_row)

    return export_rows


# ==========================================
# Build Transcript Export Data
# ==========================================

def build_transcript_export_data(
    student: dict,
    transcript: dict,
    knowledge_base_courses: list,
    commonality_map: dict | None = None,
    major_family_map: dict | None = None
) -> dict:

    validate_transcript(transcript)

    # --------------------------------------
    # Validate Student Context
    # --------------------------------------

    if student["student_id"] != transcript["student_id"]:

        raise ValueError(
            "Student ID does not match transcript."
        )

    if student["major"] != transcript["major"]:

        raise ValueError(
            "Student major does not match transcript."
        )

    # --------------------------------------
    # Build Course Rows
    # --------------------------------------

    rows = build_transcript_export_rows(
        transcript=transcript,
        knowledge_base_courses=knowledge_base_courses,
        commonality_map=commonality_map,
        major_family_map=major_family_map
    )

    # --------------------------------------
    # Build Export Data
    # --------------------------------------

    return {

        "title": "APS Tutoring Transcript Analysis Overview",

        "student_name": student["name"],

        "student_major": student["major"],

        "course_count": len(rows),

        "columns": EXPORT_COLUMNS.copy(),

        "rows": rows
    }

# ==========================================
# Create Excel Cell Border
# ==========================================

def create_excel_border() -> Border:

    side = Side(
        style="thin",
        color=BORDER_COLOR
    )

    return Border(
        left=side,
        right=side,
        top=side,
        bottom=side
    )


# ==========================================
# Write Safe Excel Value
# ==========================================

def write_excel_value(
    cell,
    value
):

    cell.value = value

    # Prevent text from being interpreted
    # as an Excel formula or error value.

    if isinstance(value, str):

        cell.data_type = "s"


# ==========================================
# Get Course Category Fill
# ==========================================

def get_category_fill(
    primary_category: str | None
) -> PatternFill:

    color = CATEGORY_COLORS.get(
        primary_category,
        DEFAULT_CATEGORY_COLOR
    )

    return PatternFill(
        fill_type="solid",
        fgColor=color
    )


# ==========================================
# Calculate Text Display Width
# ==========================================

def calculate_text_width(
    text: str
) -> int:

    width = 0

    for character in text:

        if unicodedata.combining(character):

            continue

        character_width = (
            unicodedata.east_asian_width(
                character
            )
        )

        width += (
            2
            if character_width in ("W", "F")
            else 1
        )

    return width


# ==========================================
# Estimate Wrapped Text Lines
# ==========================================

def estimate_wrapped_lines(
    value,
    column_width: float
) -> int:

    if value is None:

        return 1

    text = str(value)

    available_width = max(
        column_width - 3,
        1
    )

    total_lines = 0

    for line in text.split("\n"):

        display_width = calculate_text_width(
            line
        )

        total_lines += max(
            1,
            math.ceil(
                display_width / available_width
            )
        )

    return total_lines


# ==========================================
# Calculate Excel Row Height
# ==========================================

def calculate_excel_row_height(
    row_data: dict
) -> float:

    max_lines = 1

    for column_index, column_name in enumerate(
        EXPORT_COLUMNS,
        start=1
    ):

        column_letter = get_column_letter(
            column_index
        )

        column_width = COLUMN_WIDTHS[
            column_letter
        ]

        value = row_data.get(
            column_name
        )

        lines = estimate_wrapped_lines(
            value=value,
            column_width=column_width
        )

        max_lines = max(
            max_lines,
            lines
        )

    estimated_height = (
        max_lines * LINE_HEIGHT + 8
    )

    return min(
        MAX_ROW_HEIGHT,
        max(
            MIN_ROW_HEIGHT,
            estimated_height
        )
    )


# ==========================================
# Format Commonality Cell
# ==========================================

def format_commonality_cell(
    cell,
    value
):

    if (
        isinstance(value, str)
        and value.strip().endswith("%")
    ):

        try:

            percentage = float(
                value.strip()[:-1]
            ) / 100

        except ValueError:

            write_excel_value(cell, value)

            return

        if (
            math.isfinite(percentage)
            and 0 <= percentage <= 1
        ):

            cell.value = percentage

            cell.number_format = "0.0%"

            return

    write_excel_value(cell, value)


# ==========================================
# Render Excel Title
# ==========================================

def render_excel_title(
    worksheet,
    export_data: dict
):

    worksheet.merge_cells("A1:I1")

    cell = worksheet["A1"]

    write_excel_value(
        cell,
        export_data["title"]
    )

    cell.font = Font(
        name=FONT_NAME,
        size=18,
        bold=True
    )

    cell.alignment = Alignment(
        horizontal="center",
        vertical="center"
    )

    for row in worksheet["A1:I1"]:

        for title_cell in row:

            title_cell.fill = PatternFill(
                fill_type="solid",
                fgColor=TITLE_COLOR
            )

            title_cell.border = (
                create_excel_border()
            )

    worksheet.row_dimensions[
        TITLE_ROW
    ].height = 36


# ==========================================
# Render Student Information
# ==========================================

def render_excel_student_information(
    worksheet,
    export_data: dict
):

    worksheet.merge_cells("B2:F2")

    worksheet.merge_cells("H2:I2")

    values = {
        "A2": "Name",
        "B2": export_data["student_name"],
        "G2": "Major",
        "H2": export_data["student_major"]
    }

    for coordinate, value in values.items():

        cell = worksheet[coordinate]

        write_excel_value(cell, value)

        cell.font = Font(
            name=FONT_NAME,
            size=FONT_SIZE,
            bold=True
        )

        cell.alignment = Alignment(
            horizontal="center",
            vertical="center",
            wrap_text=True
        )

    for row in worksheet["A2:I2"]:

        for cell in row:

            cell.border = create_excel_border()

    worksheet.row_dimensions[
        STUDENT_INFO_ROW
    ].height = 28


# ==========================================
# Render Excel Column Headers
# ==========================================

def render_excel_headers(
    worksheet
):

    for column_index, column_name in enumerate(
        EXPORT_COLUMNS,
        start=1
    ):

        cell = worksheet.cell(
            row=HEADER_ROW,
            column=column_index,
            value=column_name
        )

        cell.font = Font(
            name=FONT_NAME,
            size=FONT_SIZE,
            bold=True
        )

        cell.fill = PatternFill(
            fill_type="solid",
            fgColor=HEADER_COLOR
        )

        cell.border = create_excel_border()

        cell.alignment = Alignment(
            horizontal="center",
            vertical="center",
            wrap_text=True
        )

    worksheet.row_dimensions[
        HEADER_ROW
    ].height = 30


# ==========================================
# Render Individual Course Row
# ==========================================

def render_excel_course_row(
    worksheet,
    row_number: int,
    row_data: dict
):

    fill = get_category_fill(
        row_data.get("primary_category")
    )

    for column_index, column_name in enumerate(
        EXPORT_COLUMNS,
        start=1
    ):

        value = row_data.get(
            column_name
        )

        cell = worksheet.cell(
            row=row_number,
            column=column_index
        )

        # ----------------------------------
        # Write Cell Value
        # ----------------------------------

        if column_name == "Commonality":

            format_commonality_cell(
                cell=cell,
                value=value
            )

        else:

            write_excel_value(
                cell,
                value
            )

        # ----------------------------------
        # Apply Cell Style
        # ----------------------------------

        cell.fill = fill

        cell.font = Font(
            name=FONT_NAME,
            size=FONT_SIZE
        )

        cell.border = create_excel_border()

        # ----------------------------------
        # Apply Cell Alignment
        # ----------------------------------

        if column_name in (
            "ID",
            "Score",
            "Category",
            "Commonality"
        ):

            horizontal = "center"

            vertical = "center"

        elif column_name in (
            "Course Introduction",
            "Mind Map"
        ):

            horizontal = "left"

            vertical = "top"

        else:

            horizontal = "left"

            vertical = "center"

        cell.alignment = Alignment(
            horizontal=horizontal,
            vertical=vertical,
            wrap_text=True
        )

    # --------------------------------------
    # Apply Dynamic Row Height
    # --------------------------------------

    worksheet.row_dimensions[
        row_number
    ].height = COURSE_ROW_HEIGHT


# ==========================================
# Configure Excel Worksheet
# ==========================================

def configure_excel_worksheet(
    worksheet,
    course_count: int
):

    # --------------------------------------
    # Column Widths
    # --------------------------------------

    for column, width in COLUMN_WIDTHS.items():

        worksheet.column_dimensions[
            column
        ].width = width

    # --------------------------------------
    # Freeze Headers and Course Information
    # --------------------------------------

    worksheet.freeze_panes = None

    worksheet.sheet_view.showGridLines = False

    worksheet.sheet_view.zoomScale = 100

    # --------------------------------------
    # Auto Filter
    # --------------------------------------

    last_row = HEADER_ROW + course_count

    worksheet.auto_filter.ref = (
        f"A3:I{last_row}"
    )

    # --------------------------------------
    # Print Configuration
    # --------------------------------------

    worksheet.page_setup.orientation = (
        worksheet.ORIENTATION_LANDSCAPE
    )

    worksheet.page_setup.paperSize = (
        worksheet.PAPERSIZE_A3
    )

    worksheet.page_setup.fitToWidth = 1

    worksheet.page_setup.fitToHeight = 0

    worksheet.sheet_properties.pageSetUpPr.fitToPage = True

    worksheet.print_title_rows = "1:3"

    worksheet.print_area = (
        f"A1:I{last_row}"
    )


# ==========================================
# Build Formatted Excel Workbook
# ==========================================

def build_excel_workbook(
    export_data: dict
) -> Workbook:

    workbook = Workbook()

    worksheet = workbook.active

    worksheet.title = "Overview"

    # --------------------------------------
    # Render Header Sections
    # --------------------------------------

    render_excel_title(
        worksheet=worksheet,
        export_data=export_data
    )

    render_excel_student_information(
        worksheet=worksheet,
        export_data=export_data
    )

    render_excel_headers(
        worksheet=worksheet
    )

    # --------------------------------------
    # Render Course Rows
    # --------------------------------------

    for row_number, row_data in enumerate(
        export_data["rows"],
        start=DATA_START_ROW
    ):

        render_excel_course_row(
            worksheet=worksheet,
            row_number=row_number,
            row_data=row_data
        )

    # --------------------------------------
    # Configure Worksheet
    # --------------------------------------

    configure_excel_worksheet(
        worksheet=worksheet,
        course_count=len(export_data["rows"])
    )

    return workbook

# ==========================================
# Build Excel File Name
# ==========================================

def build_excel_filename(
    student_name: str
) -> str:

    safe_name = re.sub(
        r'[<>:"/\\|?*\x00-\x1f]',
        "_",
        student_name.strip()
    )

    safe_name = safe_name.strip(" .")

    if not safe_name:

        safe_name = "Student"

    return (
        f"{EXCEL_FILE_PREFIX}_"
        f"{safe_name}.xlsx"
    )


# ==========================================
# Convert Workbook to Bytes
# ==========================================

def workbook_to_bytes(
    workbook: Workbook
) -> bytes:

    with BytesIO() as buffer:

        workbook.save(buffer)

        return buffer.getvalue()


# ==========================================
# Export Transcript to Excel
# ==========================================

def export_transcript_to_excel(
    student: dict,
    transcript: dict,
    knowledge_base_courses: list,
    commonality_map: dict | None = None,
    major_family_map: dict | None = None
) -> dict:

    # --------------------------------------
    # Build Export Data
    # --------------------------------------

    export_data = build_transcript_export_data(
        student=student,
        transcript=transcript,
        knowledge_base_courses=knowledge_base_courses,
        commonality_map=commonality_map,
        major_family_map=major_family_map
    )

    # --------------------------------------
    # Validate Export Data
    # --------------------------------------

    if not export_data["rows"]:

        raise ValueError(
            "当前成绩单没有可导出的课程。"
        )

    # --------------------------------------
    # Build Excel Workbook
    # --------------------------------------

    workbook = build_excel_workbook(
        export_data=export_data
    )

    # --------------------------------------
    # Convert Workbook to Binary Data
    # --------------------------------------

    try:

        excel_bytes = workbook_to_bytes(
            workbook
        )

    finally:

        workbook.close()

    # --------------------------------------
    # Build Export File Name
    # --------------------------------------

    filename = build_excel_filename(
        student_name=export_data["student_name"]
    )

    # --------------------------------------
    # Return Export Result
    # --------------------------------------

    return {
        "filename": filename,
        "data": excel_bytes,
        "mime_type": EXCEL_MIME_TYPE,
        "course_count": export_data["course_count"],
        "file_size": len(excel_bytes)
    }

# ==========================================
# Open Student Folder
# ==========================================

def open_student_folder(
    folder_path: str | Path
):

    folder_path = Path(folder_path).resolve()

    if not folder_path.is_dir():

        raise FileNotFoundError(
            f"学生文件夹不存在：{folder_path}"
        )

    os.startfile(str(folder_path))


# ==========================================
# Save Transcript Excel to Student Folder
# ==========================================

def save_transcript_excel(
    student: dict,
    transcript: dict,
    knowledge_base_courses: list,
    commonality_map: dict | None = None,
    major_family_map: dict | None = None
) -> dict:

    # --------------------------------------
    # Get Student Folder
    # --------------------------------------

    folder_path = student.get("folder_path")

    if not folder_path:

        raise ValueError(
            "未找到学生文件夹路径。"
        )

    student_folder = Path(
        folder_path
    ).resolve()

    if not student_folder.is_dir():

        raise FileNotFoundError(
            f"学生文件夹不存在：{student_folder}"
        )

    # --------------------------------------
    # Generate Excel File
    # --------------------------------------

    export_result = export_transcript_to_excel(
        student=student,
        transcript=transcript,
        knowledge_base_courses=knowledge_base_courses,
        commonality_map=commonality_map,
        major_family_map=major_family_map
    )

    # --------------------------------------
    # Build Output File Path
    # --------------------------------------

    file_path = student_folder / (
        export_result["filename"]
    )

    # --------------------------------------
    # Save Excel File
    # --------------------------------------

    with file_path.open("wb") as file:

        file.write(
            export_result["data"]
        )

    # --------------------------------------
    # Return Save Result
    # --------------------------------------

    return {
        "filename": export_result["filename"],
        "file_path": str(file_path),
        "folder_path": str(student_folder),
        "course_count": export_result["course_count"],
        "file_size": export_result["file_size"]
    }