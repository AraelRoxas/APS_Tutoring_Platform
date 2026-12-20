
import streamlit as st

from services.student_service import (
    add_student,
    filter_students,
    get_student_overview
)
from repositories.student_repository import load_all_students
from services.student_service import sort_students_by_latest_date

# ==========================================
# Page Header
# ==========================================


# ==========================================
# Page Header
# ==========================================

title_col, refresh_col = st.columns(
    [8, 2],
    vertical_alignment="center"
)

with title_col:

    st.title("学生信息管理")

    st.caption("Student Management")

with refresh_col:

    if st.button(
        "刷新学生数据",
        icon=":material/refresh:",
        width="stretch"
    ):

        with st.spinner("正在重新加载学生档案..."):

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

students = st.session_state["students"]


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
# Add Student
# ==========================================

with st.expander("新增学生", expanded=False):

    with st.form(
        "student_input_form",
        clear_on_submit=True
    ):

        name = st.text_input("学生姓名")

        major = st.text_input("学生专业")

        source = st.radio(
            label="学生来源",
            options=["headquarters", "branch"],
            format_func=lambda value: {
                "headquarters": "总部",
                "branch": "分部"
            }[value],
            horizontal=True,
            index=None
        )

        submitted = st.form_submit_button(
            "创建学生档案"
        )

    if submitted:

        try:

            student = add_student(
                students=students,
                name=name,
                major=major,
                source=source
            )

            # Store selected student
            st.session_state["selected_student_id"] = (
                student["student_id"]
            )

            st.session_state["student_preview"] = student

            # Store success message
            st.session_state["student_detail_message"] = (
                f"学生 {student['name']} "
                f"({student['student_code']}) 创建成功。"
            )

            # Navigate to student detail page
            st.switch_page("views/student_detail.py")

        except (ValueError, OSError) as error:

            st.error(f"创建学生失败：{error}")



# ==========================================
# Student List Header
# ==========================================

st.divider()

st.subheader("学生列表")

st.write(f"当前学生总数：{len(students)}")


# ==========================================
# Student Status Statistics
# ==========================================

analysing_count = len(
    filter_students(students, "analysing")
)

in_progress_count = len(
    filter_students(students, "in_progress")
)

completed_count = len(
    filter_students(students, "completed")
)

status_labels = {
    "analysing": f"待分析 ({analysing_count})",
    "in_progress": f"辅导中 ({in_progress_count})",
    "completed": f"已完成 ({completed_count})"
}


# ==========================================
# Status Navigation and Search
# ==========================================

nav_col, search_col = st.columns(
    [7, 3],
    vertical_alignment="center"
)

with nav_col:

    selected_status = st.segmented_control(
    label="辅导状态",
    options=[
        "analysing",
        "in_progress",
        "completed"
    ],
    format_func=lambda status: status_labels[status],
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


# ==========================================
# Filter Students
# ==========================================

filtered_students = filter_students(
    students=students,
    status=selected_status or "in_progress",
    search_name=search_name
)

# Sort students by latest tutoring date
filtered_students = sort_students_by_latest_date(
    filtered_students
)

# ==========================================
# Student List Layout
# ==========================================

column_widths = [
    1.5,  # Student name
    0.5,  # Empty spacing
    3.0,  # Major
    1.2,  # Tutoring count
    1.8,  # Latest tutoring date
    2.0   # Completed stage
]


# ==========================================
# Student List Header
# ==========================================

header_cols = st.columns(column_widths)

header_cols[0].markdown("**姓名**")

header_cols[2].markdown("**专业**")

header_cols[3].markdown("**辅导次数**")

header_cols[4].markdown("**最近辅导日期**")

header_cols[5].markdown("**完成阶段**")

st.divider()


# ==========================================
# Student List Rows
# ==========================================

if filtered_students:

    for student in filtered_students:

        overview = get_student_overview(student)

        cols = st.columns(
            column_widths,
            vertical_alignment="center"
        )

        # Student name and navigation
        with cols[0]:

            if st.button(
                label=overview["name"],
                key=f"student_{overview['student_id']}",
                width="content"
            ):

                st.session_state["selected_student_id"] = (
                    overview["student_id"]
                )

                st.switch_page(
                    "views/student_detail.py"
                )

        # cols[1] is reserved for spacing

        # Student major
        with cols[2]:

            st.write(overview["major"])

        # Tutoring count
        with cols[3]:

            st.write(
                f"{overview['tutoring_count']} 次"
            )

        # Latest tutoring date
        with cols[4]:

            st.write(
                overview["latest_tutoring_date"]
            )

        # Completed stage
        with cols[5]:

            st.write(
                overview["completed_stage"]
            )

else:

    st.info("暂无符合条件的学生。")


st.caption(
    f"当前显示：{len(filtered_students)} 名学生"
)

