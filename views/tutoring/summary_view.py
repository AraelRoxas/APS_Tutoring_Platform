
from copy import deepcopy

import streamlit as st

from services.tutoring_summary_service import (
    SUMMARY_FIELDS,
    SUMMARY_FIELD_LABELS,
    PREPARATION_LABELS,
    get_summary_context,
    generate_recommendations_from_summary,
    save_session_summary,
    add_homework_task,
    update_homework_task,
    remove_homework_task,
    update_homework_instructions,
    save_homework_review,
)

from views.tutoring.workspace_state import (
    get_current_student,
    get_current_session,
    apply_saved_session,
    refresh_workspace_context,
)

from views.tutoring.report_view import (
    render_report_view,
)

from views.tutoring.completion_view import (
    render_completion_view,
)

# ==========================================
# 1. Constants
# ==========================================

SUMMARY_KEY_PREFIX = "aps_summary"

SUMMARY_PLACEHOLDERS = {

    "overall_performance": (
        "总结学生本次课堂的整体表现……"
    ),

    "strengths": (
        "记录学生已经掌握的知识及表现较好的方面……"
    ),

    "weaknesses": (
        "记录知识掌握、语言表达或分析能力方面的不足……"
    ),

    "improvement_suggestions": (
        "提出具体、可执行的改进建议……"
    ),

}


# ==========================================
# 2. Widget Key
# ==========================================

def get_summary_widget_key(
    student: dict,
    session: dict,
    name: str,
) -> str:

    return (
        f"{SUMMARY_KEY_PREFIX}_"
        f'{student["student_id"]}_'
        f'{session["session_id"]}_'
        f"{name}"
    )


# ==========================================
# 3. Render Summary Header
# ==========================================

def render_summary_header(
    context: dict,
) -> None:

    st.subheader("课堂总结")

    st.caption("Session Summary")

    st.caption(context["title"])


# ==========================================
# 4. Render Assessment Statistics
# ==========================================

def render_summary_statistics(
    context: dict,
) -> None:

    st.markdown("### 本次课堂概况")

    assessment = context[
        "assessment_summary"
    ]

    statistics = assessment[
        "statistics"
    ]

    col1, col2, col3 = st.columns(3)

    col1.metric(

        "课程抽查次数",

        statistics["course_assessment_count"],

    )

    col2.metric(

        "知识点抽查次数",

        statistics["knowledge_assessment_count"],

    )

    col3.metric(

        "涉及课程数量",

        statistics["total_involved_course_count"],

    )

    col4, col5, col6 = st.columns(3)

    col4.metric(

        "已抽查课程",

        statistics["unique_course_assessment_count"],

    )

    col5.metric(

        "已抽查知识点",

        statistics["unique_knowledge_point_count"],

    )

    col6.metric(

        "重复抽查次数",

        (
            statistics["repeated_course_assessment_count"]
            + statistics["repeated_knowledge_assessment_count"]
        ),

    )

    if statistics["total_assessment_count"] == 0:

        st.info(
            "本次课堂暂未记录课程或知识点抽查。"
        )


# ==========================================
# 5. Render Preparation Status Distribution
# ==========================================

def render_summary_status_distribution(
    context: dict,
) -> None:

    assessment = context[
        "assessment_summary"
    ]

    course_distribution = assessment[
        "course_status_distribution"
    ]

    knowledge_distribution = assessment[
        "knowledge_status_distribution"
    ]

    with st.expander(
        "查看本次抽查结果分布",
        expanded=False,
    ):

        rows = []

        for status, label in PREPARATION_LABELS.items():

            rows.append({

                "准备状态": label,

                "课程数量": (
                    course_distribution[status]
                ),

                "知识点数量": (
                    knowledge_distribution[status]
                ),

            })

        st.dataframe(

            rows,

            hide_index=True,

            use_container_width=True,

        )

        st.caption(
            "同一课程或知识点仅统计本次课堂最新抽查结果。"
        )


# ==========================================
# 6. Render Courses Requiring Attention
# ==========================================

def render_courses_requiring_attention(
    context: dict,
) -> None:

    courses = context[
        "assessment_summary"
    ]["courses_requiring_attention"]

    st.markdown("#### 需要进一步准备的课程")

    if not courses:

        st.caption(
            "本次课程抽查中暂无标记为未准备或待优化的课程。"
        )

        return

    rows = []

    for course in courses:

        rows.append({

            "课程编号": course["course_no"],

            "课程名称": course["course_name"],

            "准备状态": PREPARATION_LABELS.get(

                course["preparation_status"],

                course["preparation_status"],

            ),

            "评价": course["comment"],

        })

    st.dataframe(

        rows,

        hide_index=True,

        use_container_width=True,

    )


