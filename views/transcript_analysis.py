
import streamlit as st
from st_aggrid import (
    AgGrid,
    GridOptionsBuilder,
    DataReturnMode
)

from services.student_service import (
    get_student_by_id,
    complete_student_analysis,
)

from repositories.transcript_repository import (
    load_transcript_analysis
)

from services.transcript_service import (
    get_transcript_table,
    get_transcript_statistics,
    create_empty_transcript,
    update_transcript_courses,
    synchronize_transcript_context,
    get_transcript_statistical_eligibility
)

import pandas as pd

from repositories.transcript_repository import (
    save_transcript_analysis
)
from services.major_taxonomy_service import (
    build_course_major_family_map
)

from services.transcript_matching_service import (
    match_transcript_courses,
    get_matching_summary,
    confirm_course_match,
    remove_course_match,
    get_manual_matching_courses,
    search_knowledge_base_courses,
    resolve_course_match,
    resolve_course_match_with_rules
)

from services.course_alias_service import (
    build_alias_index
)

from services.course_alias_learning_service import (
    learn_course_alias
)

from repositories.course_repository import (
    load_all_courses,
    create_course_record
)

from models.course import COURSE_CATEGORIES
from ui.components import render_page_header, render_metric_cards
from ui.labels import (
    get_matching_status_label, get_matching_method_label,
    get_classification_status_label, get_course_status_label,
    get_primary_category_label, get_secondary_category_label,
    get_course_category_label, get_commonality_status_label
)

TABLE_LABELS = {
    "Course No.": "序号", "Course Name": "课程名称", "Grade": "成绩",
    "Course ID": "课程编号", "Matching Status": "匹配状态",
    "Classification Status": "分类状态", "Course Category": "课程分类",
    "Major Families": "专业大类", "Knowledge Domain": "知识领域",
    "Course Commonality": "课程共性", "Course Introduction": "课程简介",
    "Mind Map": "知识导图"
}

def display_category(value):
    if not isinstance(value, str):
        return value
    parts = value.split(" / ")
    return " / ".join(get_primary_category_label(part) if i == 0
                      else get_secondary_category_label(part)
                      for i, part in enumerate(parts))


from services.transcript_classification_service import (
    classify_transcript_courses,
    confirm_course_classification,
    reset_course_classification,
    get_classification_review_courses,
    get_classification_summary
)

from repositories.statistics_repository import (
    load_commonality_statistics
)

from services.course_commonality_service import (
    build_transcript_commonality_map
)

from services.special_course_service import (
    get_general_elective_course,
    get_general_elective_candidates,
    assign_general_elective,
    assign_general_electives,
    get_excluded_course_ids
)

from services.transcript_export_service import (
    save_transcript_excel,
    open_student_folder
)

# ==========================================
# Page Navigation
# ==========================================

if st.button(
    "返回学生详情",
    icon=":material/arrow_back:"
):

    st.switch_page(
        "views/student_detail.py"
    )


# ==========================================
# Get Selected Student
# ==========================================

student_id = st.session_state.get(
    "selected_student_id"
)

students = st.session_state.get(
    "students", []
)

student = get_student_by_id(
    students,
    student_id
)

if student is None:

    st.warning("请先选择学生。")

    st.stop()


# ==========================================
# Save Matching Result
# ==========================================

def save_matching_result(
    student: dict,
    original_transcript: dict,
    updated_transcript: dict,
    message: str,
    learn_alias_course_no: int | None = None,
    keep_manual_dialog_open: bool = False,
    keep_classification_dialog_open: bool = False,
):

    current_transcript = load_transcript_analysis(
        student
    )

    if current_transcript is None:

        current_transcript = create_empty_transcript(
            student
        )

    current_transcript = synchronize_transcript_context(
        transcript=current_transcript,
        student=student
    )

    if current_transcript != original_transcript:

        raise ValueError(
            "磁盘中的成绩单已发生变化。"
            "请关闭弹窗并刷新后再保存。"
        )

    save_transcript_analysis(
        student=student,
        transcript=updated_transcript
    )

    student_id = student["student_id"]

    # Learn only after the transcript has been saved successfully.
    warning_key = f"transcript_alias_warning_{student_id}"
    st.session_state.pop(warning_key, None)

    if learn_alias_course_no is not None:
        try:
            matched_course = next(
                course for course in updated_transcript["courses"]
                if course["course_no"] == learn_alias_course_no
            )
            if (
                matched_course["matching"]["status"] == "matched"
                and matched_course["matching"]["method"] == "manual"
                and matched_course.get("course_id")
            ):
                result = learn_course_alias(
                    course_name=matched_course["course_name"],
                    target_course_id=matched_course["course_id"],
                    student_major=updated_transcript.get("major")
                )
                status = result["status"]
                if status == "added":
                    st.session_state.pop("knowledge_base_courses", None)
                    message += f" 已自动添加别名：{result['alias']}。"
                elif status == "already_exists":
                    message += " 目标课程已包含该名称，无需重复添加。"
                elif status != "excluded_course":
                    reasons = {
                        "conflict": "别名与其他课程存在冲突，未自动添加。",
                        "empty_alias": "清洗后无有效别名，未自动添加。",
                        "target_not_theoretical": "目标课程尚不满足理论课程后缀清洗条件，未自动添加。"
                    }
                    st.session_state[warning_key] = reasons.get(
                        status, f"别名未添加：{status}"
                    )
        except Exception as error:
            # Alias learning is secondary; never undo a saved match.
            st.session_state[warning_key] = f"成绩单已保存，但别名学习失败：{error}"

    st.session_state.pop(
        f"transcript_draft_{student_id}",
        None
    )

    version_key = (
        f"transcript_editor_version_{student_id}"
    )

    st.session_state[version_key] = (
        st.session_state.get(version_key, 0) + 1
    )

    st.session_state[
        f"transcript_message_{student_id}"
    ] = message

    if keep_manual_dialog_open:
        st.session_state[
            f"reopen_manual_matching_{student_id}"
        ] = True

    if keep_classification_dialog_open:
        st.session_state[
            f"reopen_classification_{student_id}"
        ] = True

    st.rerun()


# ==========================================
# Quick General Elective Assignment
# ==========================================

