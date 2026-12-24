
import streamlit as st

from services.tutoring_report_service import (
    save_feedback_excel,
    save_summary_pdf,
    get_session_report_status,
    open_session_report_directory,
)

from views.tutoring.workspace_state import (
    get_current_student,
    get_current_session,
    apply_saved_session,
    refresh_workspace_context,
)


# ==========================================
# 1. Constants
# ==========================================

REPORT_KEY_PREFIX = "aps_report"

REPORT_LABELS = {

    "feedback_excel": {

        "title": "公司反馈表",

        "title_en": "Company Feedback",

        "format": "Excel",

        "icon": "material/table_view",

        "description": (
            "包含六项标准评分、综合评分"
            "及公司反馈建议。"
        ),

    },

    "summary_pdf": {

        "title": "学生学习报告",

        "title_en": "Student Report",

        "format": "PDF",

        "icon": "material/picture_as_pdf",

        "description": (
            "包含抽查结果、课堂总结、"
            "重点复习内容及课后作业。"
        ),

    },

}


# ==========================================
# 2. Get Report Widget Key
# ==========================================

def get_report_widget_key(
    student: dict,
    session: dict,
    name: str,
) -> str:

    return (
        f"{REPORT_KEY_PREFIX}_"
        f"{student['student_id']}_"
        f"{session['session_id']}_"
        f"{name}"
    )


# ==========================================
# 3. Format Report File Size
# ==========================================

def format_report_file_size(
    size_bytes: int | None,
) -> str:

    if size_bytes is None:

        return "—"

    if size_bytes < 1024:

        return f"{size_bytes} B"

    if size_bytes < 1024 * 1024:

        return (
            f"{size_bytes / 1024:.1f} KB"
        )

    return (
        f"{size_bytes / (1024 * 1024):.2f} MB"
    )


# ==========================================
# 4. Render Report Header
# ==========================================

def render_report_header() -> None:

    st.subheader(
        "辅导报告"
    )

    st.caption(
        "Tutoring Reports"
    )

    st.caption(
        "根据最近一次已保存的辅导数据"
        "生成公司反馈表和学生学习报告。"
    )


# ==========================================
# 5. Render Report Feedback
# ==========================================

def render_report_feedback(
    student: dict,
    session: dict,
) -> None:

    message_key = get_report_widget_key(

        student,

        session,

        "message",

    )

    message = st.session_state.pop(
        message_key,
        None,
    )

    if message is None:

        return

    if message["level"] == "success":

        st.toast(
            message["message"],
            icon=":material/check_circle:",
        )

    elif message["level"] == "error":

        st.error(
            message["message"]
        )

    else:

        st.info(
            message["message"]
        )


# ==========================================
# 6. Handle Report Generation
# ==========================================

def handle_report_generation(
    student: dict,
    session: dict,
    report_type: str,
) -> None:

    session_number = session[
        "session_info"
    ]["session_number"]

    label = REPORT_LABELS[
        report_type
    ]["title"]

    try:

        with st.spinner(
            f"正在生成{label}..."
        ):

            if report_type == "feedback_excel":

                result = save_feedback_excel(

                    student=student,

                    session_number=session_number,

                )

            elif report_type == "summary_pdf":

                result = save_summary_pdf(

                    student=student,

                    session_number=session_number,

                )

            else:

                raise ValueError(
                    "Unsupported report type."
                )

    except Exception as exc:

        st.error(
            f"{label}生成失败：{exc}"
        )

        return

    # Synchronize the saved session
    # with the current workspace.

    try:

        apply_saved_session(
            result["session"]
        )

    except Exception:

        try:

            refresh_workspace_context()

        except Exception as exc:

            recovery_key = (
                get_report_widget_key(

                    student,

                    session,

                    "workspace_refresh_required",

                )
            )

            st.session_state[
                recovery_key
            ] = True

            st.error(
                f"{label}已保存，"
                f"但工作空间刷新失败：{exc}"
            )

            return

    message_key = get_report_widget_key(

        student,

        session,

        "message",

    )

    st.session_state[message_key] = {

        "level": "success",

        "message": f"{label}已生成并保存。",

    }

    st.rerun()


