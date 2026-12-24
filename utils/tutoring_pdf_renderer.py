
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont

from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    LongTable,
)

from reportlab.graphics.shapes import (
    Drawing,
    Rect,
    String,
)


# ==========================================
# 1. Visual Configuration
# ==========================================

FONT_NAME = "STSong-Light"

PAGE_WIDTH, PAGE_HEIGHT = A4

PAGE_MARGIN = 18 * mm

CONTENT_WIDTH = (
    PAGE_WIDTH - PAGE_MARGIN * 2 - 12
)

PRIMARY_COLOR = colors.HexColor("#2563EB")
TEXT_COLOR = colors.HexColor("#17243A")
SECONDARY_COLOR = colors.HexColor("#64748B")
BACKGROUND_COLOR = colors.HexColor("#F5F7FB")
BORDER_COLOR = colors.HexColor("#E2E8F0")

STATUS_LABELS = {
    "not_prepared": "未准备",
    "prepared": "已准备",
    "needs_improvement": "待优化",
    "prepared_cn": "已中文准备",
    "prepared_foreign": "已外语准备",
}

STATUS_COLORS = {
    "not_prepared": "#DC2626",
    "prepared": "#2563EB",
    "needs_improvement": "#D97706",
    "prepared_cn": "#16A34A",
    "prepared_foreign": "#047857",
}

HOMEWORK_STATUS_LABELS = {
    None: "未检查",
    "pending": "未完成",
    "partial": "部分完成",
    "completed": "已完成",
}

LANGUAGE_LABELS = {
    "zh": "中文",
    "en": "英语",
    "de": "德语",
}

SUMMARY_LABELS = {
    "overall_performance": "整体表现",
    "strengths": "学生优势",
    "weaknesses": "存在不足",
    "improvement_suggestions": "改进建议",
}


# ==========================================
# 2. Register PDF Fonts
# ==========================================

def register_pdf_fonts() -> None:

    if FONT_NAME not in (
        pdfmetrics.getRegisteredFontNames()
    ):

        pdfmetrics.registerFont(
            UnicodeCIDFont(FONT_NAME)
        )


# ==========================================
# 3. Create PDF Styles
# ==========================================

def create_pdf_styles() -> dict:

    base = ParagraphStyle(
        name="Base",
        fontName=FONT_NAME,
        fontSize=10.5,
        leading=16,
        textColor=TEXT_COLOR,
        wordWrap="CJK",
        splitLongWords=True,
        spaceAfter=5,
    )

    return {

        "body": base,

        "title": ParagraphStyle(
            name="Title",
            parent=base,
            fontSize=22,
            leading=30,
            spaceAfter=5,
        ),

        "subtitle": ParagraphStyle(
            name="Subtitle",
            parent=base,
            fontSize=10,
            leading=15,
            textColor=SECONDARY_COLOR,
        ),

        "section": ParagraphStyle(
            name="Section",
            parent=base,
            fontSize=14,
            leading=21,
            textColor=PRIMARY_COLOR,
            spaceBefore=14,
            spaceAfter=2,
            keepWithNext=True,
        ),

        "section_en": ParagraphStyle(
            name="SectionEnglish",
            parent=base,
            fontSize=9,
            leading=13,
            textColor=SECONDARY_COLOR,
            spaceAfter=8,
            keepWithNext=True,
        ),

        "heading": ParagraphStyle(
            name="Heading",
            parent=base,
            fontSize=11,
            leading=17,
            spaceBefore=7,
            spaceAfter=4,
            keepWithNext=True,
        ),

        "caption": ParagraphStyle(
            name="Caption",
            parent=base,
            fontSize=9,
            leading=14,
            textColor=SECONDARY_COLOR,
        ),

        "table": ParagraphStyle(
            name="Table",
            parent=base,
            fontSize=9.5,
            leading=14,
            spaceAfter=0,
        ),

        "table_header": ParagraphStyle(
            name="TableHeader",
            parent=base,
            fontSize=9.5,
            leading=14,
            textColor=colors.white,
            spaceAfter=0,
        ),

        "metric": ParagraphStyle(
            name="Metric",
            parent=base,
            fontSize=20,
            leading=27,
            textColor=PRIMARY_COLOR,
            spaceAfter=0,
        ),

    }


# ==========================================
# 4. Create Safe Paragraph
# ==========================================

def make_paragraph(
    value,
    style,
) -> Paragraph:

    text = "" if value is None else str(value)

    text = text.replace(
        "\r\n", "\n"
    ).replace(
        "\r", "\n"
    )

    text = escape(text).replace(
        "\n", "<br/>"
    )

    return Paragraph(
        text or " ",
        style,
    )


