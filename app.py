
import streamlit as st
from pathlib import Path

from repositories.student_repository import (
    load_all_students,
)

from ui.theme import initialize_ui

from ui.branding import (
    APP_NAME,
    render_sidebar_branding,
    render_sidebar_footer,
)

from services.tutoring_presentation_service import (
    PRESENTATION_MODE,
    TEACHER_MODE,
)

from views.tutoring.workspace_state import (
    initialize_workspace_state,
    is_workspace_active,
    get_workspace_mode,
    set_workspace_mode,
)


# ==========================================
# Page Configuration
# ==========================================

st.set_page_config(
    page_title=APP_NAME,
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)

CSS_PATH = (
    Path(__file__).resolve().parent
    / "assets"
    / "styles"
    / "compact.css"
)

if CSS_PATH.exists():

    st.markdown(
        f"<style>{CSS_PATH.read_text(encoding='utf-8')}</style>",
        unsafe_allow_html=True,
    )

st.markdown(
    """
    <style>

    /* 全局统计数字样式 */
    [data-testid="stMetricValue"],
    [data-testid="stMetricValue"] * {
        font-size: 30px !important;
        font-weight: 600 !important;
        color: #1E3A8A !important;
    }

    </style>
    """,
    unsafe_allow_html=True,
)

# ==========================================
# Initialize UI
# ==========================================

initialize_ui()

initialize_workspace_state()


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
    default=True,
)

transcript_analysis = st.Page(
    "views/transcript_analysis.py",
    title="学生成绩单分析",
    icon=":material/description:",
)

tutoring_workspace = st.Page(
    "views/tutoring_workspace.py",
    title="APS 辅导工作台",
    icon=":material/school:",
)

program_matching = st.Page(
    "views/program_matching.py",
    title="课程分类与专业匹配",
    icon=":material/calculate:",
)

knowledge_base = st.Page(
    "views/knowledge_base.py",
    title="课程知识库管理",
    icon=":material/database:",
)

student_detail = st.Page(
    "views/student_detail.py",
    title="学生详情",
    icon=":material/person:",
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
        knowledge_base,
    ],
    position="hidden",
)


# ==========================================
# Detect Current Page
# ==========================================

is_tutoring_page = (
    navigation.url_path
    == tutoring_workspace.url_path
)


# ==========================================
# Detect Presentation Mode
# ==========================================

is_presentation_mode = (
    is_tutoring_page
    and is_workspace_active()
    and get_workspace_mode() == PRESENTATION_MODE
)


# ==========================================
# Reset Invalid Presentation Mode
# ==========================================

if (
    not is_presentation_mode
    and get_workspace_mode() == PRESENTATION_MODE
):

    set_workspace_mode(
        TEACHER_MODE
    )


# ==========================================
# Presentation Layout
# ==========================================


def apply_presentation_layout() -> None:

    st.html(
        """
        <style>

        /* Hide global sidebar */

        [data-testid="stSidebar"],
        [data-testid="stSidebarCollapsedControl"],
        [data-testid="collapsedControl"],
        [data-testid="stSidebarCollapseButton"] {
            display: none !important;
        }

        /* Hide Streamlit toolbar */

        [data-testid="stHeader"],
        [data-testid="stToolbar"],
        [data-testid="stDecoration"] {
            display: none !important;
        }

        /* Expand presentation viewport */

        [data-testid="stMainBlockContainer"],
        .block-container {
            max-width: 100% !important;
            width: 100% !important;

            padding-top: 0.75rem !important;
            padding-bottom: 0.75rem !important;

            padding-left: clamp(
                12px, 1.5vw, 28px
            ) !important;

            padding-right: clamp(
                12px, 1.5vw, 28px
            ) !important;
        }

        /* Presentation background */

        [data-testid="stAppViewContainer"] {
            background: #F4F7FC;
        }

        </style>
        """
    )



# ==========================================
# Render Global Sidebar
# ==========================================

def render_global_sidebar() -> None:

    render_sidebar_branding()

    with st.sidebar:

        st.page_link(
            student_management
        )

        st.page_link(
            tutoring_workspace
        )

        st.page_link(
            program_matching
        )

        st.page_link(
            knowledge_base
        )

    render_sidebar_footer()


# ==========================================
# Apply Current Display Mode
# ==========================================

if is_presentation_mode:

    apply_presentation_layout()

else:

    render_global_sidebar()


# ==========================================
# Run Selected Page
# ==========================================

navigation.run()
