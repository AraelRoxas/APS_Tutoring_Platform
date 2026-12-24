
import os
from datetime import datetime
from copy import copy, deepcopy
from pathlib import Path
from io import BytesIO
from tempfile import NamedTemporaryFile

from openpyxl import load_workbook
from utils.tutoring_pdf_renderer import (
    render_tutoring_summary_pdf,
)

from models.tutoring_session import (
    FEEDBACK_SCORE_FIELDS,
    get_phase_name,
    validate_feedback,
    validate_tutoring_session,
)

from services.tutoring_summary_service import (
    SUMMARY_FIELDS,
    get_assessment_summary,
    get_previous_homework,
    get_homework_review_statistics,
)

from repositories.student_repository import (
    validate_student_directory,
    load_student,
)

from repositories.tutoring_repository import (
    TUTORING_LOCK,
    load_tutoring_session,
    get_session_report_directory,
    validate_storage_path,
    validate_report_reference,
    update_tutoring_session_outputs,
)

# ==========================================
# 1. Constants
# ==========================================

PROJECT_ROOT = Path(__file__).resolve().parents[1]

FEEDBACK_EXCEL_TEMPLATE_PATH = (
    PROJECT_ROOT
    / "assets"
    / "templates"
    / "tutoring_feedback_template.xlsx"
)

FEEDBACK_EXCEL_SHEET_NAME = "Sheet1"

FEEDBACK_EXCEL_SCORE_ROWS = {
    "basic_knowledge": 6,
    "language_expression": 7,
    "knowledge_accuracy": 8,
    "knowledge_analysis": 9,
    "interaction": 10,
    "attentiveness": 11,
}

FEEDBACK_EXCEL_CHECK_MARK = "✓"

REPORT_CONFIG = {

    "feedback_excel": {

        "filename": "feedback.xlsx",

        "download_suffix": "APS专业辅导反馈表.xlsx",

        "mime": (
            "application/vnd.openxmlformats-"
            "officedocument.spreadsheetml.sheet"
        ),

    },

    "summary_pdf": {

        "filename": "summary.pdf",

        "download_suffix": "APS专业辅导学习报告.pdf",

        "mime": "application/pdf",

    },

}

COURSE_REPORT_FIELDS = (
    "course_no",
    "course_name",
    "preparation_status",
    "assessment_language",
    "comment",
)

KNOWLEDGE_REPORT_FIELDS = (
    *COURSE_REPORT_FIELDS,
    "topic",
    "topic_en",
    "knowledge_point",
    "knowledge_point_en",
)

HOMEWORK_REVIEW_REPORT_FIELDS = (
    "source_session_number",
    "content",
    "reviewed",
    "status",
    "comment",
)


# ==========================================
# 2. Validate Report Source
# ==========================================

def validate_report_source(
    student: dict,
    session: dict
) -> None:

    if not isinstance(student, dict):

        raise ValueError(
            "Student must be a dictionary."
        )

    validate_tutoring_session(session)

    if student.get("student_id") != session["student_id"]:

        raise ValueError(
            "Session student ID does not match."
        )

    for field in ("name", "major"):

        value = student.get(field)

        if (
            not isinstance(value, str)
            or not value.strip()
        ):

            raise ValueError(
                f"Invalid student {field}."
            )



# ==========================================
# 3. Get Session Date
# ==========================================

def get_report_session_date(
    session: dict
) -> str:

    started_at = session[
        "session_info"
    ]["started_at"]

    timestamp = datetime.fromisoformat(
        started_at.replace("Z", "+00:00")
    )

    return timestamp.astimezone().strftime(
        "%d.%m.%y"
    )



# ==========================================
# 4. Get Common Report Context
# ==========================================

def get_report_context(
    student: dict,
    session: dict
) -> dict:

    validate_report_source(
        student=student,
        session=session,
    )

    session_info = session[
        "session_info"
    ]

    session_number = session_info[
        "session_number"
    ]

    phase = session_info["phase"]

    return {

        "student_name": student["name"].strip(),

        "student_major": student["major"].strip(),

        "student_code": student.get(
            "student_code"
        ),

        "session_number": session_number,

        "session_date": get_report_session_date(
            session
        ),

        "phase": phase,

        "phase_name": get_phase_name(
            phase
        ),

        "title": (
            f"{student['name'].strip()}"
            f"第{session_number}次APS专业辅导"
        ),

    }