# ==========================================
# 7. Render Report Status
# ==========================================

def render_report_status(
    status: dict,
) -> None:

    if status["exists"]:

        st.success(
            "报告已生成",
            icon=":material/check_circle:",
        )

        st.caption(
            "文件大小："
            + format_report_file_size(
                status["size_bytes"]
            )
        )

    elif status["registered"]:

        st.warning(
            "报告文件不存在，请重新生成。",
            icon=":material/warning:",
        )

    else:

        st.info(
            "尚未生成报告",
            icon=":material/info:",
        )

# ==========================================
# 8. Render Open Report Directory Button
# ==========================================

def render_open_report_directory(
    student: dict,
    session: dict,
    status: dict,
) -> None:

    has_reports = any(
        report["exists"]
        for report in status.values()
    )

    if st.button(
        "打开报告文件夹",
        icon=":material/folder_open:",
        use_container_width=True,
        disabled=not has_reports,
        key=get_report_widget_key(
            student,
            session,
            "open_report_directory",
        ),
    ):

        try:

            open_session_report_directory(
                student=student,
                session_number=session[
                    "session_info"
                ]["session_number"],
            )

        except Exception as exc:

            st.error(
                f"打开报告文件夹失败：{exc}"
            )

# ==========================================
# 9. Render Report Card
# ==========================================

def render_report_card(
    student: dict,
    session: dict,
    report_type: str,
    status: dict,
) -> None:

    label = REPORT_LABELS[
        report_type
    ]

    with st.container(border=True):

        st.markdown(
            f":{label['icon']}: "
            f"**{label['title']}**"
        )

        st.caption(
            f"{label['title_en']}"
            f" · {label['format']}"
        )

        st.caption(
            label["description"]
        )

        st.divider()

        render_report_status(
            status
        )

        button_label = (

            "重新生成"

            if status["registered"]

            else "生成报告"

        )

        button_key = (
            get_report_widget_key(

                student,

                session,

                f"generate_{report_type}",

            )
        )

        if st.button(

            label=button_label,

            key=button_key,

            type="primary",

            use_container_width=True,

            icon=":material/description:",

        ):

            handle_report_generation(

                student=student,

                session=session,

                report_type=report_type,

            )

            return


# ==========================================
# 10. Main Report View
# ==========================================

def render_report_view() -> None:

    student = get_current_student()

    session = get_current_session()

    recovery_key = get_report_widget_key(

        student,

        session,

        "workspace_refresh_required",

    )

    if st.session_state.get(
        recovery_key,
        False,
    ):

        try:

            refresh_workspace_context()

        except Exception as exc:

            st.warning(
                "报告已保存，但工作空间"
                "尚未完成数据同步。"
            )

            st.error(
                str(exc)
            )

            if st.button(

                "重新加载工作空间",

                key=get_report_widget_key(

                    student,

                    session,

                    "retry_refresh",

                ),

            ):

                st.rerun()

            return

        st.session_state.pop(
            recovery_key,
            None,
        )

        student = get_current_student()

        session = get_current_session()

    render_report_header()

    render_report_feedback(

        student,

        session,

    )

    try:

        status = get_session_report_status(

            student=student,

            session_number=session[
                "session_info"
            ]["session_number"],

        )

    except Exception as exc:

        st.error(
            f"读取报告状态失败：{exc}"
        )

        return

    excel_column, pdf_column = st.columns(2)

    with excel_column:

        render_report_card(

            student=student,

            session=session,

            report_type="feedback_excel",

            status=status["feedback_excel"],

        )

    with pdf_column:

        render_report_card(

            student=student,

            session=session,

            report_type="summary_pdf",

            status=status["summary_pdf"],

        )

    render_open_report_directory(

        student=student,

        session=session,

        status=status,

    )

    st.caption(
        "报告仅包含已保存的数据。"
        "修改评分、课堂总结或课后作业后，"
        "请重新生成对应报告。"
    )