def render_general_elective_assignment(
    student: dict,
    transcript: dict,
    selected_course_no: int,
    knowledge_base_courses: list
):

    widget_suffix = (
        f"{student['student_id']}_{selected_course_no}"
    )

    try:

        elective_course = get_general_elective_course(
            knowledge_base_courses
        )

    except (ValueError, OSError) as error:

        st.warning(
            f"无法分配其他公选课：{error}"
        )

        return

    elective_course_id = elective_course["course_id"]

    selected_course = next(
        course
        for course in transcript["courses"]
        if course["course_no"] == selected_course_no
    )

    already_assigned = (
        selected_course.get("course_id") == elective_course_id
        and selected_course["matching"]["status"] == "matched"
        and selected_course["classification"]["status"] == "classified"
        and selected_course["classification"]["course_category"]["primary"]
        == "General Elective"
    )

    if already_assigned:

        st.caption("当前课程已归入其他公选课。")

        return

    if st.button(
        "一键设为其他公选课",
        icon=":material/category:",
        width="stretch",
        key=f"assign_elective_{widget_suffix}"
    ):

        try:

            updated_transcript = assign_general_elective(
                transcript=transcript,
                course_no=selected_course_no,
                knowledge_base_courses=load_all_courses(),
                allow_reassignment=True
            )

            save_matching_result(
                student=student,
                original_transcript=transcript,
                updated_transcript=updated_transcript,
                message=(
                    f"已设为其他公选课："
                    f"{selected_course['course_name']}"
                ),
                keep_manual_dialog_open=True
            )

        except (ValueError, OSError) as error:

            st.error(
                f"分配失败：{error}"
            )

# ==========================================
# Assign General Electives Dialog
# ==========================================

@st.dialog(
    "批量分配公共选修课",
    width="large"
)
def assign_general_electives_dialog(
    student: dict,
    transcript: dict
):

    student_id = student["student_id"]

    # --------------------------------------
    # Load Knowledge Base
    # --------------------------------------

    try:

        knowledge_base_courses = load_all_courses()

        elective_course = get_general_elective_course(
            knowledge_base_courses
        )

    except (ValueError, OSError) as error:

        st.error(
            f"无法分配公共选修课：{error}"
        )

        return

    elective_course_id = elective_course["course_id"]

    # --------------------------------------
    # Get Available Courses
    # --------------------------------------

    candidates = [
        course
        for course in transcript.get("courses", [])
        if course.get("course_id") != elective_course_id
        and course.get("matching", {}).get("status") != "matched"
    ]

    # --------------------------------------
    # Check Available Courses
    # --------------------------------------

    if not candidates:

        st.info(
            "没有可分配的课程。"
        )

        if st.button(
            "关闭",
            width="stretch",
            key=f"close_electives_empty_{student_id}"
        ):

            st.rerun()

        return

    # --------------------------------------
    # Initialize Course Selection Table
    # --------------------------------------

    st.subheader("选择课程")

    st.caption(
        "请选择需要归入公共选修课的课程。"
    )

    selection_df_key = (
        f"elective_table_data_{student_id}"
    )

    version_key = (
        f"elective_table_version_{student_id}"
    )

    if version_key not in st.session_state:

        st.session_state[version_key] = 0

    rows = []

    for course in candidates:

        rows.append({
            "Select": False,
            "Course No.": course["course_no"],
            "Course Name": course["course_name"],
            "Grade": (
                str(course["grade"])
                if course.get("grade") is not None
                else "-"
            ),
            "Matching Status": get_matching_status_label(course.get(
                "matching", {}
            ).get("status", "pending"))
        })

    base_df = pd.DataFrame(rows)

    if selection_df_key not in st.session_state:

        st.session_state[selection_df_key] = (
            base_df.copy()
        )

    elif not st.session_state[
        selection_df_key
    ].drop(columns=["Select"]).equals(
        base_df.drop(columns=["Select"])
    ):

        st.session_state[selection_df_key] = (
            base_df.copy()
        )

        st.session_state[version_key] += 1

    # --------------------------------------
    # Selection Actions
    # --------------------------------------

    select_col, clear_col, _ = st.columns(
        [1, 1, 4]
    )

    if select_col.button(
        "全选",
        width="stretch",
        key=f"elective_select_all_{student_id}"
    ):

        st.session_state[
            selection_df_key
        ]["Select"] = True

        st.session_state[version_key] += 1

    if clear_col.button(
        "清空选择",
        width="stretch",
        key=f"elective_clear_{student_id}"
    ):

        st.session_state[
            selection_df_key
        ]["Select"] = False

        st.session_state[version_key] += 1

    # --------------------------------------
    # Render Course Selection Table
    # --------------------------------------

    edited_df = st.data_editor(
        st.session_state[selection_df_key],
        column_config={
            "Select": st.column_config.CheckboxColumn(
                "选择",
                default=False,
                width="small"
            ),
            "Course No.": st.column_config.NumberColumn(
                "序号",
                width="small"
            ),
            "Course Name": st.column_config.TextColumn(
                "课程名称",
                width="large"
            ),
            "Grade": st.column_config.TextColumn(
                "成绩",
                width="small"
            ),
            "Matching Status": st.column_config.TextColumn(
                "匹配状态"
            )
        },
        disabled=[
            "Course No.",
            "Course Name",
            "Grade",
            "Matching Status"
        ],
        hide_index=True,
        num_rows="fixed",
        height=450,
        width="stretch",
        key=(
            f"elective_editor_{student_id}_"
            f"{st.session_state[version_key]}"
        )
    )

    # --------------------------------------
    # Get Selected Courses
    # --------------------------------------

    selected_numbers = (
        edited_df.loc[
            edited_df["Select"] == True,
            "Course No."
        ]
        .astype(int)
        .tolist()
    )

    # --------------------------------------
    # Selection Summary
    # --------------------------------------

    col1, col2 = st.columns(2)

    col1.metric(
        "可选课程",
        len(candidates)
    )

    col2.metric(
        "已选课程",
        len(selected_numbers)
    )

    # --------------------------------------
    # Assignment Actions
    # --------------------------------------

    assign_col, cancel_col = st.columns(2)

    if assign_col.button(
        f"分配所选课程（{len(selected_numbers)})",
        type="primary",
        disabled=not selected_numbers,
        width="stretch",
        key=f"confirm_electives_{student_id}"
    ):

        try:

            updated_transcript = assign_general_electives(
                transcript=transcript,
                course_numbers=selected_numbers,
                knowledge_base_courses=knowledge_base_courses,
                allow_reassignment=False
            )

            st.session_state.pop(
                selection_df_key,
                None
            )

            st.session_state[version_key] += 1

            save_matching_result(
                student=student,
                original_transcript=transcript,
                updated_transcript=updated_transcript,
                message=(
                    f"{len(selected_numbers)} 门课程"
                    "已分配为公共选修课。"
                )
            )

        except (ValueError, OSError) as error:

            st.error(
                f"分配失败：{error}"
            )

    if cancel_col.button(
        "取消",
        width="stretch",
        key=f"cancel_electives_{student_id}"
    ):

        st.session_state.pop(
            selection_df_key,
            None
        )

        st.session_state[version_key] += 1

        st.rerun()


