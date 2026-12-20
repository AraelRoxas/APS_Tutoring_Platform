
import streamlit as st
from repositories.student_repository import load_all_students

# ==========================================
# Page Configuration
# ==========================================

st.set_page_config(
    page_title="APS Tutoring Platform",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded"
)


# ==========================================
# Initialize Student Data
# ==========================================

if "students" not in st.session_state:

    with st.spinner("正在加载学生档案..."):

        st.session_state["students"] = (
            load_all_students()
        )

if "selected_student_id" not in st.session_state:

    st.session_state["selected_student_id"] = None

if "student_preview" not in st.session_state:

    st.session_state["student_preview"] = None

# ==========================================
# Page Definitions
# ==========================================

student_management = st.Page(
    "views/student_management.py",
    title="学生信息管理",
    icon=":material/group:",
    default=True
)

transcript_analysis = st.Page(
    "views/transcript_analysis.py",
    title="学生成绩单分析",
    icon=":material/description:"
)

tutoring_workspace = st.Page(
    "views/tutoring_workspace.py",
    title="APS 辅导工作台",
    icon=":material/school:"
)

program_matching = st.Page(
    "views/program_matching.py",
    title="课程分类与专业匹配",
    icon=":material/calculate:"
)

knowledge_base = st.Page(
    "views/knowledge_base.py",
    title="课程知识库管理",
    icon=":material/database:"
)

student_detail = st.Page(
    "views/student_detail.py",
    title="学生详情",
    icon=":material/person:"
)



# ==========================================
# Navigation
# ==========================================

navigation = st.navigation(
    [
        student_management,
        student_detail,
        transcript_analysis,
        tutoring_workspace,
        program_matching,
        knowledge_base
    ],
    position="hidden"
)

# ==========================================
# Sidebar
# ==========================================

with st.sidebar:
    st.title("APS 辅导平台")
    st.caption("APS Tutoring Assistant Platform")
    st.divider()
    st.page_link(student_management)
    st.page_link(tutoring_workspace)
    st.page_link(program_matching)
    st.page_link(knowledge_base)

# ==========================================
# Run Selected Page
# ==========================================

navigation.run()
