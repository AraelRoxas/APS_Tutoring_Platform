import json
import streamlit as st

from repositories.transcript_repository import (
    load_transcript_analysis,
)

from repositories.course_repository import (
    load_all_courses,
)

from repositories.preparation_repository import (
    load_preparation_progress,
)

from services.preparation_progress_service import (
    CATEGORY_ORDER,
    get_course_preparation_overview,
    get_preparation_statistics,
)

from services.tutoring_presentation_service import (
    get_public_student_information,
    get_public_transcript,
    get_public_preparation_overview,
    get_public_preparation_statistics,
    get_public_course_mind_map,
    validate_public_payload,
)

from views.tutoring.workspace_state import (
    get_current_student,
)


# ==========================================
# Constants
# ==========================================

CATEGORY_LABELS = {
    "Graduation Project": "毕业设计",
    "Major Course": "专业课",
    "Practical Course": "实践课程",
    "Major-related Course": "专业相关课程",
    "General Elective": "公共选修课",
    "Unclassified": "未分类",
}

STATUS_LABELS = {
    "unassessed": "未抽查",
    "not_prepared": "未准备",
    "prepared": "已准备",
    "needs_improvement": "待优化",
    "prepared_cn": "已中文准备",
    "prepared_foreign": "已外语准备",
}

LANGUAGE_LABELS = {
    "en": "英语",
    "de": "德语",
}

SECONDARY_CATEGORY_LABELS = {
    "Core Course": "核心课程",
    "Fundamental Course": "基础课程",
    "Advanced Course": "深入课程",
    "Laboratory Course": "实验课程",
    "Course Design": "课程设计",
    "Internship and Practice": "实习与实践",
}

PRIORITY_LABELS = {
    "high": "高",
    "medium": "中",
    "low": "低",
    "unknown": "未确定",
}

PRIORITY_ORDER = {
    "high": 0,
    "medium": 1,
    "low": 2,
    "unknown": 3,
}

CATEGORY_PRIORITY = {
    "Graduation Project": "high",
    "Major Course": "high",
    "Practical Course": "medium",
    "Major-related Course": "medium",
    "General Elective": "low",
    "Unclassified": "unknown",
}

MIND_MAP_STATUS_COLORS = {
    "unassessed": "#E2E8F0",
    "not_prepared": "#FEE2E2",
    "prepared": "#DCFCE7",
    "needs_improvement": "#FEF3C7",
    "prepared_cn": "#DBEAFE",
    "prepared_foreign": "#EDE9FE",
}

# ==========================================
# Load Transcript View Data
# ==========================================

def load_transcript_view_data(
    student: dict
) -> dict | None:

    transcript = load_transcript_analysis(
        student
    )

    if transcript is None:

        return None

    progress = load_preparation_progress(
        student
    )

    if progress is None:

        raise FileNotFoundError(
            "当前学生缺少复习进度记录。"
        )

    knowledge_base_courses = (
        load_all_courses()
    )

    course_overview = (
        get_course_preparation_overview(

            student=student,

            transcript=transcript,

            knowledge_base_courses=(
                knowledge_base_courses
            ),

            progress=progress,

        )
    )

    statistics = get_preparation_statistics(
        course_overview
    )

    return {

        "transcript": transcript,

        "progress": progress,

        "knowledge_base_courses": (
            knowledge_base_courses
        ),

        "course_overview": course_overview,

        "statistics": statistics,

    }


# ==========================================
# Build Public Transcript View Data
# ==========================================