# ==========================================
# Manual Course Matching Dialog
# ==========================================

@st.dialog(
    "人工匹配",
    width="large"
)
def manual_matching_dialog(
    student: dict,
    transcript: dict
):

    student_id = student["student_id"]

    message = st.session_state.pop(
        f"transcript_message_{student_id}", None
    )
    if message:
        st.success(message)

    warning = st.session_state.pop(
        f"transcript_alias_warning_{student_id}", None
    )
    if warning:
        st.warning(warning)

    knowledge_base_courses = load_all_courses()

    include_matched = st.checkbox(
        "包含已匹配课程",
        value=False,
        key=f"manual_include_matched_{student_id}"
    )

    manual_courses = get_manual_matching_courses(
        transcript=transcript,
        knowledge_base_courses=knowledge_base_courses,
        include_matched=include_matched
    )

    if not manual_courses:

        st.success(
            "没有需要人工匹配的课程。"
        )

        if st.button("关闭"):

            st.rerun()

        return

    course_options = {
        course["course_no"]: course
        for course in manual_courses
    }

    st.caption(
        f"可选课程：{len(manual_courses)}"
    )

    selected_course_no = st.selectbox(
        "成绩单课程",
        options=list(course_options.keys()),
        format_func=lambda no: (
            f"{no}. "
            f"{course_options[no]['course_name']} "
            f"[{get_matching_status_label(course_options[no]['matching_status'])}]"
        ),
        key=f"manual_course_no_{student_id}"
    )

    selected_course = course_options[
        selected_course_no
    ]

    course_name = selected_course["course_name"]

    current_course_id = selected_course["course_id"]

    widget_suffix = (
        f"{student_id}_{selected_course_no}"
    )

    if current_course_id:

        st.caption(
            f"当前课程编号：{current_course_id}"
        )

    # --------------------------------------
    # Quick General Elective Assignment
    # --------------------------------------

    render_general_elective_assignment(
        student=student,
        transcript=transcript,
        selected_course_no=selected_course_no,
        knowledge_base_courses=knowledge_base_courses
    )

    st.divider()

    # --------------------------------------
    # Automatic Matching Candidates
    # --------------------------------------

    st.markdown("**推荐匹配候选**")

    candidates = []

    try:
        excluded_ids = get_excluded_course_ids(
            purpose="semantic_matching"
        )
        matching_courses = [
            course for course in knowledge_base_courses
            if course["course_id"] not in excluded_ids
        ]
        match_result = resolve_course_match_with_rules(
            course_name=course_name,
            alias_index=build_alias_index(matching_courses),
            knowledge_base_courses=matching_courses,
            student_major=transcript.get("major"),
            full_knowledge_base_courses=knowledge_base_courses
        )
        candidates = match_result.get("candidates", [])

        for warning in match_result.get("warnings", []):
            st.warning(warning)

        for rule in match_result.get("matched_rules", []):
            st.caption(
                f"{rule['rule_id']} | {rule['target_course_name']} | "
                f"关键词：{', '.join(rule['matched_keywords'])}"
            )

    except (ValueError, OSError) as error:
        st.warning(f"无法获取匹配候选：{error}")

    if candidates:
        st.dataframe(
            [
                {
                    "课程编号": candidate["course_id"],
                    "课程名称": candidate["course_name"],
                    "匹配方式": get_matching_method_label(candidate["match_type"]),
                    "规则编号": ", ".join(candidate.get("rule_ids", [])),
                    "命中关键词": ", ".join(
                        candidate.get("matched_keywords", [])
                    )
                }
                for candidate in candidates
            ],
            hide_index=True,
            width="stretch"
        )

        candidate_options = {
            candidate["course_id"]: candidate
            for candidate in candidates
        }
        suggested_id = st.selectbox(
            "选择推荐课程",
            options=list(candidate_options),
            index=0 if len(candidate_options) == 1 else None,
            format_func=lambda cid: (
                f"{candidate_options[cid]['course_name']} ({cid})"
            ),
            key=f"suggested_course_{widget_suffix}"
        )

        if st.button(
            "确认推荐匹配",
            disabled=suggested_id is None,
            width="stretch",
            key=f"confirm_suggested_{widget_suffix}"
        ):
            try:
                updated_transcript = confirm_course_match(
                    transcript=transcript,
                    course_no=selected_course_no,
                    course_id=suggested_id,
                    knowledge_base_courses=load_all_courses()
                )
                save_matching_result(
                    student=student,
                    original_transcript=transcript,
                    updated_transcript=updated_transcript,
                    message="已确认推荐课程匹配。",
                    learn_alias_course_no=selected_course_no,
                    keep_manual_dialog_open=True
                )
            except (ValueError, OSError) as error:
                st.error(str(error))
    else:
        st.info("未找到符合匹配规则的课程候选。")

    # --------------------------------------
    # Search Knowledge Base
    # --------------------------------------

    st.divider()

    search_query = st.text_input(
        "搜索课程知识库",
        value=course_name,
        key=f"manual_search_{widget_suffix}"
    )

    search_results = search_knowledge_base_courses(
        query=search_query,
        knowledge_base_courses=knowledge_base_courses
    )

    result_options = {
        course["course_id"]: course
        for course in search_results
    }

    selected_course_id = st.selectbox(
        "选择知识库课程",
        options=list(result_options.keys()),
        index=None,
        placeholder="请选择课程…",
        format_func=lambda cid: (
            f"{result_options[cid]['course_name']} "
            f"({cid}) "
            f"[{get_course_status_label(result_options[cid]['data_status'])}]"
        ),
        key=f"manual_target_{widget_suffix}"
    )

    if selected_course_id:

        target_course = next(
            (
                course
                for course in knowledge_base_courses
                if course["course_id"] == selected_course_id
            ),
            None
        )

        if target_course:

            with st.expander(
                "所选课程详情",
                expanded=True
            ):

                st.write(
                    target_course.get(
                        "course_name_en"
                    ) or ""
                )

                st.write(
                    target_course.get(
                        "course_introduction"
                    ) or "课程内容尚未生成。"
                )

                st.caption(
                    f"数据状态："
                    f"{get_course_status_label(target_course.get('data_status'))}"
                )

    # --------------------------------------
    # Confirm Existing Course
    # --------------------------------------

    if st.button(
        "确认匹配",
        type="primary",
        disabled=selected_course_id is None,
        width="stretch",
        key=f"manual_confirm_{widget_suffix}"
    ):

        try:

            latest_courses = load_all_courses()

            updated_transcript = confirm_course_match(
                transcript=transcript,
                course_no=selected_course_no,
                course_id=selected_course_id,
                knowledge_base_courses=latest_courses
            )

            save_matching_result(
                student=student,
                original_transcript=transcript,
                updated_transcript=updated_transcript,
                message="人工课程匹配完成。",
                learn_alias_course_no=selected_course_no,
                keep_manual_dialog_open=True
            )

        except (ValueError, OSError) as error:

            st.error(str(error))

    # --------------------------------------
    # Create New Knowledge Base Course
    # --------------------------------------

    st.divider()

    with st.expander(
        "新建知识库课程"
    ):

        st.info(
            "新课程将以"
            "待生成状态创建。"
        )

        new_course_name = st.text_input(
            "标准课程名称",
            value=course_name,
            key=f"manual_new_name_{widget_suffix}"
        )

        confirm_creation = st.checkbox(
            "我已确认该课程"
            "尚未存在于知识库中。",
            key=f"manual_new_confirm_{widget_suffix}"
        )

        if st.button(
            "创建并匹配",
            disabled=(
                not new_course_name.strip()
                or not confirm_creation
            ),
            width="stretch",
            key=f"manual_create_{widget_suffix}"
        ):

            created_course = None

            try:

                current_transcript = (
                    load_transcript_analysis(student)
                )

                if current_transcript is None:

                    current_transcript = (
                        create_empty_transcript(student)
                    )

                current_transcript = (
                    synchronize_transcript_context(
                        transcript=current_transcript,
                        student=student
                    )
                )

                if current_transcript != transcript:

                    raise ValueError(
                        "磁盘中的成绩单已发生变化。"
                        "请刷新页面。"
                    )

                latest_courses = load_all_courses()

                latest_index = build_alias_index(
                    latest_courses
                )

                existing_match = resolve_course_match(
                    course_name=new_course_name.strip(),
                    alias_index=latest_index
                )

                if existing_match["candidates"]:

                    raise ValueError(
                        "发现可能重复的课程。"
                        "请检查已有候选课程。"
                    )

                created_course = create_course_record(
                    new_course_name.strip()
                )

                latest_courses = load_all_courses()

                updated_transcript = confirm_course_match(
                    transcript=transcript,
                    course_no=selected_course_no,
                    course_id=created_course["course_id"],
                    knowledge_base_courses=latest_courses
                )

                # Invalidate cached knowledge base

                st.session_state.pop(
                    "knowledge_base_courses",
                    None
                )

                save_matching_result(
                    student=student,
                    original_transcript=transcript,
                    updated_transcript=updated_transcript,
                    message=(
                        "新知识库课程"
                        "已创建并匹配。"
                    ),
                    learn_alias_course_no=selected_course_no,
                    keep_manual_dialog_open=True
                )

            except (ValueError, OSError) as error:

                st.error(str(error))

                if created_course is not None:

                    st.warning(
                        "知识库课程已"
                        "创建，但匹配结果未"
                        "保存。请刷新后匹配"
                        "已存在的课程。"
                    )

    # --------------------------------------
    # Remove Existing Match
    # --------------------------------------

    if current_course_id:

        st.divider()

        confirm_remove = st.checkbox(
            "确认解除当前课程匹配",
            key=f"manual_remove_confirm_{widget_suffix}"
        )

        if st.button(
            "解除匹配",
            disabled=not confirm_remove,
            width="stretch",
            key=f"manual_remove_{widget_suffix}"
        ):

            try:

                updated_transcript = remove_course_match(
                    transcript=transcript,
                    course_no=selected_course_no
                )

                save_matching_result(
                    student=student,
                    original_transcript=transcript,
                    updated_transcript=updated_transcript,
                    message="已解除课程匹配。",
                    keep_manual_dialog_open=True
                )

            except (ValueError, OSError) as error:

                st.error(str(error))

    st.divider()

    if st.button(
        "关闭",
        width="stretch",
        key=f"manual_close_{student_id}"
    ):

        st.rerun()

