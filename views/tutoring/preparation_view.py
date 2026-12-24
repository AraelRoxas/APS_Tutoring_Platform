
import streamlit as st

from models.tutoring_session import (
    PREPARATION_STATUSES,
)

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
    UNASSESSED_STATUS,
    get_course_preparation_overview,
    get_preparation_statistics,
    calculate_status_statistics,
    update_course_preparation_status,
    update_knowledge_point_preparation_status,
)

from views.tutoring.workspace_state import (
    get_current_student,
)


# ==========================================
# 1. Constants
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

STATUS_ORDER = (
    "unassessed",
    "not_prepared",
    "needs_improvement",
    "prepared",
    "prepared_cn",
    "prepared_foreign",
)

PREPARATION_KEY_PREFIX = "aps_preparation"


# ==========================================
# 2. Load Preparation View Data
# ==========================================

def load_preparation_view_data(
    student: dict,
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
            "当前学生尚未初始化复习进度。"
        )

    knowledge_base_courses = load_all_courses()

    course_overview = (
        get_course_preparation_overview(
            student=student,
            transcript=transcript,
            knowledge_base_courses=knowledge_base_courses,
            progress=progress,
        )
    )

    statistics = get_preparation_statistics(
        course_overview
    )

    return {
        "transcript": transcript,
        "progress": progress,
        "knowledge_base_courses": knowledge_base_courses,
        "course_overview": course_overview,
        "statistics": statistics,
    }


# ==========================================
# 3. Widget Key
# ==========================================

def get_preparation_widget_key(
    student_id: str,
    name: str,
) -> str:

    return (
        f"{PREPARATION_KEY_PREFIX}_"
        f"{student_id}_{name}"
    )


# ==========================================
# 4. Render Header
# ==========================================

def render_preparation_header(
    student: dict,
    progress: dict,
) -> None:

    st.subheader("复习进度")

    st.caption("Preparation Progress")

    with st.container(border=True):

        col1, col2, col3 = st.columns(3)

        with col1:

            st.caption("学生姓名")

            st.write(
                student.get("name") or "未记录"
            )

        with col2:

            st.caption("本科专业")

            st.write(
                student.get("major") or "未记录"
            )

        with col3:

            st.caption("考试语言")

            st.write(
                LANGUAGE_LABELS.get(
                    progress["target_language"],
                    progress["target_language"],
                )
            )


# ==========================================
# 5. Format Percentage
# ==========================================

def format_preparation_rate(
    value: float | None,
) -> str:

    if value is None:
        return "—"

    return f"{value:.1f}%"


# ==========================================
# 6. Render Overall Statistics
# ==========================================

def render_preparation_overview(
    statistics: dict,
) -> None:

    st.markdown("#### 整体复习进度")

    course_stats = statistics["courses"]

    total = course_stats["total"]

    prepared_count = course_stats[
        "prepared_count"
    ]

    improvement_count = course_stats[
        "status_counts"
    ]["needs_improvement"]

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "课程总数",
        total,
    )

    col2.metric(
        "已准备课程",
        prepared_count,
    )

    col3.metric(
        "课程准备率",
        format_preparation_rate(
            course_stats["preparation_rate"]
        ),
    )

    col4, col5, col6 = st.columns(3)

    col4.metric(
        "待优化课程",
        improvement_count,
    )

    col5.metric(
        "已中文准备",
        course_stats["chinese_ready_count"],
    )

    col6.metric(
        "已外语准备",
        course_stats["foreign_ready_count"],
    )

    preparation_ratio = (
        prepared_count / total
        if total
        else 0.0
    )

    st.progress(
        preparation_ratio
    )

    st.caption(
        f"已准备 {prepared_count} / {total} 门课程"
    )

    with st.container(border=True):

        col1, col2 = st.columns(2)

        col1.metric(
            "状态设置率",
            format_preparation_rate(
                course_stats["status_set_rate"]
            ),
        )

        col2.metric(
            "实际抽查率",
            format_preparation_rate(
                course_stats["assessment_rate"]
            ),
        )

        st.caption(
            "手动修改复习状态不会计入实际课堂抽查次数。"
        )


# ==========================================
# 7. Render Category Progress
# ==========================================

