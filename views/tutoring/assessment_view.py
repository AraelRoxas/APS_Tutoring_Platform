
import streamlit as st
import hashlib
import json

from models.tutoring_session import (
    PREPARATION_STATUSES,
)

from services.preparation_progress_service import (
    CATEGORY_ORDER,
)

from services.tutoring_assessment_service import (
    ASSESSMENT_FILTER_STATUSES,
    ASSESSMENT_PRIORITY_ORDER,
    ASSESSMENT_HISTORY_FILTERS,
    load_assessment_context,
    get_course_assessment_candidates,
    get_knowledge_assessment_candidates,
    get_course_identity,
    get_knowledge_assessment_identity,
    select_random_courses,
    select_random_knowledge_points,
    record_course_assessment,
    record_knowledge_assessment,
    retry_assessment_progress_sync,
    get_session_assessment_history,
    get_session_assessment_statistics,
)

from views.tutoring.workspace_state import (
    get_current_student,
    get_current_session,
    apply_assessment_result,
    refresh_workspace_context,
    set_workspace_message,
    pop_workspace_message,
    set_workspace_sync_error,
    get_workspace_sync_error,
)


# ==========================================
# 1. Constants
# ==========================================

ASSESSMENT_KEY_PREFIX = "aps_assessment"

ASSESSMENT_TYPE_LABELS = {
    "course": "课程抽查",
    "knowledge": "知识点抽查",
}

SELECTION_METHOD_LABELS = {
    "manual": "手动选择",
    "random": "随机抽查",
}

CATEGORY_LABELS = {
    "Graduation Project": "毕业设计",
    "Major Course": "专业课",
    "Practical Course": "实践课程",
    "Major-related Course": "专业相关课程",
    "General Elective": "公共选修课",
    "Unclassified": "未分类",
}

PRIORITY_LABELS = {
    "high": "高",
    "medium": "中",
    "low": "低",
    "unknown": "未确定",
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
    "zh": "中文",
    "en": "英语",
    "de": "德语",
}

HISTORY_FILTER_LABELS = {
    "all": "全部",
    "unassessed": "本次未抽查",
    "assessed": "本次已抽查",
}

KNOWLEDGE_SCORE_LABELS = {
    1: "基本无法回答",
    2: "掌握不足",
    3: "基本掌握",
    4: "掌握良好",
    5: "掌握充分",
}

# ==========================================
# 2. Assessment Widget Key
# ==========================================

def get_assessment_widget_key(
    student: dict,
    session: dict,
    name: str,
) -> str:

    return (
        f"{ASSESSMENT_KEY_PREFIX}_"
        f"{student['student_id']}_"
        f"{session['session_id']}_"
        f"{name}"
    )


# ==========================================
# 3. Render Assessment Header
# ==========================================

def render_assessment_header(
    student: dict,
    context: dict,
) -> None:

    st.subheader(
        "专业知识抽查"
    )

    st.caption(
        "Knowledge Assessment"
    )

    with st.container(border=True):

        col1, col2, col3 = st.columns(3)

        with col1:

            st.caption("学生姓名")

            st.markdown(
                f"**{student['name']}**"
            )

        with col2:

            st.caption("专业")

            st.markdown(
                f"**{student.get('major') or '未记录'}**"
            )

        with col3:

            st.caption("目标外语")

            st.markdown(
                "**"
                + LANGUAGE_LABELS[
                    context["target_language"]
                ]
                + "**"
            )


# ==========================================
# 4. Render Assessment Type Selector
# ==========================================

def render_assessment_type_selector(
    student: dict,
    session: dict,
) -> tuple:

    type_col, method_col = st.columns(2)

    with type_col:

        assessment_type = st.radio(

            "抽查类型",

            options=list(
                ASSESSMENT_TYPE_LABELS
            ),

            format_func=lambda value: (
                ASSESSMENT_TYPE_LABELS[value]
            ),

            horizontal=True,

            key=get_assessment_widget_key(
                student,
                session,
                "assessment_type",
            ),

        )

    with method_col:

        selection_method = st.radio(

            "选择方式",

            options=list(
                SELECTION_METHOD_LABELS
            ),

            format_func=lambda value: (
                SELECTION_METHOD_LABELS[value]
            ),

            horizontal=True,

            key=get_assessment_widget_key(
                student,
                session,
                "selection_method",
            ),

        )

    return (
        assessment_type,
        selection_method,
    )


# ==========================================
# 5. Render Assessment Filters
# ==========================================

