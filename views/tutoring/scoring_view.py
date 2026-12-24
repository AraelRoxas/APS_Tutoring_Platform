
import streamlit as st

from models.tutoring_session import (
    FEEDBACK_SCORE_FIELDS,
)

from services.tutoring_scoring_service import (
    KNOWLEDGE_SCORE_FIELD,
    LANGUAGE_SCORE_FIELD,
    get_scoring_context,
    get_scoring_rules,
    calculate_overall_score,
    save_feedback_scores,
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

SCORING_KEY_PREFIX = "aps_scoring"

LANGUAGE_LABELS = {
    "zh": "中文",
    "en": "英语",
    "de": "德语",
}

SCORE_LABELS = {
    1: "较差",
    2: "不足",
    3: "一般",
    4: "良好",
    5: "优秀",
}


# ==========================================
# 2. Widget Key
# ==========================================

def get_scoring_widget_key(
    student: dict,
    session: dict,
    name: str,
) -> str:

    return (
        f"{SCORING_KEY_PREFIX}_"
        f'{student["student_id"]}_'
        f'{session["session_id"]}_'
        f"{name}"
    )


# ==========================================
# 3. Render Scoring Header
# ==========================================

def render_scoring_header(
    context: dict,
) -> None:

    st.subheader("标准评分")

    st.caption("Standard Scoring")

    st.caption(
        f'第 {context["session_number"]} 次 APS 专业辅导'
    )


# ==========================================
# 4. Render Knowledge Scoring Evidence
# ==========================================

def render_knowledge_scoring_evidence(
    context: dict,
) -> None:

    knowledge = context["knowledge_scoring"]

    sample_count = knowledge["sample_count"]

    average_score = knowledge["average_score"]

    suggested_score = knowledge["suggested_score"]

    st.markdown("#### 专业知识掌握评分依据")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "有效知识点数量",
        sample_count,
    )

    col2.metric(
        "知识掌握平均分",
        (
            f"{average_score:.2f} / 5"
            if average_score is not None
            else "—"
        ),
    )

    col3.metric(
        "建议评分",
        (
            f"{suggested_score} / 5"
            if suggested_score is not None
            else "—"
        ),
    )

    if suggested_score is None:

        st.info(
            "当前有效抽查样本不足，"
            "暂时无法生成自动参考评分。"
        )

    else:

        st.caption(
            "同一知识点仅采用本次课堂最新抽查评分。"
        )

    if not knowledge["source_assessments"]:

        return

    with st.expander(
        "查看知识掌握评分依据",
        expanded=False,
    ):

        rows = []

        for record in knowledge["source_assessments"]:

            rows.append({

                "课程": record["course_name"],

                "知识模块": record["topic"],

                "知识点": record["knowledge_point"],

                "评分": record["knowledge_score"],

                "抽查语言": LANGUAGE_LABELS.get(
                    record["assessment_language"],
                    record["assessment_language"],
                ),

            })

        st.dataframe(
            rows,
            hide_index=True,
            use_container_width=True,
        )


# ==========================================
# 5. Render Language Scoring Evidence
# ==========================================

def render_language_scoring_evidence(
    context: dict,
    rules: dict,
) -> bool:

    evidence = context["language_evidence"]

    settings = rules["language_scoring"]

    target_language = evidence["target_language"]

    language_label = LANGUAGE_LABELS.get(
        target_language,
        target_language,
    )

    st.markdown("#### 外语表达评分依据")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "目标语言",
        language_label,
    )

    col2.metric(
        "外语课程抽查",
        evidence["course_assessment_count"],
    )

    col3.metric(
        "外语知识点抽查",
        evidence["knowledge_assessment_count"],
    )

    scoring_allowed = True

    if evidence["has_observation"]:

        st.caption(
            f'本次课堂共有 '
            f'{evidence["observation_count"]} 条'
            f'{language_label}抽查记录。'
        )

    elif not scoring_allowed:

        st.warning(
            f"当前没有{language_label}抽查记录，"
            "根据评分规则，暂时无法进行外语表达评分。"
        )

    else:

        st.info(
            "当前没有目标语言抽查记录，"
            "评分规则允许教师进行人工评价。"
        )

    return scoring_allowed


# ==========================================
# 6. Get Default Dimension Score
# ==========================================


def get_default_dimension_score(
    dimension: dict,
    context: dict,
) -> int | None:

    field = dimension["field"]

    saved_score = context["feedback"].get(field)

    if field != KNOWLEDGE_SCORE_FIELD:

        return saved_score

    knowledge = context["knowledge_scoring"]

    metadata = context["assessment_metadata"]

    suggested_score = knowledge[
        "suggested_score"
    ]

    suggestion_changed = (

        metadata["suggested_knowledge_score"]
        != knowledge["average_score"]

        or metadata["knowledge_sample_count"]
        != knowledge["sample_count"]

    )

    if suggestion_changed:

        return suggested_score

    if saved_score is None:

        return suggested_score

    return saved_score