def render_category_preparation_progress(
    statistics: dict,
) -> None:

    st.markdown("#### 分类复习进度")

    category_statistics = statistics[
        "category_statistics"
    ]

    with st.container(border=True):

        for category in CATEGORY_ORDER:

            category_stats = category_statistics[
                category
            ]["courses"]

            total = category_stats["total"]

            if total == 0:
                continue

            prepared = category_stats[
                "prepared_count"
            ]

            ratio = prepared / total

            col1, col2, col3 = st.columns(
                [3, 6, 2]
            )

            with col1:

                st.write(
                    CATEGORY_LABELS[category]
                )

            with col2:

                st.progress(ratio)

            with col3:

                st.caption(
                    f"{prepared}/{total}"
                    f" · {ratio:.0%}"
                )


# ==========================================
# 8. Render Status Distribution
# ==========================================

def render_preparation_status_distribution(
    statistics: dict,
) -> None:

    st.markdown("#### 复习状态分布")

    course_stats = statistics["courses"]

    total = course_stats["total"]

    status_counts = course_stats[
        "status_counts"
    ]

    with st.container(border=True):

        for status in STATUS_ORDER:

            count = status_counts.get(
                status,
                0,
            )

            ratio = (
                count / total
                if total
                else 0.0
            )

            col1, col2, col3 = st.columns(
                [3, 6, 2]
            )

            with col1:

                st.write(
                    STATUS_LABELS[status]
                )

            with col2:

                st.progress(ratio)

            with col3:

                st.caption(
                    f"{count} · {ratio:.0%}"
                )


# ==========================================
# 9. Course Filters
# ==========================================

def render_preparation_course_filters(
    course_overview: list,
    student_id: str,
) -> list:

    col1, col2, col3 = st.columns(
        [2, 2, 3]
    )

    with col1:

        category_filter = st.selectbox(
            "课程分类",
            options=[
                "all",
                *CATEGORY_ORDER,
            ],
            format_func=lambda value: (
                "全部分类"
                if value == "all"
                else CATEGORY_LABELS[value]
            ),
            key=get_preparation_widget_key(
                student_id,
                "category_filter",
            ),
        )

    with col2:

        status_filter = st.selectbox(
            "复习状态",
            options=[
                "all",
                *STATUS_ORDER,
            ],
            format_func=lambda value: (
                "全部状态"
                if value == "all"
                else STATUS_LABELS[value]
            ),
            key=get_preparation_widget_key(
                student_id,
                "status_filter",
            ),
        )

    with col3:

        keyword = st.text_input(
            "搜索课程",
            placeholder="输入课程名称",
            key=get_preparation_widget_key(
                student_id,
                "course_search",
            ),
        )

    keyword = keyword.strip().casefold()

    filtered_courses = []

    for course in course_overview:

        if (
            category_filter != "all"
            and course["course_category"]
            != category_filter
        ):
            continue

        if (
            status_filter != "all"
            and course["preparation_status"]
            != status_filter
        ):
            continue

        if (
            keyword
            and keyword not in
            course["course_name"].casefold()
        ):
            continue

        filtered_courses.append(course)

    return filtered_courses


# ==========================================
# 10. Save Course Status Callback
# ==========================================

def handle_course_status_change(
    student: dict,
    course_no: int,
    widget_key: str,
) -> None:

    student_id = student["student_id"]

    error_key = get_preparation_widget_key(
        student_id,
        "save_error",
    )

    success_key = get_preparation_widget_key(
        student_id,
        "save_success",
    )

    st.session_state.pop(
        error_key,
        None,
    )

    st.session_state.pop(
        success_key,
        None,
    )

    new_status = st.session_state[
        widget_key
    ]

    if new_status == UNASSESSED_STATUS:
        return

    try:

        update_course_preparation_status(
            student=student,
            course_no=course_no,
            status=new_status,
        )

        st.session_state[success_key] = (
            "课程复习状态已自动保存。"
        )

    except Exception as exc:

        st.session_state[error_key] = (
            f"复习状态保存失败：{exc}"
        )

    finally:

        # Reload the widget from persisted data
        # during the next page rerun.

        st.session_state.pop(
            widget_key,
            None,
        )


# ==========================================
# 11. Render Save Feedback
# ==========================================

def render_preparation_save_feedback(
    student_id: str,
) -> None:

    error_key = get_preparation_widget_key(
        student_id,
        "save_error",
    )

    success_key = get_preparation_widget_key(
        student_id,
        "save_success",
    )

    error_message = st.session_state.pop(
        error_key,
        None,
    )

    success_message = st.session_state.pop(
        success_key,
        None,
    )

    if error_message:

        st.error(error_message)

    elif success_message:

        st.toast(
            success_message,
            icon="✅",
        )