def render_assessment_filters(
    student: dict,
    session: dict,
    context: dict,
    assessment_type: str,
) -> dict:

    st.markdown(
        "#### 抽查范围"
    )

    prefix = f"{assessment_type}_filter"

    col1, col2 = st.columns(2)

    with col1:

        category = st.selectbox(

            "课程分类",

            options=[
                "all",
                *CATEGORY_ORDER,
            ],

            format_func=lambda value: (

                "全部"

                if value == "all"

                else CATEGORY_LABELS[value]

            ),

            key=get_assessment_widget_key(
                student,
                session,
                f"{prefix}_category",
            ),

        )

        preparation_status = st.selectbox(

            "复习状态",

            options=[
                "all",
                *ASSESSMENT_FILTER_STATUSES,
            ],

            format_func=lambda value: (

                "全部"

                if value == "all"

                else STATUS_LABELS[value]

            ),

            key=get_assessment_widget_key(
                student,
                session,
                f"{prefix}_status",
            ),

        )

    with col2:

        priority = st.selectbox(

            "复习优先级",

            options=[
                "all",
                *ASSESSMENT_PRIORITY_ORDER,
            ],

            format_func=lambda value: (

                "全部"

                if value == "all"

                else PRIORITY_LABELS[value]

            ),

            key=get_assessment_widget_key(
                student,
                session,
                f"{prefix}_priority",
            ),

        )

        history_filter = st.selectbox(

            "本次抽查历史",

            options=list(
                ASSESSMENT_HISTORY_FILTERS
            ),

            format_func=lambda value: (
                HISTORY_FILTER_LABELS[value]
            ),

            key=get_assessment_widget_key(
                student,
                session,
                f"{prefix}_history",
            ),

        )

    course_index = {

        course["course_no"]: course

        for course in context[
            "course_overview"
        ]

    }

    course_numbers = st.multiselect(

        "指定课程范围（可选）",

        options=list(course_index),

        format_func=lambda number: (

            f"{number:02d}. "

            + course_index[number][
                "course_name"
            ]

        ),

        key=get_assessment_widget_key(
            student,
            session,
            f"{prefix}_course_numbers",
        ),

        placeholder="不选择则包含全部课程",

    )

    return {

        "categories": (

            None

            if category == "all"

            else [category]

        ),

        "priorities": (

            None

            if priority == "all"

            else [priority]

        ),

        "preparation_statuses": (

            None

            if preparation_status == "all"

            else [preparation_status]

        ),

        "course_numbers": (
            course_numbers or None
        ),

        "history_filter": history_filter,

    }


# ==========================================
# 6. Format Course Candidate
# ==========================================

def format_course_candidate(
    course: dict,
) -> str:

    return (

        f'{course["course_no"]:02d}. '

        f'{course["course_name"]}'

        f' · {STATUS_LABELS[course["preparation_status"]]}'

    )


# ==========================================
# 7. Render Course Assessment Selection
# ==========================================

def render_course_assessment_selection(
    student: dict,
    session: dict,
    candidates: list,
    selection_method: str,
) -> dict | None:

    random_key = get_assessment_widget_key(
        student,
        session,
        "random_course_identity",
    )

    if not candidates:

        st.session_state.pop(
            random_key,
            None,
        )

        st.info(
            "没有符合筛选条件的课程，"
            "请调整抽查范围。"
        )

        return None

    candidate_index = {

        get_course_identity(course): course

        for course in candidates

    }

    if len(candidate_index) != len(candidates):

        raise ValueError(
            "Duplicate course assessment candidates."
        )

    st.caption(
        f"符合条件的课程：{len(candidates)} 门"
    )

    if selection_method == "manual":

        selected_identity = st.selectbox(

            "选择抽查课程",

            options=list(
                candidate_index
            ),

            index=None,

            format_func=lambda identity: (
                format_course_candidate(
                    candidate_index[identity]
                )
            ),

            placeholder="请选择课程",

            key=get_assessment_widget_key(
                student,
                session,
                "manual_course_selection",
            ),

        )

        if selected_identity is None:

            return None

        return candidate_index.get(
            selected_identity
        )

    if st.button(

        "随机抽取课程",

        key=get_assessment_widget_key(
            student,
            session,
            "draw_random_course",
        ),

        use_container_width=True,

    ):

        selected = select_random_courses(

            candidates=candidates,

            count=1,

        )

        if selected:

            st.session_state[random_key] = (
                get_course_identity(
                    selected[0]
                )
            )

    selected_identity = st.session_state.get(
        random_key
    )

    if selected_identity not in candidate_index:

        st.session_state.pop(
            random_key,
            None,
        )

        st.caption(
            "点击随机抽取按钮开始抽查。"
        )

        return None

    return candidate_index[
        selected_identity
    ]


# ==========================================
# 8. Render Selected Course
# ==========================================