# ==========================================
# 5. Append Section Heading
# ==========================================

def append_section_heading(
    story: list,
    styles: dict,
    number: str,
    title: str,
    title_en: str,
) -> None:

    story.append(
        make_paragraph(
            f"{number}  {title}",
            styles["section"],
        )
    )

    story.append(
        make_paragraph(
            title_en,
            styles["section_en"],
        )
    )


# ==========================================
# 6. Create Data Table
# ==========================================

def create_data_table(
    headers: list,
    rows: list,
    widths: list,
    styles: dict,
) -> LongTable:

    data = [

        [
            make_paragraph(
                header,
                styles["table_header"],
            )

            for header in headers
        ]

    ]

    for row in rows:

        data.append([

            make_paragraph(
                value,
                styles["table"],
            )

            for value in row

        ])

    table = LongTable(
        data,
        colWidths=widths,
        repeatRows=1,
        splitByRow=1,
        splitInRow=1,
        hAlign="LEFT",
    )

    table.setStyle(TableStyle([

        (
            "BACKGROUND",
            (0, 0), (-1, 0),
            PRIMARY_COLOR,
        ),

        (
            "ROWBACKGROUNDS",
            (0, 1), (-1, -1),
            [
                colors.white,
                BACKGROUND_COLOR,
            ],
        ),

        (
            "VALIGN",
            (0, 0), (-1, -1),
            "TOP",
        ),

        (
            "LINEBELOW",
            (0, 0), (-1, -1),
            0.4,
            BORDER_COLOR,
        ),

        (
            "LEFTPADDING",
            (0, 0), (-1, -1),
            8,
        ),

        (
            "RIGHTPADDING",
            (0, 0), (-1, -1),
            8,
        ),

        (
            "TOPPADDING",
            (0, 0), (-1, -1),
            7,
        ),

        (
            "BOTTOMPADDING",
            (0, 0), (-1, -1),
            7,
        ),

    ]))

    return table


# ==========================================
# 7. Create Metric Cards
# ==========================================

def create_metric_cards(
    metrics: list,
    styles: dict,
) -> Table:

    cells = []

    for label, value in metrics:

        cells.append([

            make_paragraph(
                label,
                styles["caption"],
            ),

            make_paragraph(
                value,
                styles["metric"],
            ),

        ])

    table = Table(
        [cells],
        colWidths=[
            CONTENT_WIDTH / len(cells)
        ] * len(cells),
    )

    table.setStyle(TableStyle([

        (
            "BACKGROUND",
            (0, 0), (-1, -1),
            BACKGROUND_COLOR,
        ),

        (
            "VALIGN",
            (0, 0), (-1, -1),
            "TOP",
        ),

        (
            "BOX",
            (0, 0), (-1, -1),
            0.5,
            BORDER_COLOR,
        ),

        (
            "INNERGRID",
            (0, 0), (-1, -1),
            0.5,
            BORDER_COLOR,
        ),

        (
            "TOPPADDING",
            (0, 0), (-1, -1),
            10,
        ),

        (
            "BOTTOMPADDING",
            (0, 0), (-1, -1),
            10,
        ),

    ]))

    return table


# ==========================================
# 8. Create Status Distribution Chart
# ==========================================

def create_status_chart(
    distribution: dict,
) -> Drawing:

    chart_height = 120

    drawing = Drawing(
        CONTENT_WIDTH,
        chart_height,
    )

    maximum = max(
        1,
        max(distribution.values(), default=0),
    )

    bar_x = 95

    bar_width = CONTENT_WIDTH - 135

    for index, status in enumerate(
        STATUS_LABELS
    ):

        value = distribution.get(
            status, 0
        )

        y = chart_height - 18 - index * 23

        drawing.add(String(
            0,
            y + 2,
            STATUS_LABELS[status],
            fontName=FONT_NAME,
            fontSize=9,
            fillColor=TEXT_COLOR,
        ))

        drawing.add(Rect(
            bar_x,
            y,
            bar_width,
            11,
            fillColor=BACKGROUND_COLOR,
            strokeColor=None,
        ))

        if value > 0:

            drawing.add(Rect(
                bar_x,
                y,
                bar_width * value / maximum,
                11,
                fillColor=colors.HexColor(
                    STATUS_COLORS[status]
                ),
                strokeColor=None,
            ))

        drawing.add(String(
            bar_x + bar_width + 10,
            y + 2,
            str(value),
            fontName=FONT_NAME,
            fontSize=9,
            fillColor=TEXT_COLOR,
        ))

    return drawing


