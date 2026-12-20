
import streamlit as st

from services.student_service import get_student_by_id


# ==========================================
# Back to Student Detail
# ==========================================

if st.button(
    "返回学生详情",
    icon=":material/arrow_back:"
):

    st.switch_page(
        "views/student_detail.py"
    )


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

    st.warning("未选择学生或学生档案不存在。")

    st.stop()


# ==========================================
# Page Header
# ==========================================

st.title("学生成绩单分析")

st.caption("Transcript Analysis")

st.divider()


# ==========================================
# Student Information
# ==========================================

st.write(f"学生姓名：{student['name']}")

st.write(f"学生专业：{student['major']}")


# ==========================================
# Transcript Input
# ==========================================

transcript = student["documents"]["transcript"]

if transcript:

    st.write(transcript)

else:

    st.warning("当前学生尚未上传成绩单。")


# ==========================================
# Debug Output
# ==========================================

st.divider()

st.subheader("Output — JSON")

st.json({
    "student_id": student["student_id"],
    "name": student["name"],
    "major": student["major"],
    "transcript": transcript
})