def render_selected_course(
    course: dict,
) -> None:

    with st.container(border=True):

        st.caption(
            "当前抽查课程"
        )

        st.markdown(
            f'### {course["course_name"]}'
        )

        st.caption(
            f'课程序号：{course["course_no"]:02d}'
        )

        col1, col2, col3, col4 = st.columns(4)

        with col1:

            st.caption("课程分类")

            st.markdown(

                "**"

                + CATEGORY_LABELS[
                    course["course_category"]
                ]

                + "**"

            )

        with col2:

            st.caption("复习优先级")

            st.markdown(

                "**"

                + PRIORITY_LABELS[
                    course["priority"]
                ]

                + "**"

            )

        with col3:

            st.caption("当前复习状态")

            st.markdown(

                "**"

                + STATUS_LABELS[
                    course["preparation_status"]
                ]

                + "**"

            )

        with col4:

            st.caption("知识点数量")

            st.markdown(
                f'**{course["knowledge_point_count"]}**'
            )

        if course["assessed_in_session"]:

            st.caption(
                "本次课堂已经抽查过该课程，"
                "允许重复抽查。"
            )


# ==========================================
# 9. Get Available Assessment Statuses
# ==========================================

def get_available_assessment_statuses(
    assessment_language: str,
    target_language: str,
) -> list:

    statuses = []

    for status in PREPARATION_STATUSES:

        if (
            status == "prepared_cn"
            and assessment_language != "zh"
        ):

            continue

        if (
            status == "prepared_foreign"
            and assessment_language != target_language
        ):

            continue

        statuses.append(
            status
        )

    return statuses


# ==========================================
# Reset Assessment Evaluation
# ==========================================

def reset_assessment_evaluation(
    student: dict,
    session: dict,
    prefix: str,
) -> None:

    fields = (
        "status",
        "score",
        "comment",
    )

    for field in fields:

        key = get_assessment_widget_key(
            student,
            session,
            f"{prefix}_{field}",
        )

        st.session_state.pop(
            key,
            None,
        )


# ==========================================
# Save Assessment Record
# ==========================================

def handle_assessment_save(
    student: dict,
    session: dict,
    assessment_type: str,
    candidate: dict,
    prefix: str,
) -> None:

    language_key = get_assessment_widget_key(
        student,
        session,
        f"{prefix}_language",
    )

    status_key = get_assessment_widget_key(
        student,
        session,
        f"{prefix}_status",
    )

    comment_key = get_assessment_widget_key(
        student,
        session,
        f"{prefix}_comment",
    )

    assessment_language = st.session_state.get(
        language_key
    )

    preparation_status = st.session_state.get(
        status_key
    )

    comment = st.session_state.get(
        comment_key,
        "",
    ).strip()

    if preparation_status is None:

        set_workspace_message(
            "请选择复习状态评价。",
            level="warning",
        )

        return

    session_number = session[
        "session_info"
    ]["session_number"]

    try:

        parameters = {

            "student": student,

            "session_number": session_number,

            "expected_session": session,

            "course_no": candidate["course_no"],

            "course_id": candidate["course_id"],

            "course_name": candidate["course_name"],

            "preparation_status": preparation_status,

            "assessment_language": assessment_language,

            "comment": comment,

        }

        if assessment_type == "course":

            result = record_course_assessment(
                **parameters
            )

        elif assessment_type == "knowledge":

            score_key = get_assessment_widget_key(
                student,
                session,
                f"{prefix}_score",
            )

            knowledge_score = st.session_state.get(
                score_key
            )

            if knowledge_score is None:

                set_workspace_message(
                    "请选择知识掌握评分。",
                    level="warning",
                )

                return

            result = record_knowledge_assessment(

                **parameters,

                topic=candidate["topic"],

                knowledge_point=candidate[
                    "knowledge_point"
                ],

                knowledge_score=knowledge_score,

            )

        else:

            raise ValueError(
                "Unsupported assessment type."
            )

    except Exception as exc:

        set_workspace_message(

            f"抽查记录保存失败：{exc}",

            level="error",

        )

        return

    if result.get("assessment_saved") is not True:

        set_workspace_message(
            "抽查记录未成功保存。",
            level="error",
        )

        return

    # The assessment has already been persisted.
    # Do not submit the same assessment again.

    reset_assessment_evaluation(

        student=student,

        session=session,

        prefix=prefix,

    )

    try:

        apply_assessment_result(
            result
        )

    except Exception as exc:

        if result.get("progress_synced") is not True:

            set_workspace_sync_error(
                str(
                    result.get("sync_error")
                    or "Preparation progress sync failed."
                )
            )

        try:

            refresh_workspace_context()

        except Exception as refresh_error:

            recovery_key = get_assessment_widget_key(
                student,
                session,
                "workspace_refresh_required",
            )

            st.session_state[recovery_key] = True

            set_workspace_message(

                "抽查记录已保存，但工作台刷新失败。"
                f"请勿重复保存：{refresh_error}",

                level="warning",

            )

            return

        print(
            f"Assessment context recovered: {exc}"
        )

    if result.get("progress_synced") is True:

        set_workspace_sync_error(None)

        set_workspace_message(

            "抽查记录已保存，复习进度已更新。",

            level="success",

        )

    else:

        set_workspace_message(

            "抽查记录已保存，但复习进度同步失败。"
            "请重新同步复习进度，无需重复抽查。",

            level="warning",

        )