def build_public_transcript_view_data(
    student: dict,
    data: dict,
) -> dict:

    public_student = (
        get_public_student_information(
            student
        )
    )

    public_transcript = (
        get_public_transcript(

            student=student,

            transcript=data["transcript"],

        )
    )

    public_overview = (
        get_public_preparation_overview(
            data["course_overview"]
        )
    )

    public_statistics = (
        get_public_preparation_statistics(
            data["course_overview"]
        )
    )

    knowledge_base_index = {

        course["course_id"]: course

        for course in data[
            "knowledge_base_courses"
        ]

    }

    original_course_index = {

        course["course_no"]: course

        for course in data[
            "transcript"
        ]["courses"]

    }

    public_courses = []

    public_knowledge_base_courses = []

    for course in public_transcript["courses"]:

        course_no = course["course_no"]

        original_course = (
            original_course_index[
                course_no
            ]
        )

        original_course_id = (
            original_course.get(
                "course_id"
            )
        )

        public_course_id = None

        matching_status = "pending"

        if (
            original_course.get(
                "matching", {}
            ).get("status") == "matched"

            and original_course_id
            in knowledge_base_index
        ):

            public_course_id = (
                f"public_course_{course_no}"
            )

            public_knowledge_course = (
                get_public_course_mind_map(

                    knowledge_base_index[
                        original_course_id
                    ]

                )
            )

            public_knowledge_course[
                "course_id"
            ] = public_course_id

            public_knowledge_base_courses.append(
                public_knowledge_course
            )

            matching_status = "matched"

        public_courses.append({

            "course_no": course_no,

            "course_id": public_course_id,

            "course_name": course[
                "course_name"
            ],

            "grade": course.get(
                "grade"
            ),

            "matching": {

                "status": matching_status,

            },

            "classification": {

                "course_category": {

                    "primary": course[
                        "category"
                    ],

                    "secondary": course[
                        "subcategory"
                    ],

                },

            },

        })

    result = {

        "student": public_student,

        "transcript": {

            "course_count": len(
                public_courses
            ),

            "courses": public_courses,

        },

        "progress": {

            "target_language": data[
                "progress"
            ]["target_language"],

        },

        "knowledge_base_courses": (
            public_knowledge_base_courses
        ),

        "course_overview": public_overview,

        "statistics": public_statistics,

    }

    validate_public_payload(
        result
    )

    return result


# ==========================================
# Render Transcript Header
# ==========================================

def render_transcript_header() -> None:

    st.subheader("成绩单分析")

    st.caption("Transcript Analysis")


# ==========================================
# Render Student Information
# ==========================================

def render_transcript_student_information(
    student: dict,
    progress: dict
) -> None:

    target_language = progress[
        "target_language"
    ]

    with st.container(border=True):

        col1, col2, col3 = st.columns(3)

        with col1:

            st.caption("学生姓名")

            st.markdown(
                f"**{student['name']}**"
            )

        with col2:

            st.caption("本科专业")

            st.markdown(
                f"**{student.get('major') or '未记录'}**"
            )

        with col3:

            st.caption("目标考试语言")

            st.markdown(
                "**"
                + LANGUAGE_LABELS.get(
                    target_language,
                    target_language,
                )
                + "**"
            )


# ==========================================
# Render Transcript Overview
# ==========================================

def render_transcript_overview(
    statistics: dict
) -> None:

    course_statistics = statistics[
        "courses"
    ]

    category_statistics = statistics[
        "category_statistics"
    ]

    total_courses = course_statistics[
        "total"
    ]

    major_courses = category_statistics[
        "Major Course"
    ]["courses"]["total"]

    prepared_courses = course_statistics[
        "prepared_count"
    ]

    improvement_courses = course_statistics[
        "status_counts"
    ]["needs_improvement"]

    st.markdown("#### 成绩单概览")

    col1, col2, col3, col4 = st.columns(4)

    with col1:

        with st.container(border=True):

            st.metric(
                "课程总数",
                total_courses,
            )

    with col2:

        with st.container(border=True):

            st.metric(
                "专业课",
                major_courses,
            )

    with col3:

        with st.container(border=True):

            st.metric(
                "已准备课程",
                prepared_courses,
            )

    with col4:

        with st.container(border=True):

            st.metric(
                "待优化课程",
                improvement_courses,
            )


# ==========================================
# Render Category Statistics
# ==========================================

def render_category_statistics(
    statistics: dict
) -> None:

    total_courses = statistics[
        "courses"
    ]["total"]

    category_statistics = statistics[
        "category_statistics"
    ]

    st.markdown("#### 课程分类统计")

    with st.container(border=True):

        for category in CATEGORY_ORDER:

            category_count = (
                category_statistics[
                    category
                ]["courses"]["total"]
            )

            rate = (

                category_count / total_courses

                if total_courses > 0

                else 0.0

            )

            col1, col2, col3 = st.columns(
                [3, 6, 2]
            )

            with col1:

                st.markdown(
                    CATEGORY_LABELS[category]
                )

            with col2:

                st.progress(rate)

            with col3:

                st.caption(
                    f"{category_count} 门"
                    f" · {rate:.1%}"
                )


# ==========================================
# Render Preparation Statistics
# ==========================================