# ==========================================
# 7. Render Knowledge Requiring Attention
# ==========================================

def render_knowledge_requiring_attention(
    context: dict,
) -> None:

    knowledge = context[
        "assessment_summary"
    ]["knowledge_requiring_attention"]

    st.markdown("#### 需要重点复习的知识点")

    if not knowledge:

        st.caption(
            "本次知识点抽查中暂无标记为未准备或待优化的知识点。"
        )

        return

    rows = []

    for point in knowledge:

        rows.append({

            "课程名称": point["course_name"],

            "知识模块": point["topic"],

            "知识点": point["knowledge_point"],

            "掌握评分": point["knowledge_score"],

            "准备状态": PREPARATION_LABELS.get(

                point["preparation_status"],

                point["preparation_status"],

            ),

            "评价": point["comment"],

        })

    st.dataframe(

        rows,

        hide_index=True,

        use_container_width=True,

    )


# ==========================================
# 8. Render Assessment Summary
# ==========================================

def render_assessment_summary(
    context: dict,
) -> None:

    render_summary_statistics(
        context
    )

    render_summary_status_distribution(
        context
    )

    st.divider()

    st.markdown("### 重点复习内容")

    st.caption(
        "根据本次课堂最新抽查结果自动整理。"
    )

    render_courses_requiring_attention(
        context
    )

    render_knowledge_requiring_attention(
        context
    )


# ==========================================
# 9. Initialize Summary Form State
# ==========================================

def initialize_summary_form_state(
    student: dict,
    session: dict,
    context: dict,
) -> None:
    def key(name):
        return get_summary_widget_key(student, session, name)

    for name in st.session_state.pop(key("pending_widget_resets"), []):
        st.session_state.pop(key(name), None)

    current = {
        f"field_{field}": context["summary"][field]
        for field in SUMMARY_FIELDS
    }
    current["recommendations"] = context["feedback_recommendations"]
    homework = context["homework"]
    current["homework_precautions"] = homework["precautions"]
    current["next_session_plan"] = homework["next_session_plan"]

    for task in homework["tasks"]:
        current[f"homework_content_{task['task_id']}"] = task["content"]

    for task in context["previous_homework"]:
        prefix = f"review_{task['source_session_number']}_{task['task_id']}"
        current[f"{prefix}_status"] = task["status"]
        current[f"{prefix}_comment"] = task["comment"]

    snapshot_key = key("saved_widget_snapshot")
    previous = st.session_state.get(snapshot_key, {})

    # Synchronize only fields whose persisted values have changed.
    for name, value in current.items():
        widget_key = key(name)
        if name not in previous or previous[name] != value or widget_key not in st.session_state:
            st.session_state[widget_key] = value

    for name in previous.keys() - current.keys():
        st.session_state.pop(key(name), None)

    st.session_state[snapshot_key] = deepcopy(current)


# ==========================================
# 10. Render Individual Learning Feedback
# ==========================================

def render_learning_feedback(
    student: dict,
    session: dict,
) -> dict:

    st.markdown("### 个性化学习反馈")

    st.caption(
        "结合本次课堂表现填写学习总结及改进建议。"
    )

    summary = {}

    for field in SUMMARY_FIELDS:

        summary[field] = st.text_area(

            SUMMARY_FIELD_LABELS[field],

            placeholder=SUMMARY_PLACEHOLDERS[field],

            height=68,

            key=get_summary_widget_key(

                student,

                session,

                f"field_{field}",

            ),

        ).strip()

    return summary


# ==========================================
# 11. Handle Recommendation Generation
# ==========================================

def handle_generate_recommendations(
    student: dict,
    session: dict,
) -> None:

    message_key = get_summary_widget_key(

        student,

        session,

        "message",

    )

    summary = {

        field: st.session_state.get(

            get_summary_widget_key(

                student,

                session,

                f"field_{field}",

            ),

            "",

        ).strip()

        for field in SUMMARY_FIELDS

    }

    try:

        recommendations = (
            generate_recommendations_from_summary(

                session=session,

                summary=summary,

            )
        )

    except Exception as exc:

        st.session_state[message_key] = {

            "level": "error",

            "message": (
                f"生成辅导建议失败：{exc}"
            ),

        }

        return

    recommendation_key = get_summary_widget_key(

        student,

        session,

        "recommendations",

    )

    st.session_state[recommendation_key] = (
        recommendations
    )

    st.session_state[message_key] = {

        "level": "success",

        "message": (
            "辅导建议已生成，可以直接编辑。"
        ),

    }


