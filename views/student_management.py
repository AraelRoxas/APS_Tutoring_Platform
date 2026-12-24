
import streamlit as st

from repositories.student_repository import (
    load_all_students
)

from services.student_service import (
    add_student,
    filter_students,
    get_student_overview,
    sort_students_by_latest_date
)

from ui.components import (
    render_page_header,
    render_metric_cards,
    render_section_header
)

from ui.labels import (
    get_student_status_label
)


# ==========================================
# Page Header
# ==========================================

title_col, refresh_col = st.columns(
    [8, 2],
    vertical_alignment="center"
)

with title_col:

    render_page_header(
        title="学生信息管理",
        subtitle="Student Management"
    )

with refresh_col:

    if st.button(
        "刷新学生数据",
        icon=":material/refresh:",
        width="stretch"
    ):

        with st.spinner(
            "正在重新加载学生档案..."
        ):

            st.session_state["students"] = (
                load_all_students()
            )

        st.rerun()

st.divider()


# ==========================================
# Initialize Session State
# ==========================================

students = st.session_state["students"]

if "student_preview" not in st.session_state:

    st.session_state["student_preview"] = None

if "selected_student_id" not in st.session_state:

    st.session_state["selected_student_id"] = None


# ==========================================
# Action Message
# ==========================================

message = st.session_state.pop(
    "student_action_message",
    None
)

if message:

    st.success(message)


# ==========================================
# Student Status Statistics
# ==========================================

student_statuses = [
    "analysing",
    "in_progress",
    "completed"
]

status_counts = {
    status: len(
        filter_students(students, status)
    )
    for status in student_statuses
}

status_labels = {
    status: (
        f"{get_student_status_label(status)} "
        f"({status_counts[status]})"
    )
    for status in student_statuses
}


# ==========================================
# Student Overview Cards
# ==========================================

render_metric_cards(
    [
        {
            "label": "学生总数",
            "value": len(students)
        },
        {
            "label": "待分析",
            "value": status_counts["analysing"]
        },
        {
            "label": "辅导中",
            "value": status_counts["in_progress"]
        },
        {
            "label": "已完成",
            "value": status_counts["completed"]
        }
    ]
)


# ==========================================
# Add Student
# ==========================================

with st.expander(
    "新增学生",
    expanded=False,
    icon=":material/person_add:"
):

    with st.form(
        "student_input_form",
        clear_on_submit=True
    ):

        name_col, major_col, source_col = (
            st.columns(
                [2, 3, 2],
                vertical_alignment="center"
            )
        )

        with name_col:

            name = st.text_input(
                "学生姓名",
                placeholder="请输入学生姓名"
            )

        with major_col:

            major = st.text_input(
                "学生专业",
                placeholder="请输入本科专业"
            )

        with source_col:

            source = st.radio(
                label="学生来源",
                options=[
                    "headquarters",
                    "branch"
                ],
                format_func=lambda value: {
                    "headquarters": "总部",
                    "branch": "分部"
                }[value],
                horizontal=True,
                index=None
            )

        submitted = st.form_submit_button(
            "创建学生档案",
            icon=":material/person_add:",
            type="primary"
        )

    if submitted:

        try:

            student = add_student(
                students=students,
                name=name,
                major=major,
                source=source
            )

            st.session_state[
                "selected_student_id"
            ] = student["student_id"]

            st.session_state[
                "student_preview"
            ] = student

            st.session_state[
                "student_detail_message"
            ] = (
                f"学生 {student['name']} "
                f"({student['student_code']}) "
                f"创建成功。"
            )

            st.switch_page(
                "views/student_detail.py"
            )

        except (ValueError, OSError) as error:

            st.error(
                f"创建学生失败：{error}"
            )


# ==========================================
# Student List Container
# ==========================================

with st.container(
    border=True,
    key="student_list_container"
):

    # ======================================
    # Student List Header
    # ======================================

    list_title_col, list_count_col = (
        st.columns(
            [7, 3],
            vertical_alignment="center"
        )
    )

    with list_title_col:

        render_section_header(
            "学生列表"
        )

    with list_count_col:

        list_count_placeholder = st.empty()


    # ======================================
    # Status Navigation and Search
    # ======================================

    nav_col, search_col = st.columns(
        [7, 3],
        vertical_alignment="center"
    )

    with nav_col:

        selected_status = st.segmented_control(
            label="辅导状态",
            options=student_statuses,
            format_func=lambda status: (
                status_labels[status]
            ),
            default="in_progress",
            selection_mode="single",
            label_visibility="collapsed",
            key="student_status_filter"
        )

    with search_col:

        search_name = st.text_input(
            label="搜索学生",
            placeholder="搜索学生姓名",
            label_visibility="collapsed",
            key="student_name_search"
        )


    # ======================================
    # Filter and Sort Students
    # ======================================

    filtered_students = filter_students(
        students=students,
        status=selected_status or "in_progress",
        search_name=search_name
    )

    filtered_students = (
        sort_students_by_latest_date(
            filtered_students
        )
    )

    list_count_placeholder.caption(
        f"当前显示：{len(filtered_students)} 名学生"
    )


    # ======================================
    # Student List Layout
    # ======================================

    column_widths = [
        1.6,  # Student name
        3.0,  # Major
        1.2,  # Tutoring count
        1.8,  # Latest tutoring date
        2.0   # Completed stage
    ]


    # ======================================
    # Student List Column Headers
    # ======================================

    header_cols = st.columns(
        column_widths,
        vertical_alignment="center"
    )

    header_cols[0].markdown("**姓名**")

    header_cols[1].markdown("**专业**")

    header_cols[2].markdown("**辅导次数**")

    header_cols[3].markdown(
        "**最近辅导日期**"
    )

    header_cols[4].markdown("**完成阶段**")

    st.divider()


    # ======================================
    # Student List Rows
    # ======================================

    if filtered_students:

        for student in filtered_students:

            overview = get_student_overview(
                student
            )

            cols = st.columns(
                column_widths,
                vertical_alignment="center"
            )

            # Student name and navigation

            with cols[0]:

                if st.button(
                    label=overview["name"],
                    key=(
                        f"student_"
                        f"{overview['student_id']}"
                    ),
                    width="content"
                ):

                    st.session_state[
                        "selected_student_id"
                    ] = overview["student_id"]

                    st.switch_page(
                        "views/student_detail.py"
                    )


            # Student major

            with cols[1]:

                st.write(
                    overview["major"]
                )


            # Tutoring count

            with cols[2]:

                st.write(
                    f"{overview['tutoring_count']} 次"
                )


            # Latest tutoring date

            with cols[3]:

                st.write(
                    overview["latest_tutoring_date"]
                )


            # Completed stage

            with cols[4]:

                st.write(
                    overview["completed_stage"]
                )

    else:

        st.info(
            "暂无符合条件的学生。"
        )