# ==========================================
# 10. Render Course Assessment Form
# ==========================================

def render_course_assessment_form(
    student: dict,
    session: dict,
    context: dict,
    course: dict,
) -> None:

    st.markdown(
        "#### 课堂评价"
    )

    target_language = context[
        "target_language"
    ]

    prefix = (
        f'course_{course["course_no"]}_evaluation'
    )

    language_key = get_assessment_widget_key(
        student,
        session,
        f"{prefix}_language",
    )

    status_key = get_assessment_widget_key(
        student,
        session,
        f"{prefix}_status",
    )

    comment_key = get_assessment_widget_key(
        student,
        session,
        f"{prefix}_comment",
    )

    with st.container(border=True):

        assessment_language = st.radio(

            "抽查语言",

            options=[
                "zh",
                target_language,
            ],

            format_func=lambda value: (
                LANGUAGE_LABELS[value]
            ),

            horizontal=True,

            key=language_key,

        )

        available_statuses = (
            get_available_assessment_statuses(

                assessment_language=(
                    assessment_language
                ),

                target_language=target_language,

            )
        )

        if status_key in st.session_state:

            current_status = st.session_state[
                status_key
            ]

            if current_status not in (
                available_statuses
            ):

                st.session_state.pop(
                    status_key
                )

        preparation_status = st.selectbox(

            "复习状态评价",

            options=available_statuses,

            index=None,

            format_func=lambda value: (
                STATUS_LABELS[value]
            ),

            placeholder="请选择评价结果",

            key=status_key,

        )

        comment = st.text_area(

            "教师评价",

            height=120,

            placeholder=(
                "记录学生对课程整体知识体系的"
                "理解、表达情况及改进建议……"
            ),

            key=comment_key,

        )

        
        st.button(

            "保存课程抽查记录",

            type="primary",

            use_container_width=True,

            disabled=(
                preparation_status is None
            ),

            key=get_assessment_widget_key(

                student,

                session,

                f"{prefix}_save",

            ),

            on_click=handle_assessment_save,

            kwargs={

                "student": student,

                "session": session,

                "assessment_type": "course",

                "candidate": course,

                "prefix": prefix,

            },

        )


# ==========================================
# 11. Render Course Assessment
# ==========================================

def render_course_assessment(
    student: dict,
    session: dict,
    context: dict,
    selection_method: str,
) -> None:

    filters = render_assessment_filters(

        student=student,

        session=session,

        context=context,

        assessment_type="course",

    )

    candidates = (
        get_course_assessment_candidates(

            course_overview=context[
                "course_overview"
            ],

            session=session,

            **filters,

        )
    )

    st.divider()

    course = render_course_assessment_selection(

        student=student,

        session=session,

        candidates=candidates,

        selection_method=selection_method,

    )

    if course is None:

        return

    render_selected_course(
        course
    )

    st.divider()

    render_course_assessment_form(

        student=student,

        session=session,

        context=context,

        course=course,

    )


# ==========================================
# Knowledge Assessment Topic Filter
# ==========================================

def render_knowledge_topic_filter(
    student: dict,
    session: dict,
    candidates: list,
) -> list | None:

    topics = sorted({

        point["topic"]

        for point in candidates

    })

    selected_topics = st.multiselect(

        "知识模块（可选）",

        options=topics,

        placeholder="不选择则包含全部知识模块",

        key=get_assessment_widget_key(
            student,
            session,
            "knowledge_filter_topics",
        ),

    )

    return selected_topics or None


# ==========================================
# Format Knowledge Candidate
# ==========================================

def format_knowledge_candidate(
    point: dict,
) -> str:

    return (

        f'{point["course_no"]:02d}. '

        f'{point["course_name"]}'

        f' / {point["topic"]}'

        f' / {point["knowledge_point"]}'

        f' · {STATUS_LABELS[point["preparation_status"]]}'

    )


# ==========================================
# Knowledge Evaluation Key
# ==========================================