# ==========================================
# 9. Render Report Title
# ==========================================

def render_report_title(
    story: list,
    context: dict,
    styles: dict,
) -> None:

    story.append(
        make_paragraph(
            "APS 专业辅导学习报告",
            styles["title"],
        )
    )

    story.append(
        make_paragraph(
            "APS Tutoring Progress Report",
            styles["subtitle"],
        )
    )

    story.append(
        make_paragraph(
            f"第 {context['session_number']} 次专业辅导"
            f" · {context['phase_name']}阶段",
            styles["body"],
        )
    )

    story.append(Spacer(1, 8))


# ==========================================
# 10. Render Session Information
# ==========================================

def render_session_information(
    story: list,
    context: dict,
    styles: dict,
) -> None:

    append_section_heading(
        story,
        styles,
        "01",
        "辅导基本信息",
        "Session Information",
    )

    information = [

        [
            "学生姓名",
            context["student_name"],
        ],

        [
            "学生编号",
            context["student_code"] or "—",
        ],

        [
            "学生专业",
            context["student_major"],
        ],

        [
            "辅导日期",
            context["session_date"],
        ],

        [
            "辅导阶段",
            context["phase_name"],
        ],

    ]

    story.append(
        create_data_table(
            headers=["项目", "内容"],
            rows=information,
            widths=[
                CONTENT_WIDTH * 0.25,
                CONTENT_WIDTH * 0.75,
            ],
            styles=styles,
        )
    )

    story.append(Spacer(1, 10))

    assessment = context[
        "assessment_summary"
    ]

    statistics = assessment[
        "statistics"
    ]

    metrics = [

        (
            "课程抽查",
            f"{statistics['course_assessment_count']} 次",
        ),

        (
            "知识点抽查",
            f"{statistics['knowledge_assessment_count']} 次",
        ),

        (
            "涉及课程",
            f"{statistics['total_involved_course_count']} 门",
        ),

        (
            "重点知识点",
            f"{len(assessment['knowledge_requiring_attention'])} 项",
        ),

    ]

    story.append(
        create_metric_cards(
            metrics,
            styles,
        )
    )


# ==========================================
# 11. Render Previous Homework Review
# ==========================================

def render_homework_review(
    story: list,
    context: dict,
    styles: dict,
) -> None:

    append_section_heading(
        story,
        styles,
        "02",
        "上次作业检查",
        "Homework Review",
    )

    homework = context["homework"]

    tasks = homework[
        "previous_homework"
    ]

    if not tasks:

        story.append(
            make_paragraph(
                "暂无上次课后作业记录。",
                styles["caption"],
            )
        )

        return

    statistics = homework[
        "homework_review_statistics"
    ]

    completion_rate = statistics[
        "completion_rate"
    ]

    metrics = [

        (
            "作业总数",
            statistics["total_count"],
        ),

        (
            "已完成",
            statistics["completed_count"],
        ),

        (
            "已检查",
            statistics["reviewed_count"],
        ),

        (
            "完成率",
            (
                f"{completion_rate:g}%"
                if completion_rate is not None
                else "—"
            ),
        ),

    ]

    story.append(
        create_metric_cards(
            metrics,
            styles,
        )
    )

    story.append(Spacer(1, 8))

    rows = []

    for task in tasks:

        rows.append([

            task["content"],

            HOMEWORK_STATUS_LABELS[
                task["status"]
            ],

            task["comment"] or "—",

        ])

    story.append(
        create_data_table(
            headers=[
                "作业内容",
                "完成状态",
                "评价",
            ],
            rows=rows,
            widths=[
                CONTENT_WIDTH * 0.43,
                CONTENT_WIDTH * 0.17,
                CONTENT_WIDTH * 0.40,
            ],
            styles=styles,
        )
    )


# ==========================================
# 12. Render Assessment Results
# ==========================================