# ==========================================
# Initialize Scoring Form State
# ==========================================

def initialize_scoring_form_state(
    student: dict,
    session: dict,
    context: dict,
) -> None:

    feedback = context["feedback"]

    metadata = context["assessment_metadata"]

    knowledge = context["knowledge_scoring"]

    snapshot_key = get_scoring_widget_key(
        student,
        session,
        "saved_scoring_snapshot",
    )

    evidence_key = get_scoring_widget_key(
        student,
        session,
        "knowledge_evidence_snapshot",
    )

    reason_key = get_scoring_widget_key(
        student,
        session,
        "knowledge_override_reason",
    )

    # Snapshot of persisted scoring data.

    current_snapshot = (
        tuple(
            feedback.get(field)
            for field in FEEDBACK_SCORE_FIELDS
        ),
        feedback["overall_score"],
        metadata["suggested_knowledge_score"],
        metadata["knowledge_sample_count"],
        metadata["knowledge_override_reason"],
        metadata["suggested_overall_score"],
        metadata["overall_override_reason"],
    )

    previous_snapshot = st.session_state.get(
        snapshot_key
    )

    # Snapshot of current knowledge evidence.

    current_evidence = tuple(
        sorted(
            (
                record["assessment_id"],
                record["knowledge_score"],
            )
            for record in knowledge[
                "source_assessments"
            ]
        )
    )

    previous_evidence = st.session_state.get(
        evidence_key
    )

    saved_data_changed = (
        previous_snapshot != current_snapshot
    )

    evidence_changed = (
        previous_evidence is not None
        and previous_evidence != current_evidence
    )

    suggestion_changed = (
        metadata["suggested_knowledge_score"]
        != knowledge["average_score"]
        or metadata["knowledge_sample_count"]
        != knowledge["sample_count"]
    )

    # Reset widgets when persisted scores change.

    if saved_data_changed:

        for field in FEEDBACK_SCORE_FIELDS:

            widget_key = get_scoring_widget_key(
                student,
                session,
                f"dimension_{field}",
            )

            st.session_state.pop(
                widget_key,
                None,
            )

        st.session_state[reason_key] = (
            metadata["knowledge_override_reason"]
        )

    # Reset knowledge evaluation when its evidence changes.

    if evidence_changed or (
        saved_data_changed
        and suggestion_changed
    ):

        knowledge_key = get_scoring_widget_key(
            student,
            session,
            f"dimension_{KNOWLEDGE_SCORE_FIELD}",
        )

        st.session_state[knowledge_key] = (
            knowledge["suggested_score"]
        )

        st.session_state[reason_key] = ""

    # Store the latest snapshots.

    st.session_state[snapshot_key] = (
        current_snapshot
    )

    st.session_state[evidence_key] = (
        current_evidence
    )


# ==========================================
# 7. Render Single Scoring Dimension
# ==========================================

def render_scoring_dimension(
    student: dict,
    session: dict,
    dimension: dict,
    context: dict,
    rules: dict,
    language_scoring_allowed: bool,
) -> int | None:

    field = dimension["field"]

    allowed_scores = list(
        dimension["allowed_scores"]
    )

    default_score = get_default_dimension_score(
        dimension=dimension,
        context=context,
    )

    default_index = (

        allowed_scores.index(default_score)

        if default_score in allowed_scores

        else None

    )

    disabled = False

    if field == LANGUAGE_SCORE_FIELD:

        disabled = not language_scoring_allowed

    widget_key = get_scoring_widget_key(
        student,
        session,
        f"dimension_{field}",
    )

    with st.container(border=True):

        col1, col2 = st.columns([4, 1])

        with col1:

            st.markdown(
                f'**{dimension["name"]}**'
            )

        with col2:

            st.caption(
                f'权重 {dimension["weight"]:g}%'
            )

        description = dimension.get(
            "description"
        )

        if isinstance(description, str):

            if description.strip():

                st.caption(description)

        score = st.radio(

            "评分",

            options=allowed_scores,

            index=default_index,

            format_func=lambda value: (
                f"{value} 分"
            ),

            horizontal=True,

            disabled=disabled,

            label_visibility="collapsed",

            key=widget_key,

        )

        if score is not None:

            st.caption(
                SCORE_LABELS.get(score, "")
            )

        if field == KNOWLEDGE_SCORE_FIELD:

            suggested_score = context[
                "knowledge_scoring"
            ]["suggested_score"]

            if suggested_score is not None:

                st.caption(
                    f"自动参考评分："
                    f"{suggested_score} 分"
                )

            if disabled:

                score = suggested_score

        if field == LANGUAGE_SCORE_FIELD:

            if not language_scoring_allowed:

                score = None

    return score