# ==========================================
# 5. Get Company Feedback Excel Context
# ==========================================

def get_feedback_excel_context(
    student: dict,
    session: dict
) -> dict:

    context = get_report_context(
        student=student,
        session=session,
    )

    feedback = session["feedback"]

    # Allow incomplete company feedback.

    validate_feedback(
        feedback=feedback,
        require_complete=False,
    )

    return {

        **context,

        "scores": {

            field: feedback[field]

            for field in FEEDBACK_SCORE_FIELDS

        },

        "overall_score": feedback[
            "overall_score"
        ],

        "recommendations": feedback[
            "recommendations"
        ].strip(),

    }


# ==========================================
# 6. Extract Public Assessment Records
# ==========================================

def extract_report_records(
    records: list,
    fields: tuple
) -> list:

    return [

        {
            field: deepcopy(record[field])

            for field in fields
        }

        for record in records

    ]


# ==========================================
# 7. Get Student Assessment Report Context
# ==========================================

def get_student_assessment_context(
    session: dict
) -> dict:

    assessment_summary = (
        get_assessment_summary(session)
    )

    return {

        "statistics": deepcopy(
            assessment_summary["statistics"]
        ),

        "course_assessments": (
            extract_report_records(

                records=assessment_summary[
                    "latest_course_assessments"
                ],

                fields=COURSE_REPORT_FIELDS,

            )
        ),

        "knowledge_assessments": (
            extract_report_records(

                records=assessment_summary[
                    "latest_knowledge_assessments"
                ],

                fields=KNOWLEDGE_REPORT_FIELDS,

            )
        ),

        "course_status_distribution": deepcopy(
            assessment_summary[
                "course_status_distribution"
            ]
        ),

        "knowledge_status_distribution": deepcopy(
            assessment_summary[
                "knowledge_status_distribution"
            ]
        ),

        "courses_requiring_attention": (
            extract_report_records(

                records=assessment_summary[
                    "courses_requiring_attention"
                ],

                fields=COURSE_REPORT_FIELDS,

            )
        ),

        "knowledge_requiring_attention": (
            extract_report_records(

                records=assessment_summary[
                    "knowledge_requiring_attention"
                ],

                fields=KNOWLEDGE_REPORT_FIELDS,

            )
        ),

    }


# ==========================================
# 8. Get Student Homework Report Context
# ==========================================

def get_student_homework_context(
    student: dict,
    session: dict
) -> dict:

    previous_homework = get_previous_homework(
        student=student,
        session=session,
    )

    homework_statistics = (
        get_homework_review_statistics(

            student=student,

            session=session,

        )
    )

    homework = session["homework"]

    return {

        "previous_homework": (
            extract_report_records(

                records=previous_homework,

                fields=HOMEWORK_REVIEW_REPORT_FIELDS,

            )
        ),

        "homework_review_statistics": (
            deepcopy(homework_statistics)
        ),

        "tasks": [

            {
                "content": task["content"]
            }

            for task in homework["tasks"]

        ],

        "precautions": homework[
            "precautions"
        ],

        "next_session_plan": homework[
            "next_session_plan"
        ],

    }


# ==========================================
# 9. Get Student Summary PDF Context
# ==========================================

def get_summary_pdf_context(
    student: dict,
    session: dict
) -> dict:

    context = get_report_context(
        student=student,
        session=session,
    )

    return {

        **context,

        "assessment_summary": (
            get_student_assessment_context(
                session
            )
        ),

        "summary": {

            field: session["summary"][field]

            for field in SUMMARY_FIELDS

        },

        "homework": (
            get_student_homework_context(

                student=student,

                session=session,

            )
        ),

    }


# ==========================================
# 10. Validate Feedback Excel Template
# ==========================================

def validate_feedback_excel_template(
    worksheet
) -> None:

    required_merged_ranges = {

        "B2:C2",
        "E2:F2",
        "B3:C3",
        "E3:F3",
        "C12:F12",
        "C13:F20",

    }

    existing_merged_ranges = {

        str(cell_range)

        for cell_range in worksheet.merged_cells.ranges

    }

    missing_ranges = (
        required_merged_ranges
        - existing_merged_ranges
    )

    if missing_ranges:

        raise ValueError(
            "Invalid feedback Excel template. "
            f"Missing merged ranges: "
            f"{sorted(missing_ranges)}"
        )