def render_assessment_results(
    story: list,
    context: dict,
    styles: dict,
) -> None:

    append_section_heading(
        story,
        styles,
        "03",
        "本次抽查结果",
        "Assessment Results",
    )

    assessment = context[
        "assessment_summary"
    ]

    courses = assessment[
        "course_assessments"
    ]

    knowledge = assessment[
        "knowledge_assessments"
    ]

    if not courses and not knowledge:

        story.append(
            make_paragraph(
                "本次辅导未记录课程或知识点抽查。",
                styles["caption"],
            )
        )

        return

    story.append(
        make_paragraph(
            "重复抽查的课程和知识点仅展示最新结果。",
            styles["caption"],
        )
    )

    if courses:

        story.append(
            make_paragraph(
                "课程抽查结果",
                styles["heading"],
            )
        )

        rows = []

        for record in courses:

            rows.append([

                record["course_name"],

                STATUS_LABELS[
                    record["preparation_status"]
                ],

                LANGUAGE_LABELS[
                    record["assessment_language"]
                ],

                record["comment"] or "—",

            ])

        story.append(
            create_data_table(
                headers=[
                    "课程",
                    "备考状态",
                    "语言",
                    "评价",
                ],
                rows=rows,
                widths=[
                    CONTENT_WIDTH * 0.27,
                    CONTENT_WIDTH * 0.19,
                    CONTENT_WIDTH * 0.12,
                    CONTENT_WIDTH * 0.42,
                ],
                styles=styles,
            )
        )

        story.append(
            make_paragraph(
                "课程备考状态分布",
                styles["heading"],
            )
        )

        story.append(
            create_status_chart(
                assessment[
                    "course_status_distribution"
                ]
            )
        )

    if knowledge:

        story.append(
            make_paragraph(
                "知识点抽查结果",
                styles["heading"],
            )
        )

        rows = []

        for record in knowledge:

            rows.append([

                record["course_name"],

                (
                    f"{record['topic']}\n"
                    f"{record['knowledge_point']}\n"
                    f"{record['knowledge_point_en']}"
                ),

                (
                    STATUS_LABELS[
                        record["preparation_status"]
                    ]
                    + "\n"
                    + LANGUAGE_LABELS[
                        record["assessment_language"]
                    ]
                ),

                record["comment"] or "—",

            ])

        story.append(
            create_data_table(
                headers=[
                    "课程",
                    "知识点",
                    "备考状态",
                    "评价",
                ],
                rows=rows,
                widths=[
                    CONTENT_WIDTH * 0.20,
                    CONTENT_WIDTH * 0.35,
                    CONTENT_WIDTH * 0.18,
                    CONTENT_WIDTH * 0.27,
                ],
                styles=styles,
            )
        )

        story.append(
            make_paragraph(
                "知识点备考状态分布",
                styles["heading"],
            )
        )

        story.append(
            create_status_chart(
                assessment[
                    "knowledge_status_distribution"
                ]
            )
        )


# ==========================================
# 13. Render Review Priorities
# ==========================================

def render_review_priorities(
    story: list,
    context: dict,
    styles: dict,
) -> None:

    append_section_heading(
        story,
        styles,
        "04",
        "重点复习内容",
        "Review Priorities",
    )

    assessment = context[
        "assessment_summary"
    ]

    courses = assessment[
        "courses_requiring_attention"
    ]

    knowledge = assessment[
        "knowledge_requiring_attention"
    ]

    if not courses and not knowledge:

        story.append(
            make_paragraph(
                "暂无重点复习记录。",
                styles["caption"],
            )
        )

        return

    if courses:

        story.append(
            make_paragraph(
                "需要进一步准备的课程",
                styles["heading"],
            )
        )

        for index, record in enumerate(
            courses,
            start=1,
        ):

            story.append(
                make_paragraph(
                    f"{index}. {record['course_name']}"
                    f"（{STATUS_LABELS[record['preparation_status']]}）",
                    styles["body"],
                )
            )

            if record["comment"].strip():

                story.append(
                    make_paragraph(
                        record["comment"],
                        styles["caption"],
                    )
                )

    if knowledge:

        story.append(
            make_paragraph(
                "需要重点复习的知识点",
                styles["heading"],
            )
        )

        for index, record in enumerate(
            knowledge,
            start=1,
        ):

            story.append(
                make_paragraph(
                    f"{index}. {record['course_name']}"
                    f" / {record['knowledge_point']}",
                    styles["body"],
                )
            )

            story.append(
                make_paragraph(
                    record["knowledge_point_en"],
                    styles["caption"],
                )
            )

            if record["comment"].strip():

                story.append(
                    make_paragraph(
                        record["comment"],
                        styles["body"],
                    )
                )


# ==========================================
# 14. Render Session Summary
# ==========================================

def render_session_summary(
    story: list,
    context: dict,
    styles: dict,
) -> None:

    append_section_heading(
        story,
        styles,
        "05",
        "课堂总结",
        "Session Summary",
    )

    summary = context["summary"]

    has_content = False

    for field, label in SUMMARY_LABELS.items():

        content = summary[field].strip()

        if not content:

            continue

        has_content = True

        story.append(
            make_paragraph(
                label,
                styles["heading"],
            )
        )

        story.append(
            make_paragraph(
                content,
                styles["body"],
            )
        )

    if not has_content:

        story.append(
            make_paragraph(
                "本次暂无课堂总结记录。",
                styles["caption"],
            )
        )