# ==========================================
# 12. Render Company Recommendations
# ==========================================

def render_company_recommendations(
    student: dict,
    session: dict,
) -> str:

    st.markdown("### 公司辅导建议")

    st.caption(
        "根据本次抽查记录、课堂总结及已保存的课后任务生成。"
    )

    st.button(

        "生成辅导建议",

        icon=":material/auto_awesome:",

        key=get_summary_widget_key(

            student,

            session,

            "generate_recommendations",

        ),

        on_click=handle_generate_recommendations,

        kwargs={

            "student": student,

            "session": session,

        },

    )

    recommendations = st.text_area(

        "辅导建议",

        height=300,

        placeholder=(
            "点击上方按钮自动生成，"
            "也可以直接填写辅导建议……"
        ),

        key=get_summary_widget_key(

            student,

            session,

            "recommendations",

        ),

        label_visibility="collapsed",

    )

    st.caption(
        "重新生成将替换当前建议内容，"
        "生成后仍可手动修改。"
    )

    return recommendations.strip()


# ==========================================
# 13. Handle Summary Save
# ==========================================

def handle_summary_save(
    student: dict,
    session: dict,
    summary: dict,
    recommendations: str,
) -> None:
    execute_summary_operation(
        student=student,
        session=session,
        operation=save_session_summary,
        success_message="课堂总结已保存。",
        summary=summary,
        recommendations=recommendations,
    )


# ==========================================
# 14. Render Summary Feedback
# ==========================================

def render_summary_feedback(
    student: dict,
    session: dict,
) -> None:

    message_key = get_summary_widget_key(

        student,

        session,

        "message",

    )

    message = st.session_state.pop(

        message_key,

        None,

    )

    if not message:

        return

    if message["level"] == "success":

        st.toast(

            message["message"],

            icon="✅",

        )

    elif message["level"] == "warning":

        st.warning(message["message"])

    elif message["level"] == "error":

        st.error(
            message["message"]
        )

    else:

        st.info(
            message["message"]
        )


# ==========================================
# 15. Render Summary Save Section
# ==========================================

def render_summary_save_section(
    student: dict,
    session: dict,
    context: dict,
    summary: dict,
    recommendations: str,
) -> None:

    st.markdown("### 保存课堂总结")

    completed_count = sum(

        bool(summary[field].strip())

        for field in SUMMARY_FIELDS

    )

    total_count = len(
        SUMMARY_FIELDS
    )

    col1, col2 = st.columns(2)

    col1.metric(

        "学习反馈完成情况",

        f"{completed_count} / {total_count}",

    )

    col2.metric(

        "公司辅导建议",

        "已填写" if recommendations else "未填写",

    )

    st.progress(
        completed_count / total_count
    )

    has_changes = (

        summary != context["summary"]

        or recommendations
        != context["feedback_recommendations"]

    )

    if has_changes:

        st.info(
            "当前课堂总结存在尚未保存的修改。"
        )

    elif completed_count or recommendations:

        st.success(
            "当前课堂总结已保存。"
        )

    else:

        st.caption(
            "当前尚未填写课堂总结。"
        )

    if st.button(

        "保存课堂总结",

        type="primary",

        use_container_width=True,

        disabled=not has_changes,

        key=get_summary_widget_key(

            student,

            session,

            "save_summary",

        ),

    ):

        handle_summary_save(

            student=student,

            session=session,

            summary=summary,

            recommendations=recommendations,

        )


# ==========================================
# 16. Execute Summary Operation
# ==========================================

def execute_summary_operation(
    student: dict,
    session: dict,
    operation,
    success_message: str,
    **kwargs,
) -> None:
    message_key = get_summary_widget_key(student, session, "message")
    recovery_key = get_summary_widget_key(
        student, session, "workspace_refresh_required"
    )
    reset_key = get_summary_widget_key(student, session, "pending_widget_resets")

    try:
        saved_session = operation(
            student=student,
            session_number=session["session_info"]["session_number"],
            expected_session=session,
            **kwargs,
        )
    except Exception as exc:
        st.error(f"保存失败：{exc}")
        return

    # Schedule widget cleanup before the next render, not after creation.
    if operation is add_homework_task:
        st.session_state[reset_key] = ["new_homework_content"]
    elif operation is remove_homework_task:
        st.session_state[reset_key] = [
            f"homework_content_{kwargs['task_id']}"
        ]

    try:
        apply_saved_session(saved_session)
    except Exception:
        try:
            refresh_workspace_context()
        except Exception as exc:
            st.session_state[recovery_key] = True
            st.session_state[message_key] = {
                "level": "warning",
                "message": f"数据已保存，但工作台刷新失败：{exc}",
            }
            st.rerun()

    st.session_state[message_key] = {
        "level": "success",
        "message": success_message,
    }
    st.rerun()