# ==========================================
# Course Classification Review Dialog
# ==========================================

@st.dialog(
    "人工分类",
    width="large"
)
def classification_review_dialog(
    student: dict,
    transcript: dict
):

    student_id = student["student_id"]

    message = st.session_state.pop(
        f"transcript_message_{student_id}",
        None
    )

    if message:
        st.success(message)

    knowledge_base_courses = load_all_courses()

    course_index = {
        course["course_id"]: course
        for course in knowledge_base_courses
    }

    include_classified = st.checkbox(
        "包含已分类课程",
        value=False,
        key=f"class_include_{student_id}"
    )

    review_courses = get_classification_review_courses(
        transcript=transcript,
        include_classified=include_classified
    )

    if not review_courses:

        st.success(
            "没有需要人工确认分类的课程。"
        )

        if st.button(
            "关闭",
            key=f"class_empty_close_{student_id}"
        ):
            st.rerun()

        return

    course_options = {
        course["course_no"]: course
        for course in review_courses
    }

    selected_no = st.selectbox(
        "成绩单课程",
        options=list(course_options.keys()),
        format_func=lambda no: (
            f"{no}. "
            f"{course_options[no]['course_name']} "
            f"[{get_classification_status_label(course_options[no]['classification']['status'])}]"
        ),
        key=f"class_course_{student_id}"
    )

    course = course_options[selected_no]

    suffix = f"{student_id}_{selected_no}"

    linked_course = course_index.get(
        course["course_id"]
    )

    current_category = course[
        "classification"
    ]["course_category"]

    st.divider()

    st.markdown(
        f"**学生专业：** {student['major']}"
    )

    st.markdown(
        f"**课程名称：** {course['course_name']}"
    )

    st.caption(
        f"成绩：{course['grade']}"
    )

    # --------------------------------------
    # Knowledge Base Reference
    # --------------------------------------

    reference_category = {
        "primary": None,
        "secondary": None
    }

    if linked_course:

        reference_category = linked_course.get(
            "course_category",
            reference_category
        )

        with st.expander(
            "知识库参考",
            expanded=True
        ):

            st.markdown(
                f"**标准课程：** "
                f"{linked_course['course_name']}"
            )

            st.caption(
                f"课程编号：{linked_course['course_id']}"
            )

            st.write(
                "数据状态：",
                get_course_status_label(linked_course.get("data_status"))
            )

            st.write(
                "默认分类：",
                get_course_category_label(reference_category)
            )

            st.write(
                "相关专业：",
                ", ".join(
                    linked_course.get("course_tags", [])
                )
            )

            st.write(
                "知识领域：",
                ", ".join(
                    linked_course.get(
                        "knowledge_domains", []
                    )
                )
            )

            st.write(
                linked_course.get(
                    "course_introduction"
                ) or "课程内容尚未生成。"
            )

            major_categories = linked_course.get(
                "major_categories", {}
            )

            if major_categories:

                st.markdown(
                    "**各专业课程分类**"
                )

                st.dataframe(
                    [
                        {
                            "专业": major,
                            "一级分类": get_primary_category_label(category["primary"]),
                            "二级分类": get_secondary_category_label(category["secondary"])
                        }
                        for major, category
                        in major_categories.items()
                    ],
                    hide_index=True,
                    width="stretch"
                )

    else:

        st.warning(
            "没有有效的知识库参考。"
            "需要人工判断课程分类。"
        )

    # --------------------------------------
    # Select Category
    # --------------------------------------

    st.divider()

    st.subheader("课程分类")

    primary_options = [
        None,
        *COURSE_CATEGORIES.keys()
    ]

    default_primary = current_category["primary"]

    if default_primary not in primary_options:

        default_primary = None

    col1, col2 = st.columns(2)

    primary = col1.selectbox(
        "一级分类",
        options=primary_options,
        index=primary_options.index(
            default_primary
        ),
        format_func=lambda value: (
            get_primary_category_label(value) if value else "请选择分类"
        ),
        key=f"class_primary_{suffix}"
    )

    secondary_options = [None]

    if primary:

        secondary_options.extend(
            COURSE_CATEGORIES[primary] or []
        )

    default_secondary = current_category[
        "secondary"
    ]

    if default_secondary not in secondary_options:

        default_secondary = None

    secondary = col2.selectbox(
        "二级分类",
        options=secondary_options,
        index=secondary_options.index(
            default_secondary
        ),
        format_func=lambda value: (
            get_secondary_category_label(value) if value else "无"
        ),
        disabled=len(secondary_options) == 1,
        key=f"class_secondary_{suffix}_{primary}"
    )

    category_valid = (
        primary is not None
        and (
            not COURSE_CATEGORIES[primary]
            or secondary is not None
        )
    )

    # --------------------------------------
    # Save Classification
    # --------------------------------------

    if st.button(
        "确认分类",
        type="primary",
        disabled=not category_valid,
        width="stretch",
        key=f"class_confirm_{suffix}"
    ):

        try:

            updated_transcript = (
                confirm_course_classification(
                    transcript=transcript,
                    course_no=selected_no,
                    primary=primary,
                    secondary=secondary
                )
            )

            save_matching_result(
                student=student,
                original_transcript=transcript,
                updated_transcript=updated_transcript,
                message="课程分类已确认。",
                keep_classification_dialog_open=True
            )

        except (ValueError, OSError) as error:

            st.error(str(error))

    # --------------------------------------
    # Reset Classification
    # --------------------------------------

    reset_col, close_col = st.columns(2)

    if reset_col.button(
        "重置分类",
        width="stretch",
        key=f"class_reset_{suffix}"
    ):

        try:

            updated_transcript = (
                reset_course_classification(
                    transcript=transcript,
                    course_no=selected_no
                )
            )

            save_matching_result(
                student=student,
                original_transcript=transcript,
                updated_transcript=updated_transcript,
                message="课程分类已重置。",
                keep_classification_dialog_open=True
            )

        except (ValueError, OSError) as error:

            st.error(str(error))

    if close_col.button(
        "关闭",
        width="stretch",
        key=f"class_close_{suffix}"
    ):

        st.rerun()