# ==========================================
# 11. Fill Feedback Excel Information
# ==========================================

def fill_feedback_excel_information(
    worksheet,
    context: dict,
    teacher_name: str | None = None,
) -> None:

    worksheet["B2"] = context["student_name"]
    worksheet["B2"].data_type = "s"

    worksheet["E2"] = context["student_major"]
    worksheet["E2"].data_type = "s"

    worksheet["B3"] = datetime.strptime(
        context["session_date"],
        "%d.%m.%y",
    ).date()

    worksheet["B3"].number_format = "dd.mm.yy"

    # Preserve the teacher name in the template
    # unless another name is explicitly provided.

    if teacher_name is not None:

        if (
            not isinstance(teacher_name, str)
            or not teacher_name.strip()
        ):

            raise ValueError(
                "Invalid teacher name."
            )

        worksheet["E3"] = teacher_name.strip()
        worksheet["E3"].data_type = "s"




# ==========================================
# 12. Fill Feedback Excel Scores
# ==========================================

def fill_feedback_excel_scores(
    worksheet,
    context: dict,
) -> None:

    scores = context["scores"]

    for field, row in FEEDBACK_EXCEL_SCORE_ROWS.items():

        score = scores[field]

        # Clear previous score marks.

        for column in range(2, 7):

            worksheet.cell(
                row=row,
                column=column,
            ).value = None

        # Leave unscored items empty.

        if score is None:

            continue

        if type(score) is not int or not 1 <= score <= 5:

            raise ValueError(
                f"Invalid feedback score: {field}"
            )

        # Select the corresponding score cell.

        cell = worksheet.cell(
            row=row,
            column=score + 1,
        )

        cell.value = FEEDBACK_EXCEL_CHECK_MARK

        # Ensure the check mark is visible.

        font = copy(cell.font)

        font.name = "Segoe UI Symbol"
        font.size = 12
        font.bold = True
        font.color = "FF000000"

        cell.font = font

        # Center the check mark.

        alignment = copy(cell.alignment)

        alignment.horizontal = "center"
        alignment.vertical = "center"

        cell.alignment = alignment

        # Debug output.

        print(
            f"[Feedback Excel] "
            f"{field}: {score} -> {cell.coordinate}, "
            f"value={cell.value}"
        )

    worksheet["C12"] = context["overall_score"]



# ==========================================
# 13. Fill Feedback Excel Recommendations
# ==========================================

def fill_feedback_excel_recommendations(
    worksheet,
    context: dict,
) -> None:

    worksheet["C13"] = context[
        "recommendations"
    ]

    worksheet["C13"].data_type = "s"


# ==========================================
# 14. Generate Company Feedback Excel
# ==========================================

def generate_feedback_excel(
    student: dict,
    session: dict,
    teacher_name: str | None = None,
) -> bytes:

    # Extract and validate report data.

    context = get_feedback_excel_context(
        student=student,
        session=session,
    )

    # Validate the template file.

    if not FEEDBACK_EXCEL_TEMPLATE_PATH.is_file():

        raise FileNotFoundError(
            "Feedback Excel template does not exist: "
            f"{FEEDBACK_EXCEL_TEMPLATE_PATH}"
        )

    # Load a new copy of the original template.

    workbook = load_workbook(
        FEEDBACK_EXCEL_TEMPLATE_PATH
    )

    try:

        if FEEDBACK_EXCEL_SHEET_NAME not in workbook.sheetnames:

            raise ValueError(
                "Feedback Excel worksheet does not exist: "
                f"{FEEDBACK_EXCEL_SHEET_NAME}"
            )

        worksheet = workbook[
            FEEDBACK_EXCEL_SHEET_NAME
        ]

        validate_feedback_excel_template(
            worksheet
        )

        fill_feedback_excel_information(
            worksheet=worksheet,
            context=context,
            teacher_name=teacher_name,
        )

        fill_feedback_excel_scores(
            worksheet=worksheet,
            context=context,
        )

        fill_feedback_excel_recommendations(
            worksheet=worksheet,
            context=context,
        )

        # Generate the Excel file in memory.

        with BytesIO() as buffer:

            workbook.save(buffer)

            return buffer.getvalue()

    finally:

        workbook.close()

# ==========================================
# 15. Generate Student Summary PDF
# ==========================================

