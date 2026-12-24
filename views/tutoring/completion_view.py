
import streamlit as st

from services.tutoring_lifecycle_service import (
    complete_tutoring_session,
)

from services.tutoring_report_service import (
    save_feedback_excel,
    save_summary_pdf,
    get_session_report_status,
    open_session_report_directory,
)

from views.tutoring.workspace_state import (
    get_current_student,
    get_current_session,
    set_workspace_completion_result,
    get_workspace_completion_result,
    clear_workspace_completion_result,
)


# ==========================================
# 1. Constants
# ==========================================

COMPLETION_KEY_PREFIX = "aps_completion"

COMPLETION_REPORT_CONFIG = {

    "feedback_excel": {
        "title": "公司反馈表",
        "format": "Excel",
        "icon": ":material/table_view:",
    },

    "summary_pdf": {
        "title": "学生学习报告",
        "format": "PDF",
        "icon": ":material/picture_as_pdf:",
    },

}


# ==========================================
# 2. Get Completion Widget Key
# ==========================================

def get_completion_widget_key(
    session: dict,
    name: str,
) -> str:

    return (
        f"{COMPLETION_KEY_PREFIX}_"
        f"{session['session_id']}_"
        f"{name}"
    )


# ==========================================
# 3. Complete Current Tutoring Session
# ==========================================

def handle_session_completion(
    student: dict,
    session: dict,
    phase_completed: bool,
) -> None:

    try:

        with st.spinner(
            "正在保存辅导记录并生成报告..."
        ):

            result = complete_tutoring_session(

                student=student,

                session_number=session[
                    "session_info"
                ]["session_number"],

                expected_session=session,

                phase_completed=phase_completed,

            )

    except Exception as exc:

        st.error(
            f"结束辅导失败：{exc}"
        )

        return

    set_workspace_completion_result(
        result
    )

    st.rerun()


# ==========================================
# 4. Render Completion Header
# ==========================================

def render_completion_header() -> None:

    st.subheader(
        "结束本次辅导"
    )

    st.caption(
        "COMPLETE TUTORING SESSION"
    )


# ==========================================
# 5. Render Completion Form
# ==========================================

def render_completion_form(
    student: dict,
    session: dict,
) -> None:

    with st.container(border=True):

        phase_completed = st.radio(

            "当前辅导阶段是否完成？",

            options=[True, False],

            format_func=lambda value: (
                "已完成"
                if value
                else "未完成"
            ),

            index=0,

            horizontal=True,

            key=get_completion_widget_key(
                session,
                "phase_completed",
            ),

        )

        if phase_completed:

            if session["session_info"]["phase"] == 4:

                st.caption(
                    "结束后将完成全部辅导阶段。"
                )

            else:

                st.caption(
                    "下次辅导将进入下一阶段。"
                )

        else:

            st.caption(
                "下次辅导将继续当前阶段。"
            )

        if st.button(

            "结束本次辅导",

            type="primary",

            use_container_width=True,

            icon=":material/check_circle:",

            key=get_completion_widget_key(
                session,
                "complete",
            ),

        ):

            handle_session_completion(

                student=student,

                session=session,

                phase_completed=phase_completed,

            )


# ==========================================
# 6. Render Completion View
# ==========================================

def render_completion_view() -> None:

    student = get_current_student()

    session = get_current_session()

    render_completion_header()

    render_completion_form(

        student=student,

        session=session,

    )


# ==========================================
# 7. Render Completion Result Header
# ==========================================

def render_completion_result_header(
    result: dict,
) -> None:

    student = result["student"]

    session_number = result["session_number"]

    st.title(
        f"{student['name']}"
        f"第{session_number}次APS专业辅导"
    )

    st.caption(
        "TUTORING SESSION COMPLETED"
    )

    st.success(
        "本次辅导已结束，辅导记录已保存。",
        icon=":material/check_circle:",
    )

    if result["all_phases_completed"]:

        st.success(
            "全部专业辅导阶段已完成。"
        )

    elif result["phase_completed"]:

        st.info(
            "当前辅导阶段已完成，"
            "下次进入下一阶段。"
        )

    else:

        st.info(
            "下次辅导将继续当前阶段。"
        )


# ==========================================
# 8. Retry Report Generation
# ==========================================