def render_preparation_statistics(
    statistics: dict
) -> None:

    course_statistics = statistics[
        "courses"
    ]

    total_courses = course_statistics[
        "total"
    ]

    status_counts = course_statistics[
        "status_counts"
    ]

    st.markdown("#### 课程复习状态")

    with st.container(border=True):

        for status, label in STATUS_LABELS.items():

            count = status_counts.get(
                status,
                0,
            )

            rate = (

                count / total_courses

                if total_courses > 0

                else 0.0

            )

            col1, col2, col3 = st.columns(
                [3, 6, 2]
            )

            with col1:

                st.markdown(label)

            with col2:

                st.progress(rate)

            with col3:

                st.caption(
                    f"{count} 门"
                    f" · {rate:.1%}"
                )

# ==========================================
# Build Transcript Course Rows
# ==========================================

def build_transcript_course_rows(
    transcript: dict,
    course_overview: list
) -> list:

    overview_index = {

        course["course_no"]: course

        for course in course_overview

    }

    rows = []

    for course in transcript["courses"]:

        overview = overview_index[
            course["course_no"]
        ]

        primary_category = overview[
            "course_category"
        ]

        classification = course.get(
            "classification"
        ) or {}

        category = classification.get(
            "course_category"
        ) or {}

        secondary_category = (

            category.get("secondary")

            if primary_category != "Unclassified"

            else None

        )

        priority = CATEGORY_PRIORITY.get(
            primary_category,
            "unknown",
        )

        rows.append({

            "course_no": course["course_no"],

            "course_id": course.get(
                "course_id"
            ),

            "course_name": course[
                "course_name"
            ],

            "grade": course.get("grade"),

            "primary_category": (
                primary_category
            ),

            "secondary_category": (
                secondary_category
            ),

            "priority": priority,

            "preparation_status": overview[
                "preparation_status"
            ],

        })

    rows.sort(

        key=lambda row: (

            PRIORITY_ORDER[
                row["priority"]
            ],

            row["course_no"],

        )

    )

    return rows


# ==========================================
# Render Transcript Course Filters
# ==========================================

def render_transcript_course_filters(
    rows: list,
    student_id: str
) -> list:

    key_prefix = (
        "aps_transcript_"
        + student_id
    )

    col1, col2, col3, col4 = st.columns(4)

    with col1:

        selected_category = st.selectbox(

            "课程类型",

            options=[
                "all",
                *CATEGORY_ORDER,
            ],

            format_func=lambda value: (

                "全部"

                if value == "all"

                else CATEGORY_LABELS[value]

            ),

            key=key_prefix + "_category",

        )

    with col2:

        selected_priority = st.selectbox(

            "复习优先级",

            options=[
                "all",
                *PRIORITY_LABELS.keys(),
            ],

            format_func=lambda value: (

                "全部"

                if value == "all"

                else PRIORITY_LABELS[value]

            ),

            key=key_prefix + "_priority",

        )

    with col3:

        selected_status = st.selectbox(

            "复习状态",

            options=[
                "all",
                *STATUS_LABELS.keys(),
            ],

            format_func=lambda value: (

                "全部"

                if value == "all"

                else STATUS_LABELS[value]

            ),

            key=key_prefix + "_status",

        )

    with col4:

        keyword = st.text_input(

            "课程搜索",

            placeholder="输入课程名称",

            key=key_prefix + "_search",

        )

    keyword = keyword.strip().casefold()

    filtered_rows = []

    for row in rows:

        if (

            selected_category != "all"

            and row["primary_category"]
            != selected_category

        ):

            continue

        if (

            selected_priority != "all"

            and row["priority"]
            != selected_priority

        ):

            continue

        if (

            selected_status != "all"

            and row["preparation_status"]
            != selected_status

        ):

            continue

        if (

            keyword

            and keyword not in
            row["course_name"].casefold()

        ):

            continue

        filtered_rows.append(row)

    return filtered_rows


# ==========================================
# Render Transcript Course List
# ==========================================