def generate_summary_pdf(
    student: dict,
    session: dict,
) -> bytes:

    context = get_summary_pdf_context(
        student=student,
        session=session,
    )

    return render_tutoring_summary_pdf(
        context=context,
    )


# ==========================================
# 16. Get Report Configuration
# ==========================================

def get_report_config(
    report_type: str,
) -> dict:

    if report_type not in REPORT_CONFIG:

        raise ValueError(
            f"Unsupported report type: {report_type}"
        )

    return deepcopy(
        REPORT_CONFIG[report_type]
    )


# ==========================================
# 17. Load Saved Report Source
# ==========================================

def load_report_source(
    student: dict,
    session_number: int,
) -> tuple:

    student_dir = validate_student_directory(
        student
    )

    current_student = load_student(
        student_dir
    )

    session = load_tutoring_session(
        student=current_student,
        session_number=session_number,
    )

    if session is None:

        raise FileNotFoundError(
            "Tutoring session does not exist."
        )

    validate_report_source(
        student=current_student,
        session=session,
    )

    return current_student, session



# ==========================================
# 18. Get Report File Path
# ==========================================

def get_session_report_path(
    student: dict,
    session_number: int,
    report_type: str,
    create: bool = False,
) -> Path:

    config = get_report_config(
        report_type
    )

    report_dir = get_session_report_directory(
        student=student,
        session_number=session_number,
        create=create,
    )

    if report_type == "feedback_excel":

        filename = get_report_download_filename(
            student=student,
            session_number=session_number,
            report_type=report_type,
        )

    else:

        filename = config["filename"]

    report_path = report_dir / filename

    return validate_storage_path(
        path=report_path,
        parent=report_dir,
    )



# ==========================================
# 19. Write Report File
# ==========================================

def write_report_file(
    report_path: Path,
    content: bytes,
) -> None:

    if (
        not isinstance(content, bytes)
        or not content
    ):

        raise ValueError(
            "Report content cannot be empty."
        )

    temporary_path = None

    try:

        with NamedTemporaryFile(
            mode="wb",
            dir=report_path.parent,
            prefix=".report_",
            suffix=".tmp",
            delete=False,
        ) as temporary_file:

            temporary_path = Path(
                temporary_file.name
            )

            temporary_file.write(
                content
            )

        # Replace the target only after
        # the temporary file is fully written.

        temporary_path.replace(
            report_path
        )

    finally:

        if temporary_path is not None:

            temporary_path.unlink(
                missing_ok=True
            )



# ==========================================
# 20. Get Report Download Filename
# ==========================================

def get_report_download_filename(
    student: dict,
    session_number: int,
    report_type: str,
) -> str:

    config = get_report_config(
        report_type
    )

    student_name = student["name"].strip()

    invalid_characters = '<>:"/\\|?*'

    safe_name = "".join(
        "_"
        if (
            character in invalid_characters
            or ord(character) < 32
        )
        else character
        for character in student_name
    ).strip(" .")

    safe_name = safe_name or "学生"
    
    if report_type == "feedback_excel":

        return (
            f"专业面试辅导反馈表"
            f"({safe_name})"
            f"{session_number}.xlsx"
        )

    return (
        f"{safe_name}_"
        f"第{session_number}次"
        f"{config['download_suffix']}"
    )



# ==========================================
# 21. Save Session Report
# ==========================================

def save_session_report(
    student: dict,
    session_number: int,
    report_type: str,
    teacher_name: str | None = None,
) -> dict:

    with TUTORING_LOCK:

        config = get_report_config(
            report_type
        )

        current_student, session = (
            load_report_source(

                student=student,

                session_number=session_number,

            )
        )

        # Generate the report from saved data.

        if report_type == "feedback_excel":

            content = generate_feedback_excel(

                student=current_student,

                session=session,

                teacher_name=teacher_name,

            )

        else:

            content = generate_summary_pdf(

                student=current_student,

                session=session,

            )

        # Create the report directory only
        # after successful report generation.

        report_path = get_session_report_path(

            student=current_student,

            session_number=session_number,

            report_type=report_type,

            create=True,

        )

        student_dir = validate_student_directory(
            current_student
        )

        reference = (
            report_path
            .relative_to(student_dir)
            .as_posix()
        )

        validate_report_reference(

            student=current_student,

            session_number=session_number,

            field=report_type,

            reference=reference,

        )

        # Preserve the previous file in case
        # registering the new output fails.

        previous_content = (

            report_path.read_bytes()

            if report_path.is_file()

            else None

        )

        write_report_file(

            report_path=report_path,

            content=content,

        )

        try:

            saved_session = (
                update_tutoring_session_outputs(

                    student=current_student,

                    session_number=session_number,

                    outputs={
                        report_type: reference
                    },

                )
            )

        except Exception:

            # Restore the previous report if
            # updating the session record fails.

            if previous_content is not None:

                write_report_file(

                    report_path=report_path,

                    content=previous_content,

                )

            else:

                report_path.unlink(
                    missing_ok=True
                )

            raise

        return {

            "session": saved_session,

            "report_type": report_type,

            "reference": reference,

            "filename": (
                get_report_download_filename(

                    student=current_student,

                    session_number=session_number,

                    report_type=report_type,

                )
            ),

            "mime": config["mime"],

            "content": content,

            "size_bytes": len(content),

        }


