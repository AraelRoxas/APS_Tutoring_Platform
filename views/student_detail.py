import streamlit as st

from services.student_service import (
    get_student_by_id,
    update_student,
    delete_student
)

from ui.components import render_page_header, render_metric_cards
from ui.labels import get_student_status_label


# ==========================================
# Confirm Student Deletion
# ==========================================

@st.dialog("删除学生确认")
def confirm_delete_student(student_id: str):

    students = st.session_state["students"]

    student = get_student_by_id(
        students,
        student_id
    )

    if student is None:

        st.error("未找到指定学生。")

        return

    st.warning(
        f"确定删除学生 {student['name']} "
        f"({student.get('student_code')}) 的档案？"
    )

    st.write(
        "学生将从平台列表中移除，"
        "所有关联文件将保留在回收目录中。"
    )

    confirm_col, cancel_col = st.columns(2)

    with confirm_col:

        if st.button(
            "确认删除",
            type="primary",
            width="stretch"
        ):

            try:

                delete_student(
                    students,
                    student_id
                )

                preview = st.session_state.get(
                    "student_preview"
                )

                if (
                    preview
                    and preview["student_id"] == student_id
                ):

                    st.session_state["student_preview"] = None

                st.session_state["selected_student_id"] = None

                st.session_state["student_action_message"] = (
                    "学生档案已移入回收目录。"
                )

                st.switch_page(
                    "views/student_management.py"
                )

            except (ValueError, OSError) as error:

                st.error(f"删除失败：{error}")

    with cancel_col:

        if st.button(
            "取消",
            width="stretch"
        ):

            st.rerun()


# ==========================================
# Back to Student Management
# ==========================================

# ==========================================
# Retrieve Selected Student
# ==========================================

student_id = st.session_state.get(
    "selected_student_id"
)

students = st.session_state.get(
    "students",
    []
)

student = get_student_by_id(
    students,
    student_id
)

if student is None:

    if st.button("返回学生列表", icon=":material/arrow_back:"):
        st.switch_page("views/student_management.py")

    st.warning("未选择学生或学生档案不存在。")

    st.stop()


# ==========================================
# Page Header
# ==========================================

title_col, back_col = st.columns([8, 2], vertical_alignment="center")

with title_col:
    render_page_header(
        title=f"学生详情 — {student['name']}",
        subtitle="Student Profile"
    )

with back_col:
    if st.button("返回学生列表", icon=":material/arrow_back:", width="stretch"):
        st.switch_page("views/student_management.py")

message = st.session_state.pop(
    "student_detail_message",
    None
)

if message:
    st.success(message)

st.divider()

# ==========================================
# Student Data
# ==========================================

documents = student["documents"]

tutoring_records = student["tutoring_records"]

feedback_files = documents["tutoring_feedback"]

status = student.get(
    "status",
    "in_progress"
)

document_count = (
    int(bool(documents["transcript"]))
    + len(feedback_files)
    + int(bool(documents["summary_report"]))
)


# ==========================================
# Student Overview
# ==========================================

with st.container(border=True, key="student_profile_container"):

    info_col, action_col = st.columns(
        [8, 2],
        vertical_alignment="center"
    )

    # Student basic information
    with info_col:

        student_code = student.get("student_code")

        st.subheader(student["name"])
        if student_code:
            st.caption(student_code)

        st.write(f"专业：{student['major']}")

        st.write(f"辅导状态：{get_student_status_label(status)}")

    # Start tutoring button
    with action_col:

        with st.container(
            key="start_tutoring_container"
        ):

            if status == "analysing":

                if st.button(
                    "成绩单分析",
                    key="start_analysis",
                    icon=":material/analytics:",
                    type="primary"
                ):

                    st.session_state["selected_student_id"] = (
                        student["student_id"]
                    )

                    st.switch_page(
                        "views/transcript_analysis.py"
                    )

            else:

                if st.button(
                    "开始辅导",
                    key="start_tutoring",
                    icon=":material/school:",
                    type="primary"
                ):

                    st.session_state["selected_student_id"] = (
                        student["student_id"]
                    )

                    st.switch_page(
                        "views/tutoring_workspace.py"
                    )

    st.divider()

    # Student statistics
    render_metric_cards([
        {"label": "辅导次数", "value": len(tutoring_records)},
        {"label": "反馈文件", "value": len(feedback_files)},
        {"label": "关联文件", "value": document_count}
    ])