# ==========================================
# 17. Render Homework Statistics
# ==========================================

def render_homework_statistics(
    context: dict,
) -> None:

    homework = context["homework"]

    tasks = homework["tasks"]

    col1, col2, col3 = st.columns(3)

    col1.metric(

        "课后作业数量",

        len(tasks),

    )

    col2.metric(

        "课后注意事项",

        (
            "已填写"
            if homework["precautions"].strip()
            else "未填写"
        ),

    )

    col3.metric(

        "下次辅导计划",

        (
            "已填写"
            if homework["next_session_plan"].strip()
            else "未填写"
        ),

    )


# ==========================================
# 18. Render Add Homework Task
# ==========================================

def render_add_homework_task(
    student: dict,
    session: dict,
) -> None:

    st.markdown("#### 添加课后作业")

    with st.form(

        key=get_summary_widget_key(

            student,

            session,

            "add_homework_form",

        ),

        clear_on_submit=False,

    ):

        content = st.text_area(

            "作业内容",

            placeholder=(
                "例如：复习计算机网络核心知识点，"
                "并进行英语脱稿表达练习。"
            ),

            height=68,

            key=get_summary_widget_key(

                student,

                session,

                "new_homework_content",

            ),

        )

        submitted = st.form_submit_button(

            "添加作业",

            icon=":material/add:",

            use_container_width=True,

        )

    if submitted:

        content = content.strip()

        if not content:

            st.warning(
                "请输入课后作业内容。"
            )

            return

        execute_summary_operation(

            student=student,

            session=session,

            operation=add_homework_task,

            success_message="课后作业已添加。",

            content=content,

        )


# ==========================================
# 19. Render Single Homework Task
# ==========================================

def render_homework_task(
    student: dict,
    session: dict,
    task: dict,
    index: int,
) -> None:

    task_id = task["task_id"]

    saved_content = task["content"]

    with st.container(border=True):

        st.markdown(
            f"**作业 {index}**"
        )

        st.caption(task_id)

        content = st.text_area(

            "作业内容",


            height=68,

            key=get_summary_widget_key(

                student,

                session,

                f"homework_content_{task_id}",

            ),

            label_visibility="collapsed",

        ).strip()

        col1, col2 = st.columns(2)

        with col1:

            save_clicked = st.button(

                "保存修改",

                icon=":material/save:",

                use_container_width=True,

                disabled=(

                    not content

                    or content == saved_content

                ),

                key=get_summary_widget_key(

                    student,

                    session,

                    f"save_homework_{task_id}",

                ),

            )

        with col2:

            delete_clicked = st.button(

                "删除作业",

                icon=":material/delete:",

                use_container_width=True,

                key=get_summary_widget_key(

                    student,

                    session,

                    f"delete_homework_{task_id}",

                ),

            )

        if save_clicked:

            execute_summary_operation(

                student=student,

                session=session,

                operation=update_homework_task,

                success_message="课后作业已更新。",

                task_id=task_id,

                content=content,

            )

        if delete_clicked:

            execute_summary_operation(

                student=student,

                session=session,

                operation=remove_homework_task,

                success_message="课后作业已删除。",

                task_id=task_id,

            )


# ==========================================
# 20. Render Homework Task List
# ==========================================

def render_homework_task_list(
    student: dict,
    session: dict,
    context: dict,
) -> None:

    tasks = context["homework"]["tasks"]

    st.markdown("#### 已布置的课后作业")

    if not tasks:

        st.info(
            "当前尚未布置课后作业。"
        )

        return

    st.caption(
        f"当前共有 {len(tasks)} 项课后作业。"
    )

    for index, task in enumerate(

        tasks,

        start=1,

    ):

        render_homework_task(

            student=student,

            session=session,

            task=task,

            index=index,

        )


# ==========================================
# 21. Render Homework Instructions
# ==========================================