# ==========================================
# 12. Render Course Status Editor
# ==========================================

def render_course_status_editor(
    student: dict,
    course: dict,
) -> None:

    student_id = student["student_id"]

    course_no = course["course_no"]

    current_status = course[
        "preparation_status"
    ]

    status_options = list(
        PREPARATION_STATUSES
    )

    if current_status == UNASSESSED_STATUS:

        status_options.insert(
            0,
            UNASSESSED_STATUS,
        )

    widget_key = get_preparation_widget_key(
        student_id,
        f"course_{course_no}_status",
    )

    # Keep the widget synchronized with the
    # latest persisted preparation status.

    if (
        st.session_state.get(widget_key)
        != current_status
    ):

        st.session_state[widget_key] = (
            current_status
        )

    st.selectbox(
        "复习状态",
        options=status_options,
        format_func=lambda value: (
            STATUS_LABELS[value]
        ),
        key=widget_key,
        label_visibility="collapsed",
        disabled=(
            course.get("progress_match_status")
            == "review_required"
        ),
        on_change=handle_course_status_change,
        args=(
            student,
            course_no,
            widget_key,
        ),
    )


# ==========================================
# 13. Render Course Progress Row
# ==========================================

def render_course_progress_row(
    student: dict,
    course: dict,
) -> None:

    col1, col2, col3 = st.columns(
        [5, 3, 3]
    )

    with col1:

        st.write(
            f"**{course['course_name']}**"
        )

        st.caption(
            f"课程序号：{course['course_no']}"
        )

    with col2:

        latest_assessment = course.get(
            "latest_assessment"
        )

        if latest_assessment is None:

            st.caption("暂无课堂抽查记录")

        else:

            session_number = latest_assessment[
                "session_number"
            ]

            assessed_at = latest_assessment[
                "assessed_at"
            ]

            st.caption(
                f"第 {session_number} 次辅导"
            )

            st.caption(
                assessed_at[:10]
            )

    with col3:

        render_course_status_editor(
            student=student,
            course=course,
        )

    if (
        course.get("progress_match_status")
        == "review_required"
    ):

        st.caption(
            "课程身份存在冲突，暂时无法修改状态。"
        )


# ==========================================
# 14. Render Course Management
# ==========================================

def render_course_preparation_management(
    student: dict,
    course_overview: list,
) -> None:

    st.markdown("#### 课程复习管理")

    st.caption(
        "直接选择课程复习状态，系统将自动保存。"
    )

    filtered_courses = (
        render_preparation_course_filters(
            course_overview=course_overview,
            student_id=student["student_id"],
        )
    )

    st.caption(
        f"显示 {len(filtered_courses)} / "
        f"{len(course_overview)} 门课程"
    )

    if not filtered_courses:

        st.info(
            "没有符合当前筛选条件的课程。"
        )

        return

    for category in CATEGORY_ORDER:

        category_courses = [

            course

            for course in filtered_courses

            if course["course_category"]
            == category

        ]

        if not category_courses:
            continue

        category_courses.sort(
            key=lambda course: course["course_no"]
        )

        with st.expander(
            f"{CATEGORY_LABELS[category]}"
            f"（{len(category_courses)} 门）",
            expanded=True,
        ):

            for index, course in enumerate(
                category_courses
            ):

                render_course_progress_row(
                    student=student,
                    course=course,
                )

                if index < len(category_courses) - 1:

                    st.divider()


# ==========================================
# Knowledge Point Statistics
# ==========================================

def render_knowledge_point_statistics(
    knowledge_points: list,
) -> None:

    statistics = calculate_status_statistics(
        knowledge_points
    )

    total = statistics["total"]

    prepared = statistics[
        "prepared_count"
    ]

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "知识点总数",
        total,
    )

    col2.metric(
        "已准备知识点",
        prepared,
    )

    col3.metric(
        "知识点准备率",
        format_preparation_rate(
            statistics["preparation_rate"]
        ),
    )

    col4, col5, col6 = st.columns(3)

    col4.metric(
        "待优化知识点",
        statistics["status_counts"][
            "needs_improvement"
        ],
    )

    col5.metric(
        "已中文准备",
        statistics["chinese_ready_count"],
    )

    col6.metric(
        "已外语准备",
        statistics["foreign_ready_count"],
    )

    st.progress(
        prepared / total
        if total
        else 0.0
    )