def get_knowledge_evaluation_prefix(
    point: dict,
) -> str:

    identity = (
        get_knowledge_assessment_identity(
            point
        )
    )

    identity_text = json.dumps(

        identity,

        ensure_ascii=False,

        separators=(",", ":"),

    )

    identity_hash = hashlib.sha256(

        identity_text.encode("utf-8")

    ).hexdigest()

    return (
        f"knowledge_{identity_hash}_evaluation"
    )


# ==========================================
# Render Knowledge Assessment Selection
# ==========================================

def render_knowledge_assessment_selection(
    student: dict,
    session: dict,
    candidates: list,
    selection_method: str,
) -> dict | None:

    random_key = get_assessment_widget_key(

        student,

        session,

        "random_knowledge_identity",

    )

    if not candidates:

        st.session_state.pop(
            random_key,
            None,
        )

        st.info(
            "没有符合筛选条件的知识点，"
            "请调整抽查范围。"
        )

        return None

    candidate_index = {

        get_knowledge_assessment_identity(
            point
        ): point

        for point in candidates

    }

    if len(candidate_index) != len(candidates):

        raise ValueError(
            "Duplicate knowledge assessment candidates."
        )

    st.caption(
        f"符合条件的知识点：{len(candidates)} 个"
    )

    if selection_method == "manual":

        selected_identity = st.selectbox(

            "选择抽查知识点",

            options=list(
                candidate_index
            ),

            index=None,

            format_func=lambda identity: (
                format_knowledge_candidate(
                    candidate_index[identity]
                )
            ),

            placeholder="请选择知识点",

            key=get_assessment_widget_key(

                student,

                session,

                "manual_knowledge_selection",

            ),

        )

        if selected_identity is None:

            return None

        return candidate_index.get(
            selected_identity
        )

    if st.button(

        "随机抽取知识点",

        key=get_assessment_widget_key(

            student,

            session,

            "draw_random_knowledge",

        ),

        use_container_width=True,

    ):

        selected = select_random_knowledge_points(

            candidates=candidates,

            count=1,

        )

        if selected:

            st.session_state[random_key] = (
                get_knowledge_assessment_identity(
                    selected[0]
                )
            )

    selected_identity = st.session_state.get(
        random_key
    )

    if selected_identity not in candidate_index:

        st.session_state.pop(
            random_key,
            None,
        )

        st.caption(
            "点击随机抽取按钮开始抽查。"
        )

        return None

    return candidate_index[
        selected_identity
    ]


# ==========================================
# Render Selected Knowledge Point
# ==========================================

def render_selected_knowledge_point(
    point: dict,
) -> None:

    with st.container(border=True):

        st.caption(
            "当前抽查知识点"
        )

        st.markdown(
            f'### {point["knowledge_point"]}'
        )

        if point.get("knowledge_point_en"):

            st.caption(
                point["knowledge_point_en"]
            )

        st.divider()

        col1, col2 = st.columns(2)

        with col1:

            st.caption("所属课程")

            st.markdown(
                f'**{point["course_name"]}**'
            )

            st.caption(
                f'课程序号：{point["course_no"]:02d}'
            )

        with col2:

            st.caption("所属知识模块")

            st.markdown(
                f'**{point["topic"]}**'
            )

            if point.get("topic_en"):

                st.caption(
                    point["topic_en"]
                )

        col3, col4, col5 = st.columns(3)

        with col3:

            st.caption("课程分类")

            st.markdown(

                "**"

                + CATEGORY_LABELS[
                    point["course_category"]
                ]

                + "**"

            )

        with col4:

            st.caption("复习优先级")

            st.markdown(

                "**"

                + PRIORITY_LABELS[
                    point["priority"]
                ]

                + "**"

            )

        with col5:

            st.caption("知识点复习状态")

            st.markdown(

                "**"

                + STATUS_LABELS[
                    point["preparation_status"]
                ]

                + "**"

            )

        if point["assessed_in_session"]:

            st.caption(
                "本次课堂已经抽查过该知识点，"
                "允许重复抽查。"
            )


# ==========================================
# Render Knowledge Assessment Form
# ==========================================