# ==========================================
# 22. Save Company Feedback Excel
# ==========================================

def save_feedback_excel(
    student: dict,
    session_number: int,
    teacher_name: str | None = None,
) -> dict:

    return save_session_report(

        student=student,

        session_number=session_number,

        report_type="feedback_excel",

        teacher_name=teacher_name,

    )


# ==========================================
# 23. Save Student Summary PDF
# ==========================================

def save_summary_pdf(
    student: dict,
    session_number: int,
) -> dict:

    return save_session_report(

        student=student,

        session_number=session_number,

        report_type="summary_pdf",

    )


# ==========================================
# 24. Get Session Report Status
# ==========================================

def get_session_report_status(
    student: dict,
    session_number: int,
) -> dict:

    with TUTORING_LOCK:

        current_student, session = (
            load_report_source(

                student=student,

                session_number=session_number,

            )
        )

        student_dir = validate_student_directory(
            current_student
        )

        status = {}

        for report_type in REPORT_CONFIG:

            reference = session[
                "outputs"
            ][report_type]

            exists = False

            size_bytes = None

            if reference is not None:

                validate_report_reference(

                    student=current_student,

                    session_number=session_number,

                    field=report_type,

                    reference=reference,

                )

                report_path = (
                    student_dir
                    / reference
                )

                exists = report_path.is_file()

                if exists:

                    size_bytes = (
                        report_path.stat().st_size
                    )

            status[report_type] = {

                "registered": reference is not None,

                "exists": exists,

                "reference": reference,

                "size_bytes": size_bytes,

                "filename": (
                    get_report_download_filename(

                        student=current_student,

                        session_number=session_number,

                        report_type=report_type,

                    )
                ),

            }

        return status


# ==========================================
# 25. Load Session Report
# ==========================================

def load_session_report(
    student: dict,
    session_number: int,
    report_type: str,
) -> dict:

    with TUTORING_LOCK:

        config = get_report_config(
            report_type
        )

        current_student, session = (
            load_report_source(

                student=student,

                session_number=session_number,

            )
        )

        reference = session[
            "outputs"
        ][report_type]

        if reference is None:

            raise FileNotFoundError(
                "The report has not been generated."
            )

        validate_report_reference(

            student=current_student,

            session_number=session_number,

            field=report_type,

            reference=reference,

            require_exists=True,

        )

        student_dir = validate_student_directory(
            current_student
        )

        report_path = (
            student_dir
            / reference
        )

        content = report_path.read_bytes()

        return {

            "report_type": report_type,

            "reference": reference,

            "filename": (
                get_report_download_filename(

                    student=current_student,

                    session_number=session_number,

                    report_type=report_type,

                )
            ),

            "mime": config["mime"],

            "content": content,

            "size_bytes": len(content),

        }


# ==========================================
# 26. Open Session Report Directory
# ==========================================

def open_session_report_directory(
    student: dict,
    session_number: int,
) -> None:

    with TUTORING_LOCK:

        current_student, _ = load_report_source(

            student=student,

            session_number=session_number,

        )

        report_directory = get_session_report_directory(

            student=current_student,

            session_number=session_number,

            create=False,

        )

        if not report_directory.is_dir():

            raise FileNotFoundError(
                "The report directory does not exist."
            )

        report_directory = report_directory.resolve()

    if os.name != "nt":

        raise OSError(
            "Opening the report directory is only "
            "supported on Windows."
        )

    os.startfile(str(report_directory))