def render_transcript_course_list(
    rows: list,
    student_id: str
) -> None:

    st.markdown("#### 课程列表")

    st.caption("Course Overview")

    filtered_rows = (
        render_transcript_course_filters(

            rows=rows,

            student_id=student_id,

        )
    )

    st.caption(

        f"显示 {len(filtered_rows)} / "
        f"{len(rows)} 门课程"

    )

    if not filtered_rows:

        st.info(
            "没有符合筛选条件的课程。"
        )

        return

    display_rows = []

    for row in filtered_rows:

        grade = row["grade"]

        display_rows.append({

            "序号": row["course_no"],

            "课程名称": row["course_name"],

            "成绩": (

                str(grade)

                if grade is not None

                else "—"

            ),

            "一级分类": CATEGORY_LABELS.get(

                row["primary_category"],

                row["primary_category"],

            ),

            "二级分类": (
                SECONDARY_CATEGORY_LABELS.get(

                    row["secondary_category"],

                    row["secondary_category"]
                    or "—",

                )
            ),

            "复习优先级": PRIORITY_LABELS[
                row["priority"]
            ],

            "复习状态": STATUS_LABELS[
                row["preparation_status"]
            ],

        })

    st.dataframe(

        display_rows,

        use_container_width=True,

        hide_index=True,

        column_config={

            "序号": st.column_config.NumberColumn(
                width="small"
            ),

            "课程名称": st.column_config.TextColumn(
                width="large"
            ),

            "成绩": st.column_config.TextColumn(
                width="small"
            ),

            "复习优先级": (
                st.column_config.TextColumn(
                    width="small"
                )
            ),

        },

    )



# ==========================================
# Build Course Detail Data
# ==========================================

def build_course_detail_data(
    course_row: dict,
    course_overview: list,
    knowledge_base_courses: list,
    transcript: dict,
) -> dict:

    course_no = course_row["course_no"]

    transcript_course = next(

        course

        for course in transcript["courses"]

        if course["course_no"] == course_no

    )

    overview = next(

        course

        for course in course_overview

        if course["course_no"] == course_no

    )

    knowledge_base_course = None

    if transcript_course.get(
        "matching", {}
    ).get("status") == "matched":

        knowledge_base_course = next(

            (

                course

                for course in knowledge_base_courses

                if course["course_id"]
                == course_row["course_id"]

            ),

            None,

        )

    return {

        "course": course_row,

        "knowledge_base_course": (
            knowledge_base_course
        ),

        "knowledge_points": overview[
            "knowledge_points"
        ],

    }


# ==========================================
# Render Course Basic Information
# ==========================================

def render_course_basic_information(
    detail: dict
) -> None:

    course = detail["course"]

    knowledge_base_course = detail[
        "knowledge_base_course"
    ]

    with st.container(border=True):

        st.markdown(
            f"### {course['course_name']}"
        )

        if knowledge_base_course is not None:

            standard_name = (
                knowledge_base_course[
                    "course_name"
                ]
            )

            if standard_name != course["course_name"]:

                st.caption(
                    f"标准课程名称：{standard_name}"
                )

            english_name = (
                knowledge_base_course.get(
                    "course_name_en"
                )
            )

            if english_name:

                st.caption(english_name)

        col1, col2, col3, col4 = st.columns(4)

        with col1:

            st.caption("课程成绩")

            grade = course["grade"]

            st.write(

                str(grade)

                if grade is not None

                else "—"

            )

        with col2:

            st.caption("课程分类")

            st.write(
                CATEGORY_LABELS.get(
                    course["primary_category"],
                    "未分类",
                )
            )

            secondary = course[
                "secondary_category"
            ]

            if secondary:

                st.caption(
                    SECONDARY_CATEGORY_LABELS.get(
                        secondary,
                        secondary,
                    )
                )

        with col3:

            st.caption("复习优先级")

            st.write(
                PRIORITY_LABELS[
                    course["priority"]
                ]
            )

        with col4:

            st.caption("复习状态")

            st.write(
                STATUS_LABELS[
                    course["preparation_status"]
                ]
            )


# ==========================================
# Render Course Knowledge Information
# ==========================================

def render_course_knowledge_information(
    knowledge_base_course: dict
) -> None:

    with st.container(border=True):

        st.markdown("#### 课程简介")

        introduction = knowledge_base_course.get(
            "course_introduction"
        )

        if introduction:

            st.write(introduction)

        else:

            st.caption("暂无课程简介。")

        st.divider()

        st.markdown("#### 知识领域")

        domains = knowledge_base_course.get(
            "knowledge_domains"
        ) or []

        if domains:

            st.write(
                " · ".join(domains)
            )

        else:

            st.caption("暂无知识领域信息。")

        st.divider()

        st.markdown("#### 相关专业")

        course_tags = knowledge_base_course.get(
            "course_tags"
        ) or []

        if course_tags:

            st.write(
                " · ".join(course_tags)
            )

        else:

            st.caption("暂无相关专业信息。")


# ==========================================
# Build Graphviz Mind Map
# ==========================================