def render_knowledge_assessment_form(
    student: dict,
    session: dict,
    context: dict,
    point: dict,
) -> None:

    st.markdown(
        "#### 课堂评价"
    )

    target_language = context[
        "target_language"
    ]

    prefix = get_knowledge_evaluation_prefix(
        point
    )

    language_key = get_assessment_widget_key(

        student,

        session,

        f"{prefix}_language",

    )

    status_key = get_assessment_widget_key(

        student,

        session,

        f"{prefix}_status",

    )

    score_key = get_assessment_widget_key(

        student,

        session,

        f"{prefix}_score",

    )

    comment_key = get_assessment_widget_key(

        student,

        session,

        f"{prefix}_comment",

    )

    with st.container(border=True):

        assessment_language = st.radio(

            "抽查语言",

            options=[
                "zh",
                target_language,
            ],

            format_func=lambda value: (
                LANGUAGE_LABELS[value]
            ),

            horizontal=True,

            key=language_key,

        )

        available_statuses = (
            get_available_assessment_statuses(

                assessment_language=(
                    assessment_language
                ),

                target_language=target_language,

            )
        )

        if status_key in st.session_state:

            current_status = st.session_state[
                status_key
            ]

            if current_status not in (
                available_statuses
            ):

                st.session_state.pop(
                    status_key
                )

        preparation_status = st.selectbox(

            "复习状态评价",

            options=available_statuses,

            index=None,

            format_func=lambda value: (
                STATUS_LABELS[value]
            ),

            placeholder="请选择评价结果",

            key=status_key,

        )

        knowledge_score = st.radio(

            "知识掌握评分",

            options=list(
                KNOWLEDGE_SCORE_LABELS
            ),

            index=None,

            format_func=lambda value: (
                f"{value} 分"
            ),

            horizontal=True,

            key=score_key,

        )

        if knowledge_score is not None:

            st.caption(
                KNOWLEDGE_SCORE_LABELS[
                    knowledge_score
                ]
            )

        comment = st.text_area(

            "教师评价",

            height=120,

            placeholder=(
                "记录学生对知识点的理解、"
                "回答准确性、表达情况及改进建议……"
            ),

            key=comment_key,

        )

        
        st.button(

            "保存知识点抽查记录",

            type="primary",

            use_container_width=True,

            disabled=(

                preparation_status is None

                or knowledge_score is None

            ),

            key=get_assessment_widget_key(

                student,

                session,

                f"{prefix}_save",

            ),

            on_click=handle_assessment_save,

            kwargs={

                "student": student,

                "session": session,

                "assessment_type": "knowledge",

                "candidate": point,

                "prefix": prefix,

            },

        )



# ==========================================
# Render Knowledge Assessment
# ==========================================

def render_knowledge_assessment(
    student: dict,
    session: dict,
    context: dict,
    selection_method: str,
) -> None:

    filters = render_assessment_filters(

        student=student,

        session=session,

        context=context,

        assessment_type="knowledge",

    )

    candidates = (
        get_knowledge_assessment_candidates(

            course_overview=context[
                "course_overview"
            ],

            session=session,

            **filters,

        )
    )

    topics = render_knowledge_topic_filter(

        student=student,

        session=session,

        candidates=candidates,

    )

    if topics is not None:

        candidates = [

            point

            for point in candidates

            if point["topic"] in topics

        ]

    st.divider()

    point = render_knowledge_assessment_selection(

        student=student,

        session=session,

        candidates=candidates,

        selection_method=selection_method,

    )

    if point is None:

        return

    render_selected_knowledge_point(
        point
    )

    st.divider()

    render_knowledge_assessment_form(

        student=student,

        session=session,

        context=context,

        point=point,

    )



# ==========================================
# Retry Preparation Progress Sync
# ==========================================

def handle_assessment_sync_retry(
    student: dict,
    session: dict,
) -> None:

    session_number = session[
        "session_info"
    ]["session_number"]

    try:

        retry_assessment_progress_sync(

            student=student,

            session_number=session_number,

        )

    except Exception as exc:

        set_workspace_sync_error(
            str(exc)
        )

        set_workspace_message(

            f"复习进度同步失败：{exc}",

            level="error",

        )

        return

    set_workspace_sync_error(None)

    try:

        refresh_workspace_context()

    except Exception as exc:

        recovery_key = get_assessment_widget_key(
            student,
            session,
            "workspace_refresh_required",
        )

        st.session_state[recovery_key] = True

        set_workspace_message(

            f"复习进度已同步，但工作台刷新失败：{exc}",

            level="warning",

        )

        return

    set_workspace_message(

        "复习进度已重新同步。",

        level="success",

    )


# ==========================================
# Render Assessment Feedback
# ==========================================

def render_assessment_feedback(
    student: dict,
    session: dict,
) -> None:

    message = pop_workspace_message()

    if message is not None:

        level = message["level"]

        content = message["message"]

        if level == "success":

            st.toast(
                content,
                icon="✅",
            )

        elif level == "warning":

            st.warning(content)

        elif level == "error":

            st.error(content)

        else:

            st.info(content)

    sync_error = get_workspace_sync_error()

    if sync_error is None:

        return

    with st.container(border=True):

        st.warning(
            "部分抽查记录已保存，"
            "但复习进度尚未完成同步。"
        )

        st.button(

            "重新同步复习进度",

            use_container_width=True,

            key=get_assessment_widget_key(

                student,

                session,

                "retry_progress_sync",

            ),

            on_click=handle_assessment_sync_retry,

            kwargs={

                "student": student,

                "session": session,

            },

        )