# ==========================================
# Save Knowledge Point Status Callback
# ==========================================

def handle_knowledge_point_status_change(
    student: dict,
    course_no: int,
    topic: str,
    knowledge_point: str,
    widget_key: str,
) -> None:

    student_id = student["student_id"]

    error_key = get_preparation_widget_key(
        student_id,
        "save_error",
    )

    success_key = get_preparation_widget_key(
        student_id,
        "save_success",
    )

    st.session_state.pop(
        error_key,
        None,
    )

    st.session_state.pop(
        success_key,
        None,
    )

    new_status = st.session_state[
        widget_key
    ]

    if new_status == UNASSESSED_STATUS:

        return

    try:

        update_knowledge_point_preparation_status(

            student=student,

            course_no=course_no,

            topic=topic,

            knowledge_point=knowledge_point,

            status=new_status,

        )

        st.session_state[success_key] = (
            "知识点复习状态已自动保存。"
        )

    except Exception as exc:

        st.session_state[error_key] = (
            f"知识点状态保存失败：{exc}"
        )

    finally:

        st.session_state.pop(
            widget_key,
            None,
        )


# ==========================================
# Knowledge Point Status Editor
# ==========================================

def render_knowledge_point_status_editor(
    student: dict,
    course: dict,
    point: dict,
    point_index: int,
) -> None:

    student_id = student[
        "student_id"
    ]

    course_no = course[
        "course_no"
    ]

    current_status = point[
        "preparation_status"
    ]

    status_options = list(
        PREPARATION_STATUSES
    )

    if current_status == UNASSESSED_STATUS:

        status_options.insert(
            0,
            UNASSESSED_STATUS,
        )

    widget_key = get_preparation_widget_key(

        student_id,

        (
            f"course_{course_no}_"
            f"point_{point_index}_status"
        ),

    )

    if (
        st.session_state.get(widget_key)
        != current_status
    ):

        st.session_state[widget_key] = (
            current_status
        )

    st.selectbox(

        "知识点复习状态",

        options=status_options,

        format_func=lambda value: (
            STATUS_LABELS[value]
        ),

        key=widget_key,

        label_visibility="collapsed",

        disabled=(
            course.get("progress_match_status")
            == "review_required"
        ),

        on_change=handle_knowledge_point_status_change,

        args=(

            student,

            course_no,

            point["topic"],

            point["knowledge_point"],

            widget_key,

        ),

    )


# ==========================================
# Render Knowledge Point Row
# ==========================================

def render_knowledge_point_progress_row(
    student: dict,
    course: dict,
    point: dict,
    point_index: int,
) -> None:

    col1, col2, col3 = st.columns(
        [5, 3, 3]
    )

    with col1:

        st.write(
            f"**{point['knowledge_point']}**"
        )

        english_name = point.get(
            "knowledge_point_en"
        )

        if english_name:

            st.caption(
                english_name
            )

    with col2:

        latest_assessment = point.get(
            "latest_assessment"
        )

        if latest_assessment is None:

            st.caption(
                "暂无课堂抽查记录"
            )

        else:

            st.caption(

                f"第 "
                f"{latest_assessment['session_number']}"
                f" 次辅导"

            )

            st.caption(
                latest_assessment[
                    "assessed_at"
                ][:10]
            )

    with col3:

        render_knowledge_point_status_editor(

            student=student,

            course=course,

            point=point,

            point_index=point_index,

        )


# ==========================================
# Group Knowledge Points by Topic
# ==========================================

def group_knowledge_points_by_topic(
    knowledge_points: list,
) -> dict:

    groups = {}

    for index, point in enumerate(
        knowledge_points
    ):

        topic = point["topic"]

        if topic not in groups:

            groups[topic] = {

                "topic_en": point.get(
                    "topic_en",
                    "",
                ),

                "points": [],

            }

        groups[topic]["points"].append({

            "index": index,

            "point": point,

        })

    return groups


# ==========================================
# Render Knowledge Point Management
# ==========================================