def build_course_mind_map_dot(
    knowledge_base_course: dict,
    knowledge_points: list
) -> str:

    def quote(value) -> str:

        return json.dumps(

            str(value or ""),

            ensure_ascii=False,

        )

    def bilingual_label(
        chinese: str,
        english: str | None
    ) -> str:

        if english:

            return (
                f"{chinese}\n{english}"
            )

        return chinese

    root_label = bilingual_label(

        knowledge_base_course["course_name"],

        knowledge_base_course.get(
            "course_name_en"
        ),

    )

    lines = [

        "digraph CourseMindMap {",

        'graph [rankdir=LR, '
        'bgcolor="transparent", '
        'nodesep=0.18, '
        'ranksep=0.65];',

        'node [shape=box, '
        'style="rounded,filled", '
        'fontname="Microsoft YaHei", '
        'fontsize=11, '
        'color="#CBD5E1", '
        'fontcolor="#334155", '
        'margin="0.15,0.10"];',

        'edge [color="#94A3B8", '
        'arrowhead=none];',

        'root ['
        f'label={quote(root_label)}, '
        'fillcolor="#2563EB", '
        'fontcolor="#FFFFFF", '
        'fontsize=14];',

    ]

    status_index = {

        (

            item["topic"].strip(),

            item["knowledge_point"].strip(),

        ): item["preparation_status"]

        for item in knowledge_points

    }

    mind_map = knowledge_base_course.get(
        "mind_map"
    ) or []

    for topic_index, module in enumerate(
        mind_map
    ):

        if not isinstance(module, dict):

            continue

        topic = module.get("topic")

        if not isinstance(topic, str):

            continue

        if not topic.strip():

            continue

        topic_id = f"topic_{topic_index}"

        topic_label = bilingual_label(

            topic,

            module.get("topic_en"),

        )

        lines.append(

            f'{topic_id} ['
            f'label={quote(topic_label)}, '
            'fillcolor="#DBEAFE", '
            'fontcolor="#1E40AF"];'

        )

        lines.append(
            f"root -> {topic_id};"
        )

        children = module.get("children")

        if not isinstance(children, list):

            continue

        for point_index, child in enumerate(
            children
        ):

            if not isinstance(child, dict):

                continue

            point_name = child.get("name")

            if not isinstance(point_name, str):

                continue

            if not point_name.strip():

                continue

            point_id = (
                f"point_{topic_index}_"
                f"{point_index}"
            )

            status = status_index.get(

                (
                    topic.strip(),
                    point_name.strip(),
                ),

                "unassessed",

            )

            fill_color = (
                MIND_MAP_STATUS_COLORS.get(

                    status,

                    "#E2E8F0",

                )
            )

            point_label = bilingual_label(

                point_name,

                child.get("name_en"),

            )

            lines.append(

                f'{point_id} ['
                f'label={quote(point_label)}, '
                f'fillcolor="{fill_color}"];'

            )

            lines.append(
                f"{topic_id} -> {point_id};"
            )

    lines.append("}")

    return "\n".join(lines)


# ==========================================
# Render Mind Map Legend
# ==========================================

def render_mind_map_legend() -> None:

    items = []

    for status, color in (
        MIND_MAP_STATUS_COLORS.items()
    ):

        label = STATUS_LABELS[status]

        items.append(

            '<span style="'
            'display:inline-flex;'
            'align-items:center;'
            'gap:6px;'
            'font-size:13px;">'

            '<span style="'
            'display:inline-block;'
            'width:14px;'
            'height:14px;'
            'border-radius:3px;'
            f'background:{color};'
            'border:1px solid #CBD5E1;">'
            '</span>'

            f'{label}'

            '</span>'

        )

    html = (

        '<div style="'
        'display:flex;'
        'flex-wrap:wrap;'
        'gap:16px;'
        'padding:8px 0;">'

        + "".join(items)

        + "</div>"

    )

    st.html(html)


# ==========================================
# Render Course Mind Map
# ==========================================

def render_course_mind_map(
    knowledge_base_course: dict,
    knowledge_points: list
) -> None:

    st.markdown("#### 课程知识图谱")

    st.caption("Course Mind Map")

    if not knowledge_base_course.get("mind_map"):

        st.info(
            "当前课程尚未录入知识图谱。"
        )

        return

    with st.container(border=True):

        render_mind_map_legend()

        dot = build_course_mind_map_dot(

            knowledge_base_course=(
                knowledge_base_course
            ),

            knowledge_points=knowledge_points,

        )

        st.graphviz_chart(

            dot,

            use_container_width=True,

        )


# ==========================================
# Render Knowledge Point Status
# ==========================================