# ==========================================
# Render Statistical Eligibility
# ==========================================

def render_statistical_eligibility(
    transcript: dict,
    knowledge_base_courses: list
):

    result = get_transcript_statistical_eligibility(
        transcript=transcript,
        knowledge_base_courses=knowledge_base_courses
    )

    st.subheader(
        "课程共性统计资格"
    )

    if result["eligible"]:

        st.success(
            "当前成绩单符合"
            "课程共性统计条件。"
        )

        return

    st.warning(
        "当前成绩单暂不符合"
        "课程共性统计条件。"
    )

    reason_labels = {
        "missing_major":
            "缺少学生专业。",

        "empty_transcript":
            "成绩单中没有课程。",


        "unmatched_courses":
            "部分课程尚未匹配。",

        "missing_course_references":
            "部分关联课程已不存在"
            "于知识库中。"
    }

    for reason in result["reasons"]:

        st.markdown(
            f"- {reason_labels.get(reason, reason)}"
        )

    if result["unmatched_count"]:

        st.caption(
            f"未匹配课程："
            f"{result['unmatched_count']}"
        )

    if result["missing_reference_count"]:

        st.caption(
            f"缺失课程引用："
            f"{result['missing_reference_count']}"
        )

# ==========================================
# Render Course Commonality Context
# ==========================================

def render_commonality_context(
    transcript: dict,
    commonality_statistics: dict | None,
    loading_error: str | None = None
):

    st.subheader("课程共性")

    major = transcript.get("major")

    if loading_error is not None:

        st.warning(
            f"统计数据加载失败：{loading_error}"
        )

        return

    if commonality_statistics is None:

        st.info(
            "课程共性统计"
            "尚未生成。"
        )

        st.caption(
            "请在"
            "课程知识库中更新统计。"
        )

        return

    # --------------------------------------
    # Get Major Statistics
    # --------------------------------------

    major_statistics = (
        commonality_statistics["major_statistics"]
    )

    major_data = major_statistics.get(
        major.strip() if isinstance(major, str) else ""
    )

    sample_size = (
        major_data["sample_size"]
        if major_data is not None
        else 0
    )

    generated_at = commonality_statistics[
        "generated_at"
    ]

    # --------------------------------------
    # Display Statistics Context
    # --------------------------------------

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "学生专业",
        major or "—"
    )

    col2.metric(
        "有效样本",
        sample_size
    )

    col3.metric(
        "最近更新",
        generated_at[:10]
    )

    st.caption(
        f"统计生成时间：{generated_at}"
    )

    # --------------------------------------
    # Sample Size Assessment
    # --------------------------------------

    if sample_size == 0:

        st.info(
            "该专业暂无"
            "有效历史样本。"
        )

    elif sample_size < 10:

        st.warning(
            "样本数量不足。"
            "请谨慎参考课程共性。"
        )

    elif sample_size < 30:

        st.caption(
            "初步统计参考。"
        )

    elif sample_size < 100:

        st.caption(
            "样本数量适中。"
        )

    else:

        st.caption(
            "历史样本相对丰富。"
        )

    st.caption(
        "课程共性基于已保存的"
        "学生具体本科专业的"
        "历史统计数据。统计数据"
        "在课程知识库中手动更新。"
    )

# ==========================================
# Page Header
# ==========================================

render_page_header("学生成绩单分析", "Transcript Analysis")

st.divider()