def render_knowledge_point_preparation_management(
    student: dict,
    course_overview: list,
) -> None:

    st.markdown("#### 知识点复习管理")

    st.caption(
        "Knowledge Point Preparation"
    )

    available_courses = [

        course

        for course in course_overview

        if course["knowledge_points"]

    ]

    if not available_courses:

        st.info(
            "当前学生没有可管理的课程知识点。"
        )

        return

    course_index = {

        course["course_no"]: course

        for course in available_courses

    }

    selected_course_no = st.selectbox(

        "选择课程",

        options=list(
            course_index.keys()
        ),

        format_func=lambda course_no: (

            f"{course_no:02d} · "

            f"{course_index[course_no]['course_name']}"

        ),

        key=get_preparation_widget_key(

            student["student_id"],

            "knowledge_point_course",

        ),

    )

    selected_course = course_index[
        selected_course_no
    ]

    knowledge_points = selected_course[
        "knowledge_points"
    ]

    with st.container(border=True):

        st.markdown(
            f"### {selected_course['course_name']}"
        )

        st.caption(

            "课程整体复习状态："

            + STATUS_LABELS[
                selected_course["preparation_status"]
            ]

        )

        render_knowledge_point_statistics(
            knowledge_points
        )

    if (
        selected_course.get("progress_match_status")
        == "review_required"
    ):

        st.warning(
            "课程身份存在冲突，"
            "暂时无法修改知识点状态。"
        )

    col1, col2 = st.columns(
        [2, 3]
    )

    with col1:

        status_filter = st.selectbox(

            "知识点状态",

            options=[
                "all",
                *STATUS_ORDER,
            ],

            format_func=lambda value: (

                "全部状态"

                if value == "all"

                else STATUS_LABELS[value]

            ),

            key=get_preparation_widget_key(

                student["student_id"],

                "knowledge_point_status_filter",

            ),

        )

    with col2:

        keyword = st.text_input(

            "搜索知识点",

            placeholder="输入中文或英文名称",

            key=get_preparation_widget_key(

                student["student_id"],

                "knowledge_point_search",

            ),

        )

    keyword = keyword.strip().casefold()

    topic_groups = (
        group_knowledge_points_by_topic(
            knowledge_points
        )
    )

    displayed_count = 0

    for topic, group in topic_groups.items():

        filtered_points = []

        for item in group["points"]:

            point = item["point"]

            if (
                status_filter != "all"
                and point["preparation_status"]
                != status_filter
            ):

                continue

            searchable_text = (

                point["knowledge_point"]

                + " "

                + (
                    point.get("knowledge_point_en")
                    or ""
                )

            ).casefold()

            if (
                keyword
                and keyword not in searchable_text
            ):

                continue

            filtered_points.append(
                item
            )

        if not filtered_points:

            continue

        displayed_count += len(
            filtered_points
        )

        with st.expander(

            f"{topic}"
            f"（{len(filtered_points)} 个知识点）",

            expanded=True,

        ):

            if group["topic_en"]:

                st.caption(
                    group["topic_en"]
                )

            for index, item in enumerate(
                filtered_points
            ):

                render_knowledge_point_progress_row(

                    student=student,

                    course=selected_course,

                    point=item["point"],

                    point_index=item["index"],

                )

                if index < len(filtered_points) - 1:

                    st.divider()

    if displayed_count == 0:

        st.info(
            "没有符合当前筛选条件的知识点。"
        )

    st.caption(

        f"显示 {displayed_count} / "
        f"{len(knowledge_points)} 个知识点"

    )


# ==========================================
# 15. Render Preparation View
# ==========================================


def render_preparation_view() -> None:

    student = get_current_student()

    data = load_preparation_view_data(
        student
    )

    if data is None:

        st.subheader("复习进度")

        st.info(
            "当前学生尚未录入成绩单。"
        )

        return

    progress = data["progress"]

    statistics = data["statistics"]

    course_overview = data[
        "course_overview"
    ]

    render_preparation_header(

        student=student,

        progress=progress,

    )

    render_preparation_save_feedback(
        student["student_id"]
    )

    if not course_overview:

        st.info(
            "当前成绩单没有课程记录。"
        )

        return

    render_preparation_overview(
        statistics
    )

    st.divider()

    left_column, right_column = st.columns(2)

    with left_column:

        render_category_preparation_progress(
            statistics
        )

    with right_column:

        render_preparation_status_distribution(
            statistics
        )

    st.divider()

    render_course_preparation_management(

        student=student,

        course_overview=course_overview,

    )

    st.divider()

    render_knowledge_point_preparation_management(

        student=student,

        course_overview=course_overview,

    )