def render_course_knowledge_points(
    knowledge_points: list
) -> None:

    st.markdown("#### 知识点复习情况")

    if not knowledge_points:

        st.caption(
            "当前课程没有可展示的知识点。"
        )

        return

    prepared_count = sum(

        point["preparation_status"] in (

            "prepared",

            "prepared_cn",

            "prepared_foreign",

        )

        for point in knowledge_points

    )

    total = len(knowledge_points)

    improvement_count = sum(

        point["preparation_status"]
        == "needs_improvement"

        for point in knowledge_points

    )

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "知识点总数",
        total,
    )

    col2.metric(
        "已准备知识点",
        prepared_count,
    )

    col3.metric(
        "待优化知识点",
        improvement_count,
    )

    st.progress(
        prepared_count / total
    )

    st.caption(
        f"知识点准备率："
        f"{prepared_count / total:.1%}"
    )

    display_rows = []

    for point in knowledge_points:

        display_rows.append({

            "知识模块": point["topic"],

            "知识点": point[
                "knowledge_point"
            ],

            "英文名称": point.get(
                "knowledge_point_en",
                "",
            ),

            "复习状态": STATUS_LABELS.get(

                point["preparation_status"],

                "未抽查",

            ),

        })

    st.dataframe(

        display_rows,

        use_container_width=True,

        hide_index=True,

    )


# ==========================================
# Render Course Detail
# ==========================================

def render_transcript_course_detail(
    rows: list,
    data: dict,
    student_id: str
) -> None:

    st.markdown("#### 课程详细信息")

    st.caption("Course Details")

    if not rows:

        return

    row_index = {

        row["course_no"]: row

        for row in rows

    }

    selected_course_no = st.selectbox(

        "选择课程",

        options=list(row_index.keys()),

        format_func=lambda course_no: (

            f"{course_no:02d} · "

            f"{row_index[course_no]['course_name']}"

        ),

        key=(
            f"aps_transcript_"
            f"{student_id}_detail_course"
        ),

    )

    detail = build_course_detail_data(

        course_row=row_index[
            selected_course_no
        ],

        course_overview=data[
            "course_overview"
        ],

        knowledge_base_courses=data[
            "knowledge_base_courses"
        ],

        transcript=data[
            "transcript"
        ],

    )

    render_course_basic_information(
        detail
    )

    knowledge_base_course = detail[
        "knowledge_base_course"
    ]

    if knowledge_base_course is None:

        st.info(
            "当前课程尚未关联有效的知识库课程，"
            "暂时无法展示课程简介及知识图谱。"
        )

        return

    render_course_knowledge_information(
        knowledge_base_course
    )

    render_course_mind_map(

        knowledge_base_course=(
            knowledge_base_course
        ),

        knowledge_points=detail[
            "knowledge_points"
        ],

    )

    render_course_knowledge_points(
        detail["knowledge_points"]
    )


# ==========================================
# Render Transcript View
# ==========================================


def render_transcript_view(
    presentation: bool = False,
) -> None:

    if type(presentation) is not bool:

        raise ValueError(
            "Presentation mode must be boolean."
        )

    render_transcript_header()

    student = get_current_student()

    data = load_transcript_view_data(
        student
    )

    if data is None:

        st.info(
            "当前学生尚未录入成绩单。"
        )

        return

    widget_student_id = student[
        "student_id"
    ]

    if presentation:

        data = build_public_transcript_view_data(

            student=student,

            data=data,

        )

        display_student = data[
            "student"
        ]

        widget_student_id = (
            f"{widget_student_id}_presentation"
        )

    else:

        display_student = student

    transcript = data[
        "transcript"
    ]

    progress = data[
        "progress"
    ]

    statistics = data[
        "statistics"
    ]

    render_transcript_student_information(

        student=display_student,

        progress=progress,

    )

    if not transcript["courses"]:

        st.info(
            "当前成绩单没有课程记录。"
        )

        return

    render_transcript_overview(
        statistics
    )

    left_column, right_column = st.columns(2)

    with left_column:

        render_category_statistics(
            statistics
        )

    with right_column:

        render_preparation_statistics(
            statistics
        )

    st.divider()

    course_rows = build_transcript_course_rows(

        transcript=transcript,

        course_overview=data[
            "course_overview"
        ],

    )

    render_transcript_course_list(

        rows=course_rows,

        student_id=widget_student_id,

    )

    st.divider()

    render_transcript_course_detail(

        rows=course_rows,

        data=data,

        student_id=widget_student_id,

    )