# ==========================================
# 8. Render Feedback Dimensions
# ==========================================

def render_feedback_dimensions(
    student: dict,
    session: dict,
    context: dict,
    rules: dict,
    language_scoring_allowed: bool,
) -> dict:

    st.markdown("### 六项标准评分")

    scores = {}

    for dimension in context["dimensions"]:

        field = dimension["field"]

        scores[field] = render_scoring_dimension(

            student=student,

            session=session,

            dimension=dimension,

            context=context,

            rules=rules,

            language_scoring_allowed=(
                language_scoring_allowed
            ),

        )

    return scores


# ==========================================
# 9. Render Knowledge Override Reason
# ==========================================


def render_knowledge_override_reason(
    student: dict,
    session: dict,
    context: dict,
    rules: dict,
    scores: dict,
) -> str:

    score = scores.get(
        KNOWLEDGE_SCORE_FIELD
    )

    suggested_score = context[
        "knowledge_scoring"
    ]["suggested_score"]

    reason_key = get_scoring_widget_key(
        student,
        session,
        "knowledge_override_reason",
    )

    # No manual evaluation is required.

    if (
        score is None
        or score == suggested_score
    ):

        st.session_state.pop(
            reason_key,
            None,
        )

        return ""

    required = False

    st.info(
        "当前专业知识掌握评分采用教师人工评价。"
    )

    if reason_key not in st.session_state:

        st.session_state[reason_key] = ""

    reason = st.text_area(

        (
            "人工评分说明（必填）"
            if required
            else "人工评分说明（选填）"
        ),

        placeholder="说明人工评分的依据……",

        height=100,

        key=reason_key,

    )

    return reason.strip()



# ==========================================
# 10. Render Overall Score
# ==========================================

def render_overall_score(
    scores: dict,
    rules: dict,
) -> dict:

    st.markdown("### 综合评分")

    result = calculate_overall_score(

        feedback=scores,

        rules=rules,

    )

    completed_count = sum(

        scores.get(field) is not None

        for field in FEEDBACK_SCORE_FIELDS

    )

    total_count = len(
        FEEDBACK_SCORE_FIELDS
    )

    col1, col2 = st.columns(2)

    col1.metric(

        "评分完成情况",

        f"{completed_count} / {total_count}",

    )

    suggested_score = result["suggested_score"]

    maximum_score = rules[
        "overall_scoring"
    ]["maximum_score"]

    col2.metric(

        "综合评分",

        (
            f"{suggested_score} / {maximum_score}"

            if suggested_score is not None

            else "—"
        ),

    )

    st.progress(
        completed_count / total_count
    )

    if not result["is_complete"]:

        st.info(
            "完成全部六项评分后，"
            "系统将自动计算综合评分。"
        )

    elif suggested_score is not None:

        st.caption(
            f'加权计算结果：'
            f'{result["raw_score"]:.2f} 分'
        )

    with st.expander(
        "查看综合评分计算明细",
        expanded=False,
    ):

        rows = []

        for item in result["breakdown"]:

            rows.append({

                "评分指标": item["name"],

                "评分": item["score"],

                "权重": item["weight"],

                "加权得分": (

                    round(
                        item["weighted_score"],
                        2,
                    )

                    if item["weighted_score"] is not None

                    else None

                ),

            })

        st.dataframe(

            rows,

            hide_index=True,

            use_container_width=True,

        )

    return result


# ==========================================
# Handle Feedback Score Save
# ==========================================

def handle_feedback_score_save(
    student: dict,
    session: dict,
    scores: dict,
    knowledge_override_reason: str,
) -> None:

    session_number = session[
        "session_info"
    ]["session_number"]

    message_key = get_scoring_widget_key(

        student,

        session,

        "save_message",

    )

    try:

        saved_session = save_feedback_scores(

            student=student,

            session_number=session_number,

            expected_session=session,

            scores=scores,

            knowledge_override_reason=(
                knowledge_override_reason
            ),

        )

    except Exception as exc:

        st.error(
            f"标准评分保存失败：{exc}"
        )

        return

    # The scores have already been persisted.

    try:

        apply_saved_session(
            saved_session
        )

    except Exception:

        try:

            refresh_workspace_context()

        except Exception as refresh_error:

            recovery_key = get_scoring_widget_key(

                student,

                session,

                "workspace_refresh_required",

            )

            st.session_state[recovery_key] = True

            st.error(

                "评分已保存，但工作台刷新失败。"

                f"请重新加载工作台：{refresh_error}"

            )

            return

    overall_score = saved_session[
        "feedback"
    ]["overall_score"]

    if overall_score is None:

        message = "标准评分已保存。"

    else:

        message = (
            f"标准评分已保存，"
            f"综合评分：{overall_score} 分。"
        )

    st.session_state[message_key] = message

    st.rerun()