# ==========================================
# Load Transcript Analysis
# ==========================================

try:

    transcript = load_transcript_analysis(student)

    if transcript is None:

        transcript = create_empty_transcript(student)

    transcript = synchronize_transcript_context(
        transcript=transcript,
        student=student
    )

    knowledge_base_courses = load_all_courses()

    major_family_map = build_course_major_family_map(
        courses=knowledge_base_courses,
        language="en"
    )

except (ValueError, OSError) as error:

    st.error(str(error))

    st.stop()


# ==========================================
# Student Overview
# ==========================================

with st.container(border=True, key="transcript_overview_container"):

    student_code = student.get("student_code")

    display_name = (
        f"{student['name']} ({student_code})"
        if student_code
        else student["name"]
    )

    st.subheader(display_name)

    st.write(f"专业：{student['major']}")

    st.divider()

    statistics = get_transcript_statistics(
        transcript=transcript,
        knowledge_base_courses=knowledge_base_courses
    )

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "课程总数",
        statistics["total_courses"]
    )

    col2.metric(
        "已分类课程",
        statistics["classified_courses"]
    )

    col3.metric(
        "分类进度",
        f"{statistics['classification_progress']:.1%}"
    )


# ==========================================
# Editable Transcript Table
# ==========================================

st.subheader("课程分析")

# Define standard table columns
TABLE_COLUMNS = [
    "Course No.",
    "Course Name",
    "Grade",
    "Course ID",
    "Matching Status",
    "Classification Status",
    "Course Category",
    "Major Families",
    "Knowledge Domain",
    "Course Commonality",
    "Course Introduction",
    "Mind Map"
]

# ==========================================
# Load Course Commonality Statistics
# ==========================================

commonality_statistics = None

commonality_loading_error = None

commonality_map = {}

try:

    commonality_statistics = (
        load_commonality_statistics()
    )

    commonality_map = (
        build_transcript_commonality_map(
            transcript=transcript,
            statistics=commonality_statistics,
            knowledge_base_courses=knowledge_base_courses
        )
    )

except (ValueError, OSError) as error:

    commonality_loading_error = str(error)

    commonality_map = {}


# ==========================================
# Convert Transcript Data to DataFrame
# ==========================================

table = get_transcript_table(
    transcript=transcript,
    knowledge_base_courses=knowledge_base_courses,
    commonality_map=commonality_map,
    major_family_map=major_family_map
)
df = pd.DataFrame(
    table,
    columns=TABLE_COLUMNS
)

# Set explicit column data types
df["Course No."] = df["Course No."].astype("Int64")

for column in TABLE_COLUMNS[1:]:

    df[column] = df[column].astype("string")

# Initialize editor version
editor_version_key = (
    f"transcript_editor_version_{student_id}"
)

if editor_version_key not in st.session_state:

    st.session_state[editor_version_key] = 0

# ==========================================
# Initialize Transcript Draft
# ==========================================

draft_key = f"transcript_draft_{student_id}"

INPUT_COLUMNS = [
    "Course No.",
    "Course Name",
    "Grade"
]

if draft_key not in st.session_state:

    st.session_state[draft_key] = df[
        INPUT_COLUMNS
    ].copy()

    # Initialize one empty row for new students
    if st.session_state[draft_key].empty:

        st.session_state[draft_key] = pd.DataFrame(
            [{
                "Course No.": None,
                "Course Name": "",
                "Grade": ""
            }]
        )

# ==========================================
# Transcript Display Mode
# ==========================================

display_mode = st.segmented_control(
    label="显示模式",
    format_func=lambda value: {"Transcript Input": "成绩单录入", "Transcript Analysis": "成绩单分析"}[value],
    options=[
        "Transcript Input",
        "Transcript Analysis"
    ],
    default="Transcript Input",
    selection_mode="single",
    label_visibility="collapsed",
    key=f"transcript_mode_{student_id}"
) or "Transcript Input"



# ==========================================
# Transcript Input Mode
# ==========================================

if display_mode == "Transcript Input":
    # Load current draft
    input_df = st.session_state[draft_key].copy()

    # Normalize grid data types
    input_df["Course No."] = (
        input_df["Course No."].astype(object)
    )

    for column in ["Course Name", "Grade"]:

        input_df[column] = (
            input_df[column]
            .fillna("")
            .astype(str)
        )

    # ======================================
    # Grid Configuration
    # ======================================

    gb = GridOptionsBuilder.from_dataframe(
        input_df
    )

    gb.configure_default_column(
        editable=True,
        sortable=False,
        filter=False,
        resizable=True
    )

    gb.configure_column(
        "Course No.",
        editable=False,
        hide=True
    )

    gb.configure_column(
        "Course Name",
        headerName="课程名称",
        editable=True,
        flex=4,
        cellEditor="agTextCellEditor",
        cellDataType="text"
    )

    gb.configure_column(
        "Grade",
        headerName="成绩",
        editable=True,
        flex=1,
        cellEditor="agTextCellEditor",
        cellDataType="text"
    )

    # Enable multiple row selection
    gb.configure_grid_options(
        singleClickEdit=True,
        stopEditingWhenCellsLoseFocus=True,
        enterNavigatesVertically=True,
        enterNavigatesVerticallyAfterEdit=True,
        suppressMovableColumns=True
    )

    # ======================================
    # Create Editable Grid
    # ======================================

    grid_response = AgGrid(
        input_df,
        gridOptions=gb.build(),
        height=600,
        data_return_mode=DataReturnMode.AS_INPUT,
        update_on=["cellValueChanged"],
        allow_unsafe_jscode=False,
        key=(
            f"transcript_editor_{student_id}_"
            f"{st.session_state[editor_version_key]}"
        )
    )

    # Get edited course data
    edited_df = pd.DataFrame(
        grid_response["data"]
    ).reindex(
        columns=INPUT_COLUMNS
    )

    # Save current draft
    st.session_state[draft_key] = (
        edited_df.copy()
    )

    # ======================================
    # Grid Actions
    # ======================================

    count_col, add_col, space_col = st.columns(
        [1.2, 1.5, 6]
    )

    with count_col:

        rows_to_add = st.selectbox(
            "新增行数",
            options=[1, 5, 10, 20],
            label_visibility="collapsed",
            key=f"rows_to_add_{student_id}"
        )

    with add_col:

        if st.button(
            "新增行",
            icon=":material/add:",
            width="stretch"
        ):

            new_rows = pd.DataFrame(
                [
                    {
                        "Course No.": None,
                        "Course Name": "",
                        "Grade": ""
                    }
                    for _ in range(rows_to_add)
                ]
            )

            st.session_state[draft_key] = pd.concat(
                [edited_df, new_rows],
                ignore_index=True
            )

            st.session_state[editor_version_key] += 1

            st.rerun()