def retry_completion_report(
    result: dict,
    report_type: str,
) -> None:

    student = result["student"]

    session_number = result["session_number"]

    generators = {

        "feedback_excel": save_feedback_excel,

        "summary_pdf": save_summary_pdf,

    }

    try:

        with st.spinner(
            "正在生成报告..."
        ):

            report = generators[report_type](

                student=student,

                session_number=session_number,

            )

    except Exception as exc:

        st.error(
            f"报告生成失败：{exc}"
        )

        return

    result["session"] = report["session"]

    result["reports"][report_type] = {

        "reference": report["reference"],

        "filename": report["filename"],

        "mime": report["mime"],

        "size_bytes": report["size_bytes"],

    }

    result["report_errors"].pop(
        report_type,
        None,
    )

    result["reports_pending"] = bool(
        result["report_errors"]
    )

    result["post_completion_errors"] = [

        error

        for error in result["post_completion_errors"]

        if not error.startswith(
            f"{report_type}:"
        )

    ]

    set_workspace_completion_result(
        result
    )

    st.rerun()


# ==========================================
# 9. Render Completion Report Card
# ==========================================

def render_completion_report_card(
    result: dict,
    report_type: str,
    status: dict,
) -> None:

    config = COMPLETION_REPORT_CONFIG[
        report_type
    ]

    session = result["session"]

    generation_error = result[
        "report_errors"
    ].get(report_type)

    with st.container(border=True):

        st.markdown(
            f"{config['icon']} "
            f"**{config['title']}**"
        )

        st.caption(
            config["format"]
        )

        if generation_error:

            st.error(
                f"报告生成失败：{generation_error}"
            )

        elif status["exists"]:

            st.success(
                "报告已生成",
                icon=":material/check_circle:",
            )

        else:

            st.info(
                "报告尚未生成。"
            )

        # Retry failed or missing reports.

        if generation_error or not status["exists"]:

            if st.button(

                "重新生成报告",

                type="primary",

                use_container_width=True,

                icon=":material/refresh:",

                key=get_completion_widget_key(
                    session,
                    f"retry_{report_type}",
                ),

            ):

                retry_completion_report(

                    result=result,

                    report_type=report_type,

                )


# ==========================================
# 10. Render Open Report Directory Button
# ==========================================

def render_completion_open_directory(
    result: dict,
    report_status: dict,
) -> None:

    has_reports = any(

        status["exists"]

        for status in report_status.values()

    )

    if st.button(

        "打开报告文件夹",

        use_container_width=True,

        icon=":material/folder_open:",

        disabled=not has_reports,

        key=get_completion_widget_key(

            result["session"],

            "open_report_directory",

        ),

    ):

        try:

            open_session_report_directory(

                student=result["student"],

                session_number=result["session_number"],

            )

        except Exception as exc:

            st.error(
                f"打开报告文件夹失败：{exc}"
            )


# ==========================================
# 11. Render Completion Reports
# ==========================================

def render_completion_reports(
    result: dict,
) -> None:

    st.subheader(
        "辅导报告"
    )

    st.caption(
        "TUTORING REPORTS"
    )

    try:

        report_status = get_session_report_status(

            student=result["student"],

            session_number=result["session_number"],

        )

    except Exception as exc:

        st.error(
            f"读取报告状态失败：{exc}"
        )

        if st.button(

            "重新读取报告状态",

            key=get_completion_widget_key(

                result["session"],

                "reload_reports",

            ),

        ):

            st.rerun()

        return

    left, right = st.columns(2)

    with left:

        render_completion_report_card(

            result=result,

            report_type="feedback_excel",

            status=report_status["feedback_excel"],

        )

    with right:

        render_completion_report_card(

            result=result,

            report_type="summary_pdf",

            status=report_status["summary_pdf"],

        )

    render_completion_open_directory(

        result=result,

        report_status=report_status,

    )


# ==========================================
# 12. Render Completion Return Button
# ==========================================

def render_completion_return_button(
    result: dict,
) -> None:

    if st.button(

        "返回辅导管理",

        type="primary",

        use_container_width=True,

        icon=":material/arrow_back:",

        key=get_completion_widget_key(

            result["session"],

            "return",

        ),

    ):

        clear_workspace_completion_result()

        st.rerun()


# ==========================================
# 13. Render Completion Result View
# ==========================================

def render_completion_result_view() -> None:

    result = get_workspace_completion_result()

    if result is None:

        return

    render_completion_result_header(
        result
    )

    st.divider()

    render_completion_reports(
        result
    )

    st.divider()

    render_completion_return_button(
        result
    )