def render_homework_instructions(
    student: dict,
    session: dict,
    context: dict,
) -> None:

    homework = context["homework"]

    st.markdown("#### 课后注意事项")

    precautions = st.text_area(

        "课后注意事项",


        placeholder=(
            "例如：避免单纯背诵定义，"
            "注意专业术语的准确表达，"
            "尽量进行脱稿练习。"
        ),

        height=68,

        key=get_summary_widget_key(

            student,

            session,

            "homework_precautions",

        ),

        label_visibility="collapsed",

    ).strip()

    st.markdown("#### 下次辅导计划")

    next_session_plan = st.text_area(

        "下次辅导计划",


        placeholder=(
            "例如：检查核心课程复习情况，"
            "开展中文模拟面试及重点知识点抽查。"
        ),

        height=68,

        key=get_summary_widget_key(

            student,

            session,

            "next_session_plan",

        ),

        label_visibility="collapsed",

    ).strip()

    has_changes = (

        precautions != homework["precautions"]

        or next_session_plan
        != homework["next_session_plan"]

    )

    if has_changes:

        st.caption(
            "当前注意事项或辅导计划尚未保存。"
        )

    if st.button(

        "保存注意事项及辅导计划",

        icon=":material/save:",

        use_container_width=True,

        disabled=not has_changes,

        key=get_summary_widget_key(

            student,

            session,

            "save_homework_instructions",

        ),

    ):

        execute_summary_operation(

            student=student,

            session=session,

            operation=update_homework_instructions,

            success_message=(
                "课后注意事项及下次辅导计划已保存。"
            ),

            precautions=precautions,

            next_session_plan=next_session_plan,

        )


# ==========================================
# 22. Render Homework Management
# ==========================================

def render_homework_management(
    student: dict,
    session: dict,
    context: dict,
) -> None:

    st.markdown("### 课后作业及注意事项")

    st.caption("Homework and Follow-up Plan")

    render_homework_statistics(
        context
    )

    render_homework_task_list(

        student=student,

        session=session,

        context=context,

    )

    render_add_homework_task(

        student=student,

        session=session,

    )

    st.divider()

    render_homework_instructions(

        student=student,

        session=session,

        context=context,

    )

    st.caption(

        "课后作业修改后，可以重新生成公司辅导建议，"

        "以包含最新的课后任务及辅导计划。"

    )


# ==========================================
# 23. Homework Review Status Labels
# ==========================================

HOMEWORK_REVIEW_STATUS_LABELS = {
    "pending": "未完成",
    "partial": "部分完成",
    "completed": "已完成",
}


# ==========================================
# 24. Render Homework Review Statistics
# ==========================================

def render_homework_review_statistics(
    context: dict,
) -> None:

    statistics = context[
        "homework_review_statistics"
    ]

    total_count = statistics["total_count"]

    reviewed_count = statistics["reviewed_count"]

    completion_rate = statistics["completion_rate"]

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "上次作业数量",
        total_count,
    )

    col2.metric(
        "已检查作业",
        f"{reviewed_count} / {total_count}",
    )

    col3.metric(
        "作业完成率",
        (
            f"{completion_rate:.1f}%"
            if completion_rate is not None
            else "—"
        ),
    )

    col4, col5, col6, col7 = st.columns(4)

    col4.metric(
        "已完成",
        statistics["completed_count"],
    )

    col5.metric(
        "部分完成",
        statistics["partial_count"],
    )

    col6.metric(
        "未完成",
        statistics["pending_count"],
    )

    col7.metric(
        "尚未检查",
        statistics["unreviewed_count"],
    )

    if total_count > 0:

        st.progress(
            reviewed_count / total_count
        )

        st.caption(
            "作业检查进度："
            f"{reviewed_count} / {total_count}"
        )

    if statistics["all_reviewed"] and total_count:

        st.success(
            "上次课后作业已全部检查。"
        )

    elif total_count:

        st.caption(
            "仍有部分课后作业尚未检查。"
        )


# ==========================================
# 25. Render Single Homework Review
# ==========================================