# ==========================================
# Transcript Analysis Mode
# ==========================================

else:

    # ==========================================
    # Course Matching
    # ==========================================

    st.subheader("课程匹配与分类")

    st.markdown("**课程匹配统计**")

    matching_summary = get_matching_summary(
        transcript
    )

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "课程总数",
        matching_summary["total"]
    )

    col2.metric(
        "已匹配",
        matching_summary["matched"]
    )

    col3.metric(
        "待人工确认",
        matching_summary["review_required"]
    )

    col4.metric(
        "未匹配",
        matching_summary["unmatched"]
    )

    st.progress(
        matching_summary["matching_progress"],
        text=(
            "匹配进度："
            f"{matching_summary['matching_progress']:.1%}"
        )
    )

    st.caption(
        f"关键词规则已匹配：{matching_summary.get('keyword_rule', 0)} | "
        f"关键词规则待确认："
        f"{matching_summary.get('keyword_rule_review_required', 0)} | "
        f"实践类规则已匹配：{matching_summary.get('practical_rule', 0)}"
    )

    st.divider()

    st.markdown("**课程分类统计**")

    classification_summary = get_classification_summary(
        transcript
    )

    class_col1, class_col2, class_col3, class_col4 = (
        st.columns(4)
    )

    class_col1.metric(
        "课程总数",
        classification_summary["total"]
    )

    class_col2.metric(
        "已分类",
        classification_summary["classified"]
    )

    class_col3.metric(
        "待人工确认",
        classification_summary["review_required"]
    )

    class_col4.metric(
        "待分类",
        classification_summary["pending"]
    )

    st.progress(
        classification_summary["classification_progress"],
        text=(
            "分类进度："
            f"{classification_summary['classification_progress']:.1%}"
        )
    )

    match_col, resolve_col, review_col, elective_col, _ = st.columns(
        [2.2, 1.2, 1.2, 1.3, 2.1],
        gap="small"
    )

    if match_col.button(
        "自动匹配与分类",
        type="primary",
        disabled=(
            not transcript.get("courses")
            or not knowledge_base_courses
        ),
        width="stretch",
        key=f"match_courses_{student_id}"
    ):

        try:

            with st.spinner("正在匹配并分类课程…"):

                matched_transcript = match_transcript_courses(
                    transcript=transcript,
                    knowledge_base_courses=knowledge_base_courses
                )

                classified_transcript = classify_transcript_courses(
                    transcript=matched_transcript,
                    knowledge_base_courses=knowledge_base_courses,
                    force_reclassify=False
                )

                final_matching = get_matching_summary(classified_transcript)
                final_classification = get_classification_summary(
                    classified_transcript
                )

                message = (
                    "课程自动匹配与分类完成。"
                    f"已匹配：{final_matching['matched']}/{final_matching['total']} 门；"
                    f"已分类：{final_classification['classified']}/{final_classification['total']} 门；"
                    f"实践类规则已匹配：{final_matching.get('practical_rule', 0)} 门。"
                )

            save_matching_result(
                student=student,
                original_transcript=transcript,
                updated_transcript=classified_transcript,
                message=message
            )

        except (ValueError, OSError) as error:

            st.error(f"课程自动匹配与分类失败：{error}")

    reopen_manual = st.session_state.pop(
        f"reopen_manual_matching_{student_id}", False
    )

    open_manual = resolve_col.button(
        "人工匹配",
        disabled=not transcript.get("courses"),
        width="stretch",
        key=f"resolve_matching_{student_id}"
    )

    if open_manual or reopen_manual:

        manual_matching_dialog(
            student=student,
            transcript=transcript
        )

    if elective_col.button(
        "分配公选课",
        icon=":material/category:",
        disabled=not transcript.get("courses"),
        width="stretch",
        key=f"assign_electives_{student_id}"
    ):

        assign_general_electives_dialog(
            student=student,
            transcript=transcript
        )

    reopen_classification = st.session_state.pop(
        f"reopen_classification_{student_id}",
        False
    )

    open_classification = review_col.button(
        "人工分类",
        width="stretch",
        disabled=not transcript.get("courses"),
        key=f"review_classification_{student_id}"
    )

    if open_classification or reopen_classification:

        classification_review_dialog(
            student=student,
            transcript=transcript
        )

    if not knowledge_base_courses:

        st.warning(
            "课程知识库为空。"
        )

    # ==========================================
    # Course Commonality Eligibility
    # ==========================================

    st.divider()

    render_statistical_eligibility(
        transcript=transcript,
        knowledge_base_courses=knowledge_base_courses
    )

    # ==========================================
    # Course Commonality Context
    # ==========================================

    st.divider()

    render_commonality_context(
        transcript=transcript,
        commonality_statistics=commonality_statistics,
        loading_error=commonality_loading_error
    )

    # ==========================================
    # Transcript Analysis Table
    # ==========================================

    st.divider()

    st.subheader("成绩单分析结果")

    display_df = df.copy()
    for column, formatter in {
        "Matching Status": get_matching_status_label,
        "Classification Status": get_classification_status_label,
        "Course Category": display_category,
        "Course Commonality": get_commonality_status_label,
        "Mind Map": lambda value: {"Available": "已生成"}.get(value, value)
    }.items():
        display_df[column] = display_df[column].map(
            lambda value: formatter(value) if pd.notna(value) else "—"
        )

    st.dataframe(
        display_df,
        column_config=TABLE_LABELS,
        hide_index=True,
        width="stretch",
        height=600
    )

    edited_df = df.copy()

    st.caption(
        f"课程总数：{len(df)}"
    )

        # ==========================================
    # Transcript Excel Export
    # ==========================================

    st.divider()

    st.subheader("成绩单导出")

    export_col, info_col = st.columns(
        [1.5, 6.5],
        gap="small"
    )

    with export_col:

        export_clicked = st.button(
            "导出 Excel",
            icon=":material/download:",
            type="primary",
            width="stretch",
            disabled=not bool(
                transcript.get("courses")
            ),
            key=f"export_excel_{student_id}"
        )

    with info_col:

        st.caption(
            "将课程分析表格保存至学生文件夹，"
            "并自动打开文件夹。"
        )

    if export_clicked:

        try:

            with st.spinner("正在生成 Excel 文件…"):

                export_result = save_transcript_excel(
                    student=student,
                    transcript=transcript,
                    knowledge_base_courses=knowledge_base_courses,
                    commonality_map=commonality_map,
                    major_family_map=major_family_map
                )

        except PermissionError:

            st.error(
                "Excel 文件保存失败。"
                "请检查文件是否正在被 Excel 打开，"
                "或当前文件夹是否具有写入权限。"
            )

        except Exception as error:

            st.error(
                f"Excel 导出失败：{error}"
            )

        else:

            st.success(
                f"Excel 导出成功："
                f"{export_result['filename']}"
            )

            try:

                open_student_folder(
                    export_result["folder_path"]
                )

            except Exception as error:

                st.warning(
                    "Excel 文件已成功保存，"
                    f"但无法自动打开文件夹：{error}"
                )