# ==========================================
# Render Scoring Save Feedback
# ==========================================

def render_scoring_save_feedback(
    student: dict,
    session: dict,
) -> None:

    message_key = get_scoring_widget_key(

        student,

        session,

        "save_message",

    )

    message = st.session_state.pop(

        message_key,

        None,

    )

    if message:

        st.toast(

            message,

            icon="✅",

        )


# ==========================================
# 11. Render Save Section
# ==========================================

def render_scoring_save_section(
    student: dict,
    session: dict,
    context: dict,
    rules: dict,
    scores: dict,
    overall_result: dict,
    knowledge_override_reason: str,
) -> None:

    st.markdown("### 保存标准评分")

    feedback = context["feedback"]

    metadata = context["assessment_metadata"]

    knowledge_result = context["knowledge_scoring"]

    overall_score = overall_result["suggested_score"]

    knowledge_score = scores.get(
        KNOWLEDGE_SCORE_FIELD
    )

    if (
        knowledge_score is None
        or knowledge_score == knowledge_result["suggested_score"]
    ):

        knowledge_override_reason = ""

    scores_saved = (
        all(
            feedback.get(field) == scores.get(field)
            for field in FEEDBACK_SCORE_FIELDS
        )
        and feedback["overall_score"] == overall_score
        and metadata["suggested_knowledge_score"]
        == knowledge_result["average_score"]
        and metadata["knowledge_sample_count"]
        == knowledge_result["sample_count"]
        and metadata["suggested_overall_score"]
        == overall_score
        and metadata["knowledge_override_reason"]
        == knowledge_override_reason.strip()
        and metadata["overall_override_reason"] == ""
    )

    if scores_saved:

        st.success(
            "当前标准评分与已保存数据一致。"
        )

    else:

        st.info(
            "当前评分尚未保存。"
        )

    if st.button(
        "保存标准评分",
        type="primary",
        use_container_width=True,
        icon=":material/save:",
        key=get_scoring_widget_key(
            student,
            session,
            "save_scores",
        ),
    ):

        with st.spinner("正在保存标准评分..."):

            handle_feedback_score_save(
                student=student,
                session=session,
                scores=scores,
                knowledge_override_reason=(
                    knowledge_override_reason
                ),
            )


# ==========================================
# 12. Main Scoring View
# ==========================================


def render_scoring_view() -> None:

    student = get_current_student()

    session = get_current_session()

    recovery_key = get_scoring_widget_key(

        student,

        session,

        "workspace_refresh_required",

    )

    if st.session_state.get(recovery_key):

        try:

            refresh_workspace_context()

        except Exception as exc:

            st.warning(
                "评分已经保存，但工作台尚未恢复。"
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

        context = get_scoring_context(

            student=student,

            session=session,

        )

        rules = get_scoring_rules(
            session
        )

    except Exception as exc:

        st.error(
            f"加载标准评分数据失败：{exc}"
        )

        return

    initialize_scoring_form_state(

        student=student,

        session=session,

        context=context,

    )

    render_scoring_header(
        context
    )

    render_scoring_save_feedback(

        student=student,

        session=session,

    )

    st.divider()

    render_knowledge_scoring_evidence(
        context
    )

    st.divider()

    language_scoring_allowed = (
        render_language_scoring_evidence(

            context=context,

            rules=rules,

        )
    )

    st.divider()

    scores = render_feedback_dimensions(

        student=student,

        session=session,

        context=context,

        rules=rules,

        language_scoring_allowed=(
            language_scoring_allowed
        ),

    )

    knowledge_override_reason = (
        render_knowledge_override_reason(

            student=student,

            session=session,

            context=context,

            rules=rules,

            scores=scores,

        )
    )

    st.divider()

    overall_result = render_overall_score(

        scores=scores,

        rules=rules,

    )

    st.divider()

    render_scoring_save_section(

        student=student,

        session=session,

        context=context,

        rules=rules,

        scores=scores,

        overall_result=overall_result,

        knowledge_override_reason=(
            knowledge_override_reason
        ),

    )