# ==========================================
# Render Session Assessment Statistics
# ==========================================

def render_session_assessment_statistics(
    session: dict,
) -> None:

    statistics = get_session_assessment_statistics(
        session
    )

    knowledge_records = session[
        "knowledge_assessments"
    ]

    knowledge_scores = [

        record["knowledge_score"]

        for record in knowledge_records

    ]

    average_score = (

        sum(knowledge_scores)
        / len(knowledge_scores)

        if knowledge_scores

        else None

    )

    repeated_count = (

        statistics[
            "repeated_course_assessment_count"
        ]

        + statistics[
            "repeated_knowledge_assessment_count"
        ]

    )

    st.markdown(
        "### 本次课堂抽查统计"
    )

    st.caption(
        "Session Assessment Statistics"
    )

    with st.container(border=True):

        col1, col2, col3 = st.columns(3)

        col1.metric(

            "课程抽查次数",

            statistics[
                "course_assessment_count"
            ],

        )

        col2.metric(

            "知识点抽查次数",

            statistics[
                "knowledge_assessment_count"
            ],

        )

        col3.metric(

            "涉及课程数量",

            statistics[
                "total_involved_course_count"
            ],

        )

        col4, col5, col6 = st.columns(3)

        col4.metric(

            "涉及知识点数量",

            statistics[
                "unique_knowledge_point_count"
            ],

        )

        col5.metric(

            "重复抽查次数",

            repeated_count,

        )

        col6.metric(

            "知识掌握均分",

            (
                f"{average_score:.2f} / 5"

                if average_score is not None

                else "—"
            ),

        )

        if knowledge_scores:

            st.caption(

                f"知识掌握均分基于本次课堂 "
                f"{len(knowledge_scores)} 条知识点抽查记录，"
                "包含重复抽查。"

            )

        else:

            st.caption(
                "暂无知识点评分记录。"
            )

        total_count = statistics[
            "total_assessment_count"
        ]

        if total_count == 0:

            return

        st.divider()

        st.markdown(
            "**抽查语言分布**"
        )

        language_counts = statistics[
            "language_counts"
        ]

        for language in LANGUAGE_LABELS:

            count = language_counts.get(
                language,
                0,
            )

            if count == 0:

                continue

            rate = count / total_count

            st.progress(

                rate,

                text=(

                    f"{LANGUAGE_LABELS[language]}"

                    f"：{count} 次"

                    f"（{rate:.1%}）"

                ),

            )


# ==========================================
# Render Assessment History Filters
# ==========================================

def render_assessment_history_filters(
    student: dict,
    session: dict,
) -> dict:

    col1, col2 = st.columns(2)

    with col1:

        assessment_type = st.selectbox(

            "抽查类型",

            options=[
                "all",
                "course",
                "knowledge",
            ],

            format_func=lambda value: (

                "全部"

                if value == "all"

                else ASSESSMENT_TYPE_LABELS[value]

            ),

            key=get_assessment_widget_key(

                student,

                session,

                "history_assessment_type",

            ),

        )

    with col2:

        assessment_language = st.selectbox(

            "抽查语言",

            options=[
                "all",
                *LANGUAGE_LABELS,
            ],

            format_func=lambda value: (

                "全部"

                if value == "all"

                else LANGUAGE_LABELS[value]

            ),

            key=get_assessment_widget_key(

                student,

                session,

                "history_assessment_language",

            ),

        )

    keyword = st.text_input(

        "搜索抽查记录",

        placeholder="输入课程名称、知识点或教师评价",

        key=get_assessment_widget_key(

            student,

            session,

            "history_keyword",

        ),

    )

    return {

        "assessment_type": assessment_type,

        "assessment_language": assessment_language,

        "keyword": keyword.strip().casefold(),

    }


# ==========================================
# Filter Assessment History
# ==========================================

def filter_assessment_history(
    history: list,
    filters: dict,
) -> list:

    result = []

    for record in history:

        if (

            filters["assessment_type"] != "all"

            and record["assessment_type"]
            != filters["assessment_type"]

        ):

            continue

        if (

            filters["assessment_language"] != "all"

            and record["assessment_language"]
            != filters["assessment_language"]

        ):

            continue

        keyword = filters["keyword"]

        if keyword:

            searchable_text = " ".join(

                str(record.get(field) or "")

                for field in (

                    "course_name",

                    "topic",

                    "topic_en",

                    "knowledge_point",

                    "knowledge_point_en",

                    "comment",

                )

            ).casefold()

            if keyword not in searchable_text:

                continue

        result.append(
            record
        )

    return result