# ==========================================
# Transcript Actions
# ==========================================

message = st.session_state.pop(
    f"transcript_message_{student_id}",
    None
)

if message:

    st.success(message)

alias_warning = st.session_state.pop(
    f"transcript_alias_warning_{student_id}", None
)

if alias_warning:
    st.warning(alias_warning)

space_col, reset_col, save_col = st.columns(
    [6, 2, 2]
)

with reset_col:

    if st.button(
        "重置修改",
        icon=":material/restart_alt:",
        width="stretch",
        disabled=(display_mode != "Transcript Input")
    ):

        # Remove unsaved transcript draft
        st.session_state.pop(draft_key, None)

        # Refresh grid
        st.session_state[editor_version_key] += 1

        st.rerun()

with save_col:

    if st.button(
        "保存成绩单",
        icon=":material/save:",
        type="primary",
        width="stretch",
        disabled=(display_mode != "Transcript Input")
    ):

        try:

            # Convert pandas missing values to None
            clean_df = edited_df.astype(object).where(
                pd.notna(edited_df),
                None
            )

            edited_rows = clean_df.to_dict(
                orient="records"
            )

            # Merge edited data with original JSON
            updated_transcript = update_transcript_courses(
                transcript=transcript,
                edited_rows=edited_rows,
                student=student
            )

            # Save transcript JSON
            save_transcript_analysis(
                student=student,
                transcript=updated_transcript
            )

            # Clear draft after successful save
            st.session_state.pop(draft_key, None)

            # Reset editor after successful save
            st.session_state[editor_version_key] += 1

            st.session_state[
                f"transcript_message_{student_id}"
            ] = (
                "成绩单保存成功，共 "
                f"{updated_transcript['course_count']} 门课程。"
            )

            st.rerun()

        except (ValueError, OSError) as error:

            st.error(
                f"成绩单保存失败：{error}"
            )


# ==========================================
# Complete Transcript Analysis
# ==========================================

if (
    display_mode == "Transcript Analysis"
    and student["status"] == "analysing"
):

    st.divider()

    st.subheader("完成成绩单分析")

    st.caption("Complete Transcript Analysis")

    total_courses = len(
        transcript.get("courses", [])
    )

    matching_completed = (
        total_courses > 0
        and matching_summary["matched"] == total_courses
    )

    classification_completed = (
        total_courses > 0
        and classification_summary["classified"] == total_courses
    )

    # Check knowledge base references
    valid_course_ids = {
        course["course_id"]
        for course in knowledge_base_courses
    }

    references_valid = (
        total_courses > 0
        and all(
            course.get("course_id") in valid_course_ids
            for course in transcript["courses"]
        )
    )

    # Check saved transcript
    saved_transcript = load_transcript_analysis(
        student
    )

    transcript_saved = (
        saved_transcript is not None
        and saved_transcript == transcript
        and total_courses > 0
    )

    # Check unsaved input changes
    saved_input_df = df[INPUT_COLUMNS].copy()

    current_draft_df = st.session_state[
        draft_key
    ][INPUT_COLUMNS].copy()

    saved_input_df = (
        saved_input_df
        .fillna("")
        .astype(str)
        .reset_index(drop=True)
    )

    current_draft_df = (
        current_draft_df
        .fillna("")
        .astype(str)
        .reset_index(drop=True)
    )

    # Normalize course number representation
    for frame in [
        saved_input_df,
        current_draft_df
    ]:

        frame["Course No."] = (
            pd.to_numeric(
                frame["Course No."],
                errors="coerce"
            )
            .astype("Int64")
            .astype("string")
            .fillna("")
        )

    no_unsaved_changes = (
        saved_input_df.equals(
            current_draft_df
        )
    )

    # Determine completion readiness
    analysis_ready = all([
        transcript_saved,
        matching_completed,
        classification_completed,
        references_valid,
        no_unsaved_changes,
    ])

    with st.container(border=True):

        requirements = [
            (
                "成绩单已保存",
                transcript_saved
            ),
            (
                "课程匹配已完成",
                matching_completed
            ),
            (
                "课程分类已完成",
                classification_completed
            ),
            (
                "知识库课程引用有效",
                references_valid
            ),
            (
                "没有未保存的成绩单修改",
                no_unsaved_changes
            ),
        ]

        for label, completed in requirements:

            if completed:

                st.markdown(f"✅ {label}")

            else:

                st.markdown(f"❌ {label}")

        st.divider()

        if analysis_ready:

            st.success(
                "成绩单已满足进入专业辅导的条件。"
            )

        else:

            st.warning(
                "请完成上述分析任务后再进入辅导阶段。"
            )

        confirmed = st.checkbox(
            "我已确认成绩单分析结果，"
            "该学生可以开始专业辅导。",
            disabled=not analysis_ready,
            key=f"confirm_analysis_{student_id}"
        )

        if st.button(
            "完成分析并进入辅导",
            icon=":material/check_circle:",
            type="primary",
            width="stretch",
            disabled=(
                not analysis_ready
                or not confirmed
            ),
            key=f"complete_analysis_{student_id}"
        ):

            try:

                saved_student = complete_student_analysis(
                    students=st.session_state["students"],
                    student_id=student_id,
                    expected_transcript=transcript,
                )

            except (ValueError, OSError) as error:

                st.error(
                    f"状态转换失败：{error}"
                )

            else:

                # Update student preview if necessary
                preview = st.session_state.get(
                    "student_preview"
                )

                if (
                    isinstance(preview, dict)
                    and preview.get("student_id") == student_id
                ):

                    st.session_state["student_preview"] = (
                        saved_student.copy()
                    )

                # Preserve selected student
                st.session_state["selected_student_id"] = (
                    student_id
                )

                # Set success message for student detail
                st.session_state["student_detail_message"] = (
                    "成绩单分析已完成，"
                    "学生已进入辅导中状态。"
                )

                # Return to student detail
                st.switch_page(
                    "views/student_detail.py"
                )


# ==========================================
# Debug Output
# ==========================================

st.divider()

st.subheader("原始数据")

with st.expander(
    "查看成绩单原始数据",
    expanded=False
):

    if transcript is not None:

        st.json(transcript)

    else:

        st.info("暂无成绩单数据。")