# ==========================================
# 15. Render Homework Assignment
# ==========================================

def render_homework_assignment(
    story: list,
    context: dict,
    styles: dict,
) -> None:

    append_section_heading(
        story,
        styles,
        "06",
        "课后作业",
        "Homework Assignment",
    )

    tasks = context["homework"]["tasks"]

    if not tasks:

        story.append(
            make_paragraph(
                "本次暂无课后作业。",
                styles["caption"],
            )
        )

        return

    for index, task in enumerate(
        tasks,
        start=1,
    ):

        story.append(
            make_paragraph(
                f"{index}. {task['content']}",
                styles["body"],
            )
        )


# ==========================================
# 16. Render Notes and Next Steps
# ==========================================

def render_notes_and_next_steps(
    story: list,
    context: dict,
    styles: dict,
) -> None:

    append_section_heading(
        story,
        styles,
        "07",
        "注意事项与下次计划",
        "Notes & Next Steps",
    )

    homework = context["homework"]

    fields = {

        "precautions": "注意事项",

        "next_session_plan": "下次辅导计划",

    }

    for field, label in fields.items():

        story.append(
            make_paragraph(
                label,
                styles["heading"],
            )
        )

        story.append(
            make_paragraph(
                homework[field].strip()
                or "暂无记录。",
                styles["body"],
            )
        )


# ==========================================
# 17. Render Page Header and Footer
# ==========================================

def render_page_header_footer(
    canvas,
    document,
    context: dict,
) -> None:

    canvas.saveState()

    # Header

    canvas.setFont(
        FONT_NAME,
        9,
    )

    canvas.setFillColor(
        PRIMARY_COLOR
    )

    canvas.drawString(
        PAGE_MARGIN,
        PAGE_HEIGHT - 12 * mm,
        "APS TUTORING PLATFORM",
    )

    canvas.setFillColor(
        SECONDARY_COLOR
    )

    canvas.drawRightString(
        PAGE_WIDTH - PAGE_MARGIN,
        PAGE_HEIGHT - 12 * mm,
        f"第 {context['session_number']} 次专业辅导",
    )

    canvas.setStrokeColor(
        BORDER_COLOR
    )

    canvas.line(
        PAGE_MARGIN,
        PAGE_HEIGHT - 15 * mm,
        PAGE_WIDTH - PAGE_MARGIN,
        PAGE_HEIGHT - 15 * mm,
    )

    # Footer

    canvas.line(
        PAGE_MARGIN,
        15 * mm,
        PAGE_WIDTH - PAGE_MARGIN,
        15 * mm,
    )

    canvas.setFont(
        FONT_NAME,
        8,
    )

    footer_text = (
        f"{context['student_name']}"
        f" · {context['student_code'] or '个人学习资料'}"
    )

    canvas.drawString(
        PAGE_MARGIN,
        10 * mm,
        footer_text,
    )

    canvas.drawRightString(
        PAGE_WIDTH - PAGE_MARGIN,
        10 * mm,
        f"Page {document.page}",
    )

    canvas.restoreState()


# ==========================================
# 18. Generate Student Summary PDF
# ==========================================

def render_tutoring_summary_pdf(
    context: dict,
) -> bytes:

    register_pdf_fonts()

    styles = create_pdf_styles()

    story = []

    render_report_title(
        story, context, styles
    )

    render_session_information(
        story, context, styles
    )

    render_homework_review(
        story, context, styles
    )

    render_assessment_results(
        story, context, styles
    )

    render_review_priorities(
        story, context, styles
    )

    render_session_summary(
        story, context, styles
    )

    render_homework_assignment(
        story, context, styles
    )

    render_notes_and_next_steps(
        story, context, styles
    )

    with BytesIO() as buffer:

        document = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            leftMargin=PAGE_MARGIN,
            rightMargin=PAGE_MARGIN,
            topMargin=22 * mm,
            bottomMargin=20 * mm,
            title=context["title"],
            author="APS Tutoring Platform",
            allowSplitting=1,
        )

        def draw_page(canvas, document):

            render_page_header_footer(
                canvas=canvas,
                document=document,
                context=context,
            )

        document.build(
            story,
            onFirstPage=draw_page,
            onLaterPages=draw_page,
        )

        return buffer.getvalue()