# ==========================================
# Edit Student Information
# ==========================================

with st.expander(
    "编辑学生信息",
    expanded=False
):

    with st.form(
        f"edit_student_{student_id}"
    ):

        name_col, major_col = st.columns(2)

        with name_col:

            edited_name = st.text_input(
                "学生姓名",
                value=student["name"]
            )

        with major_col:

            edited_major = st.text_input(
                "学生专业",
                value=student["major"]
            )

        # Control available student status options
        if status == "analysing":

            status_options = ["analysing"]

        else:

            status_options = [
                "in_progress",
                "completed"
            ]

        edited_status = st.radio(
            "辅导状态",
            options=status_options,
            index=status_options.index(status),
            format_func=get_student_status_label,
            horizontal=True,
            disabled=(status == "analysing"),
            key=f"edit_student_status_{student_id}"
        )

        if status == "analysing":

            st.caption(
                "完成成绩单分析并人工确认后，"
                "系统将自动进入辅导中状态。"
            )

        save_submitted = st.form_submit_button(
            "保存修改"
        )

    if save_submitted:

        try:

            update_student(
                students=students,
                student_id=student_id,
                name=edited_name,
                major=edited_major,
                status=edited_status
            )

            st.session_state["student_detail_message"] = (
                "学生信息修改成功，档案已同步。"
            )

            st.rerun()

        except (ValueError, OSError) as error:

            st.error(f"保存失败：{error}")

    st.divider()

    if st.button(
        "删除学生",
        icon=":material/delete:",
        key=f"delete_{student_id}"
    ):

        confirm_delete_student(student_id)


# ==========================================
# Student Profile Tabs
# ==========================================

records_tab, transcript_tab, feedback_tab, report_tab = st.tabs(
    [
        "辅导记录",
        "成绩单",
        "辅导反馈",
        "总结报告"
    ]
)

# ==========================================
# Tutoring Records
# ==========================================

with records_tab:

    if tutoring_records:

        st.json(tutoring_records)

    else:

        st.info("暂无辅导记录。")

    st.caption(
        "辅导记录后续由 APS 辅导工作台生成。"
    )


# ==========================================
# Transcript
# ==========================================

with transcript_tab:

    transcript = documents["transcript"]

    if transcript:

        st.write(transcript)

    else:

        st.info("尚未上传学生成绩单。")

    upload_col, analysis_col = st.columns(2)

    with upload_col:

        st.button(
            "上传成绩单",
            icon=":material/upload:",
            disabled=True
        )

    with analysis_col:

        if st.button(
            "进入成绩单分析",
            icon=":material/analytics:"
        ):

            st.switch_page(
                "views/transcript_analysis.py"
            )


# ==========================================
# Tutoring Feedback
# ==========================================

with feedback_tab:

    if feedback_files:

        for index, feedback in enumerate(
            feedback_files,
            start=1
        ):

            st.write(
                f"辅导反馈 {index}"
            )

            st.write(feedback)

    else:

        st.info("暂无辅导反馈文件。")

    st.button(
        "上传辅导反馈",
        icon=":material/upload:",
        disabled=True
    )


# ==========================================
# Summary Report
# ==========================================

with report_tab:

    summary_report = documents["summary_report"]

    if summary_report:

        st.write(summary_report)

    else:

        st.info("尚未生成辅导总结报告。")

    st.button(
        "上传总结报告",
        icon=":material/upload:",
        disabled=True
    )


# ==========================================
# Debug Output
# ==========================================

st.divider()

with st.expander("查看学生原始数据（JSON）"):

    st.json(student)