# ==========================================
# Render Assessment History Record
# ==========================================

def render_assessment_history_record(
    record: dict,
) -> None:

    assessment_type = record[
        "assessment_type"
    ]

    assessment_id = record[
        "assessment_id"
    ]

    status_label = STATUS_LABELS[
        record["preparation_status"]
    ]

    language_label = LANGUAGE_LABELS[
        record["assessment_language"]
    ]

    type_label = ASSESSMENT_TYPE_LABELS[
        assessment_type
    ]

    if assessment_type == "knowledge":

        title = (

            f'{record["course_name"]}'

            f' / {record["knowledge_point"]}'

        )

        score_label = (
            f' · {record["knowledge_score"]}/5 分'
        )

    else:

        title = record[
            "course_name"
        ]

        score_label = ""

    expander_label = (

        f"{title}"

        f" · {status_label}"

        f" · {language_label}"

        f"{score_label}"

        f" · {assessment_id}"

    )

    with st.expander(

        expander_label,

        expanded=False,

    ):

        col1, col2, col3 = st.columns(3)

        with col1:

            st.caption("抽查类型")

            st.write(
                type_label
            )

        with col2:

            st.caption("抽查语言")

            st.write(
                language_label
            )

        with col3:

            st.caption("复习状态评价")

            st.write(
                status_label
            )

        st.caption("所属课程")

        st.write(

            f'{record["course_no"]:02d}. '

            f'{record["course_name"]}'

        )

        if assessment_type == "knowledge":

            col4, col5 = st.columns(2)

            with col4:

                st.caption("知识模块")

                st.write(
                    record["topic"]
                )

                if record.get("topic_en"):

                    st.caption(
                        record["topic_en"]
                    )

            with col5:

                st.caption("知识点")

                st.write(
                    record["knowledge_point"]
                )

                if record.get("knowledge_point_en"):

                    st.caption(
                        record["knowledge_point_en"]
                    )

            score = record[
                "knowledge_score"
            ]

            st.metric(

                "知识掌握评分",

                f"{score} / 5",

            )

            st.caption(
                KNOWLEDGE_SCORE_LABELS[score]
            )

        st.divider()

        st.caption("教师评价")

        comment = record.get(
            "comment",
            "",
        )

        if comment.strip():

            st.text(
                comment
            )

        else:

            st.caption(
                "未填写教师评价。"
            )

        st.caption(

            f'抽查时间：{record["assessed_at"]}'

        )


# ==========================================
# Render Session Assessment History
# ==========================================

def render_session_assessment_history(
    student: dict,
    session: dict,
) -> None:

    st.markdown(
        "### 本次课堂抽查记录"
    )

    st.caption(
        "Session Assessment History"
    )

    history = get_session_assessment_history(
        session=session
    )

    if not history:

        st.info(
            "本次课堂暂无抽查记录。"
        )

        return

    filters = render_assessment_history_filters(

        student=student,

        session=session,

    )

    filtered_history = filter_assessment_history(

        history=history,

        filters=filters,

    )

    st.caption(

        f"共 {len(history)} 条抽查记录，"

        f"当前显示 {len(filtered_history)} 条。"

    )

    if not filtered_history:

        st.info(
            "没有符合筛选条件的抽查记录。"
        )

        return

    for record in filtered_history:

        render_assessment_history_record(
            record
        )


# ==========================================
# 12. Main Assessment View
# ==========================================

def render_assessment_view() -> None:

    student = get_current_student()

    session = get_current_session()

    recovery_key = get_assessment_widget_key(
        student,
        session,
        "workspace_refresh_required",
    )

    if st.session_state.get(recovery_key):

        try:

            refresh_workspace_context()

        except Exception as exc:

            st.warning(
                "抽查记录已保存，但工作台尚未恢复。"
                "请勿重复保存抽查记录。"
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

        context = load_assessment_context(
            student
        )

    except Exception as exc:

        st.error(
            f"加载抽查数据失败：{exc}"
        )

        return

    render_assessment_header(

        student=student,

        context=context,

    )

    render_assessment_feedback(

        student=student,

        session=session,

    )

    assessment_type, selection_method = (
        render_assessment_type_selector(

            student=student,

            session=session,

        )
    )

    st.divider()

    if assessment_type == "course":

        render_course_assessment(

            student=student,

            session=session,

            context=context,

            selection_method=selection_method,

        )

    elif assessment_type == "knowledge":

        render_knowledge_assessment(

            student=student,

            session=session,

            context=context,

            selection_method=selection_method,

        )

    # Session assessment statistics

    st.divider()

    render_session_assessment_statistics(
        session=session
    )

    # Session assessment history

    st.divider()

    render_session_assessment_history(

        student=student,

        session=session,

    )