def render_homework_review_task(
    student: dict,
    session: dict,
    task: dict,
    index: int,
) -> None:

    source_session_number = task[
        "source_session_number"
    ]

    task_id = task["task_id"]

    saved_status = task["status"]

    saved_comment = task["comment"]

    prefix = (
        f"review_{source_session_number}_{task_id}"
    )

    status_options = list(
        HOMEWORK_REVIEW_STATUS_LABELS
    )


    with st.container(border=True):

        col1, col2 = st.columns([4, 1])

        with col1:

            st.markdown(
                f"**上次作业 {index}**"
            )

        with col2:

            if task["reviewed"]:

                st.caption("已检查")

            else:

                st.caption("尚未检查")

        st.caption(
            f"第 {source_session_number} 次辅导"
            f" · {task_id}"
        )

        # Display the original homework as read-only text.

        st.text(
            task["content"]
        )

        status = st.radio(

            "作业完成情况",

            options=status_options,

            index=None,

            format_func=lambda value: (
                HOMEWORK_REVIEW_STATUS_LABELS[value]
            ),

            horizontal=True,

            key=get_summary_widget_key(

                student,

                session,

                f"{prefix}_status",

            ),

        )

        comment = st.text_area(

            "教师评价（选填）",


            placeholder=(
                "记录作业完成质量、存在的问题"
                "或需要进一步改进的内容……"
            ),

            height=68,

            key=get_summary_widget_key(

                student,

                session,

                f"{prefix}_comment",

            ),

        ).strip()

        has_changes = (

            not task["reviewed"]

            or status != saved_status

            or comment != saved_comment

        )

        if st.button(

            "保存作业评价",

            icon=":material/save:",

            use_container_width=True,

            disabled=(

                status is None

                or not has_changes

            ),

            key=get_summary_widget_key(

                student,

                session,

                f"{prefix}_save",

            ),

        ):

            execute_summary_operation(

                student=student,

                session=session,

                operation=save_homework_review,

                success_message="作业评价已保存。",

                source_session_number=(
                    source_session_number
                ),

                task_id=task_id,

                status=status,

                comment=comment,

            )


# ==========================================
# 26. Render Previous Homework Review
# ==========================================

def render_previous_homework_review(
    student: dict,
    session: dict,
    context: dict,
) -> None:

    st.markdown("### 上次课后作业检查")

    st.caption("Previous Homework Review")

    previous_homework = context[
        "previous_homework"
    ]

    if not previous_homework:

        if context["session_number"] == 1:

            st.info(
                "本次为第一次 APS 专业辅导，"
                "暂无历史课后作业。"
            )

        else:

            st.info(
                "上一次辅导未布置课后作业。"
            )

        return

    source_session_number = previous_homework[0][
        "source_session_number"
    ]

    st.caption(
        f"作业来源：第 {source_session_number} 次 APS 专业辅导"
    )

    render_homework_review_statistics(
        context
    )

    for index, task in enumerate(

        previous_homework,

        start=1,

    ):

        render_homework_review_task(

            student=student,

            session=session,

            task=task,

            index=index,

        )



# ==========================================
# 27. Main Summary View
# ==========================================

def render_summary_view() -> None:

    student = get_current_student()

    session = get_current_session()

    recovery_key = get_summary_widget_key(

        student,

        session,

        "workspace_refresh_required",

    )

    if st.session_state.get(recovery_key):

        try:

            refresh_workspace_context()

        except Exception as exc:

            st.warning(
                "课堂数据已经保存，但工作台尚未恢复。"
            )

            st.error(str(exc))

            if st.button(

                "重新加载工作台",

                key=f"{recovery_key}_retry",

            ):

                st.rerun()

            return

        st.session_state.pop(
            recovery_key,
            None,
        )

        student = get_current_student()

        session = get_current_session()

    try:

        context = get_summary_context(

            student=student,

            session=session,

        )

    except Exception as exc:

        st.error(
            f"加载课堂总结失败：{exc}"
        )

        return

    initialize_summary_form_state(

        student=student,

        session=session,

        context=context,

    )

    render_summary_header(
        context
    )

    render_summary_feedback(

        student=student,

        session=session,

    )

    st.divider()

    # 1. Previous homework review

    render_previous_homework_review(

        student=student,

        session=session,

        context=context,

    )

    st.divider()

    # 2. Assessment summary

    render_assessment_summary(
        context
    )

    st.divider()

    # 3. Individual learning feedback

    summary = render_learning_feedback(

        student=student,

        session=session,

    )

    st.divider()

    # 4. Homework and follow-up plan

    render_homework_management(

        student=student,

        session=session,

        context=context,

    )

    st.divider()

    # 5. Company feedback recommendations

    recommendations = (
        render_company_recommendations(

            student=student,

            session=session,

        )
    )

    st.divider()

    # 6. Save session summary

    render_summary_save_section(

        student=student,

        session=session,

        context=context,

        summary=summary,

        recommendations=recommendations,

    )

    st.divider()

    # 7. Tutoring reports

    render_report_view()

    st.divider()

    # 8. Complete tutoring session

    render_completion_view()
