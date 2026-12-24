import json
from copy import deepcopy

import streamlit as st
import pandas as pd

from ui.components import render_page_header, render_metric_cards
from ui.labels import (
    get_course_status_label,
    get_primary_category_label,
    get_secondary_category_label,
    get_course_category_label,
)


def localize_category_text(value):
    if value is None or value == "":
        return "未分类"
    parts = str(value).split(" / ")
    if len(parts) == 2:
        return get_course_category_label({"primary": parts[0], "secondary": parts[1]})
    return get_secondary_category_label(get_primary_category_label(value))


from views.classification_rules_dialog import classification_rules_dialog

from repositories.course_repository import (
    load_all_courses, load_course, save_course, COURSE_LOCK
)

from models.course import (normalize_course_name, validate_course,
                           COURSE_CATEGORIES, COURSE_STATUSES)
from services.course_service import (
    get_course_by_id,
    get_course_statistics,
    filter_courses,
    add_course,
    delete_course,
    merge_generated_course
)

from repositories.statistics_repository import (
    load_commonality_statistics
)

from services.course_commonality_service import (
    update_commonality_statistics,
    get_commonality_summary
)

from views.major_family_management import (
    render_major_family_management,
    refresh_student_major_data
)

from views.matching_rule_management import (
    render_matching_rule_management
)

# ==========================================
# Initialize Knowledge Base
# ==========================================

if "knowledge_base_courses" not in st.session_state:

    try:

        with st.spinner("正在加载课程知识库..."):

            st.session_state[
                "knowledge_base_courses"
            ] = load_all_courses()

    except (ValueError, OSError) as error:

        st.error(f"知识库加载失败：{error}")

        st.stop()

if "course_table_version" not in st.session_state:

    st.session_state[
        "course_table_version"
    ] = 0

courses = st.session_state["knowledge_base_courses"]


# ==========================================
# Reset Course Selection
# ==========================================

def reset_course_selection():

    st.session_state["course_table_version"] += 1


# ==========================================
# Course Generation Dialog
# ==========================================

@st.dialog("课程知识生成", width="large")
def course_generation_dialog(course):
    course_id = course["course_id"]
    st.subheader(course["course_name"])
    st.caption(f"课程编号：{course_id}")
    if course["data_status"] != "pending":
        st.info("再次生成将覆盖课程知识内容，保留课程编号和别名。成功保存后，课程保持已完成状态。")
    with st.form(f"course_generation_form_{course_id}"):
        raw_json = st.text_area("课程 JSON", placeholder="请粘贴 GPT 生成的 JSON...", height=450, label_visibility="collapsed")
        left, right = st.columns(2)
        with left:
            cancelled = st.form_submit_button("取消", width="stretch")
        with right:
            submitted = st.form_submit_button("导入课程", type="primary", width="stretch")
    if cancelled:
        st.rerun()
    if not submitted:
        return
    try:
        candidate = merge_generated_course(course=course, raw_json=raw_json)
        validate_edited_course(candidate, course)
        with COURSE_LOCK:
            if load_course(course_id) != course:
                raise ValueError("课程文件已发生变化，请取消并刷新后再导入。")
            saved = save_course(candidate)
        course.clear()
        course.update(saved)
        reset_course_selection()
        st.session_state["knowledge_base_message"] = f"课程知识已完成：{saved['course_name']} ({course_id})"
        st.rerun()
    except (ValueError, OSError, TypeError, KeyError) as error:
        st.error(f"导入失败：{error}")


# ==========================================
# Render Course Details
# ==========================================

def render_mind_map(course: dict):
    mind_map = course.get("mind_map") or []
    if not mind_map:
        st.write("-")
        return

    def english_suffix(value):
        return f" :gray[({value})]" if value else ""

    st.markdown(
        f"### {course.get('course_name') or ''}"
        + english_suffix(course.get("course_name_en"))
    )
    for index, branch in enumerate(mind_map, start=1):
        with st.container(border=True):
            st.markdown(
                f"**{index}. {branch.get('topic') or ''}**"
                + english_suffix(branch.get("topic_en"))
            )
            children = branch.get("children") or []
            for child_index, child in enumerate(children):
                connector = "└──" if child_index == len(children) - 1 else "├──"
                st.markdown(
                    f":gray[{connector}] **{child.get('name') or ''}**"
                    + english_suffix(child.get("name_en"))
                )


def render_course_details(course):
    st.markdown("**基本信息**")
    st.write("课程名称：", course["course_name"])
    st.write("英文名称：", course.get("course_name_en") or "—")
    st.write("原始专业：", (course.get("legacy_reference") or {}).get("major") or "—")
    st.write("关联专业：", "; ".join(course.get("course_tags", [])) or "—")
    st.write("知识领域：", "; ".join(course.get("knowledge_domains", [])) or "—")
    st.divider()
    st.markdown("**默认课程分类**")
    category = course.get("course_category") or {}
    left, right = st.columns(2)
    with left:
        st.write("一级分类：", get_primary_category_label(category.get("primary")))
    with right:
        st.write("二级分类：", get_secondary_category_label(category.get("secondary")))
    st.markdown("**各专业课程分类**")
    major_categories = course.get("major_categories") or {}
    if major_categories:
        st.dataframe(pd.DataFrame([
            {"Major": major, "Primary Category": get_primary_category_label(category.get("primary")),
             "Secondary Category": get_secondary_category_label(category.get("secondary"))}
            for major, category in major_categories.items()
        ]), hide_index=True, width="stretch", column_config={"Major": "专业", "Primary Category": "一级分类", "Secondary Category": "二级分类"})
    else:
        st.caption("暂无专业独立分类。")
    st.divider()
    st.markdown("**课程简介**")
    st.write(course.get("course_introduction") or "—")
    st.divider()
    st.markdown("**知识导图**")
    render_mind_map(course)

# ==========================================
# Edit Major Categories
# ==========================================

def edit_major_categories(course: dict):

    st.markdown("**各专业课程分类**")

    course_id = course["course_id"]

    existing_categories = (
        course.get("major_categories") or {}
    )

    majors = list(dict.fromkeys([
        *course.get("course_tags", []),
        *existing_categories.keys()
    ]))

    if not majors:
        st.caption("暂无关联专业。")
        return {}

    primary_options = [
        None,
        *COURSE_CATEGORIES.keys()
    ]

    secondary_options = [
        None,
        *dict.fromkeys(
            item
            for items in COURSE_CATEGORIES.values()
            for item in items
        )
    ]

    updated_categories = {}

    for index, major in enumerate(majors):

        category = existing_categories.get(
            major, {}
        )

        current_primary = category.get("primary")
        current_secondary = category.get("secondary")

        with st.container(border=True):

            st.markdown(f"**{major}**")

            left, right = st.columns(2)

            with left:

                primary = st.selectbox(
                    "一级分类",
                    options=primary_options,
                    index=primary_options.index(
                        current_primary
                    ),
                    format_func=get_primary_category_label,
                    key=f"major_primary_{course_id}_{index}"
                )

            with right:

                secondary = st.selectbox(
                    "二级分类",
                    options=secondary_options,
                    index=secondary_options.index(
                        current_secondary
                    ),
                    format_func=get_secondary_category_label,
                    key=f"major_secondary_{course_id}_{index}"
                )

            if primary is not None or secondary is not None:

                updated_categories[major] = {
                    "primary": primary,
                    "secondary": secondary
                }

    return updated_categories

# ==========================================
# Edit Course Dialog
# ==========================================

@st.dialog("课程详情", width="large")
def edit_course_dialog(course):
    course_id = course["course_id"]
    st.caption(f"课程编号：{course_id} | Schema 版本：{course['schema_version']}")
    st.write("数据状态：", get_course_status_label(course["data_status"]))
    mode = st.radio("编辑模式", ["Form", "Raw JSON"], horizontal=True,
                    format_func=lambda value: {"Form": "表单", "Raw JSON": "原始 JSON"}[value],
                    key=f"edit_mode_{course_id}")
    st.caption("切换模式前请保存，未保存的内容可能丢失。")

    def lines(values):
        return "\n".join(values)

    def parse_lines(value):
        return list(dict.fromkeys(x.strip() for x in value.splitlines() if x.strip()))

    with st.form(f"edit_course_form_{course_id}_{mode}"):
        if mode == "Form":
            details, basic = st.tabs(["课程详情", "基本信息"])
            with details:
                render_course_details(course)
            with basic:
                name = st.text_input("课程名称", course["course_name"])
                name_en = st.text_input("英文课程名称", course["course_name_en"] or "")
                legacy = course["legacy_reference"]
                major = st.text_input("原始专业", legacy.get("major") or "")
                legacy_category = st.text_input("原始分类", legacy.get("category") or "")
                category = course["course_category"]
                # Independent selectors; validate the combination on save.
                primary_options = [None, *COURSE_CATEGORIES]
                secondary_options = [None, *dict.fromkeys(
                    item for items in COURSE_CATEGORIES.values() for item in items)]
                left, right = st.columns(2)
                with left:
                    primary = st.selectbox("一级分类", primary_options,
                        index=primary_options.index(category["primary"]),
                        format_func=get_primary_category_label)
                with right:
                    secondary = st.selectbox("二级分类", secondary_options,
                        index=secondary_options.index(category["secondary"]),
                        format_func=get_secondary_category_label)
                tags = st.text_area("关联专业", lines(course["course_tags"]))
                st.divider()
                major_categories = edit_major_categories(course)
                st.divider()
                domains = st.text_area("知识领域", lines(course["knowledge_domains"]))
                aliases = st.text_area("课程别名", lines(course["aliases"]))
                st.caption("每行输入一个别名。保存后，唯一别名候选可自动匹配；跨课程冲突仍需人工确认。")
        else:
            raw = st.text_area("完整课程 JSON",
                json.dumps(course, ensure_ascii=False, indent=4), height=520)
        st.caption("课程编号、Schema 版本和数据状态不可手动修改。")
        left, right = st.columns(2)
        with left:
            submitted = st.form_submit_button("保存修改", type="primary", width="stretch")
        with right:
            cancelled = st.form_submit_button("取消", width="stretch")

    if cancelled:
        st.rerun()
    if not submitted:
        return

    try:
        if mode == "Raw JSON":
            candidate = json.loads(raw)
            if isinstance(candidate, dict) and "verified_aliases" in candidate:
                raise ValueError("课程 JSON 不再支持已验证别名字段，请仅使用 aliases。")
        else:
            candidate = deepcopy(course)
            candidate.update({
                "course_name": name.strip(),
                "course_name_en": name_en.strip() or None,
                "course_category": {**category, "primary": primary, "secondary": secondary},
                "course_tags": parse_lines(tags),
                "major_categories": {
                    major: category
                    for major, category in major_categories.items()
                    if major in parse_lines(tags)
                },
                "knowledge_domains": parse_lines(domains),
                "aliases": parse_lines(aliases),
                "legacy_reference": {**legacy, "major": major.strip() or None,
                                     "category": legacy_category.strip() or None},
            })
        if not isinstance(candidate, dict):
            raise ValueError("课程 JSON 必须为对象。")
        if candidate.get("data_status") != course["data_status"]:
            raise ValueError("数据状态不可手动修改。")
        validate_edited_course(candidate, course)
        # Reject stale edits before writing (not a cross-process transaction).
        with COURSE_LOCK:
            if load_course(course_id) != course:
                raise ValueError("课程文件已发生变化，请取消并刷新后再编辑。")
            saved = save_course(candidate)
        course.clear()
        course.update(saved)
        reset_course_selection()
        st.session_state["knowledge_base_message"] = f"课程已更新：{saved['course_name']} ({course_id})"
        st.rerun()
    except (ValueError, OSError, TypeError, KeyError) as error:
        st.error(f"更新失败：{error}")


def validate_edited_course(candidate, original):
    if not isinstance(candidate, dict):
        raise ValueError("课程 JSON 必须为对象。")
    for key in ("course_id", "schema_version"):
        if candidate.get(key) != original[key]:
            raise ValueError(f"{key} 不可修改。")
    validate_course(candidate)
    category = candidate["course_category"]
    if category["secondary"] is not None and category["secondary"] not in COURSE_CATEGORIES.get(category["primary"], []):
        raise ValueError("二级分类不属于所选一级分类。")
    for key in ("major", "category"):
        value = candidate["legacy_reference"].get(key)
        if value is not None and not isinstance(value, str):
            raise ValueError(f"legacy_reference.{key} 必须为字符串或 null。")
    def require_text(item, key):
        if not isinstance(item.get(key), str) or not item[key].strip():
            raise ValueError(f"知识导图的 {key} 不可为空。")
    for branch in candidate["mind_map"]:
        if not isinstance(branch, dict) or not isinstance(branch.get("children"), list):
            raise ValueError("知识导图每个分支必须包含 children 数组。")
        for key in ("topic", "topic_en"):
            require_text(branch, key)
        for child in branch["children"]:
            if not isinstance(child, dict):
                raise ValueError("知识导图子节点必须为对象。")
            for key in ("name", "name_en"):
                require_text(child, key)
    json.dumps(candidate, allow_nan=False)


# ==========================================
# Delete Course Dialog
# ==========================================

@st.dialog("删除课程")
def delete_course_dialog(course):

    course_id = course["course_id"]

    st.warning(
        f"确定删除课程 "
        f"'{course['course_name']}'?"
    )

    st.write(
        f"课程编号：{course_id}"
    )

    st.caption(
        "课程将移至 deleted 回收目录，原始 JSON 文件将保留。"
    )

    confirmed = st.checkbox(
        "我确认删除该课程。",
        key=f"confirm_delete_{course_id}"
    )

    delete_col, cancel_col = st.columns(2)

    with delete_col:

        if st.button(
            "确认删除",
            type="primary",
            disabled=not confirmed,
            width="stretch",
            key=f"delete_confirm_{course_id}"
        ):

            try:

                delete_course(
                    courses=st.session_state[
                        "knowledge_base_courses"
                    ],
                    course_id=course_id
                )

                # Reset course table selection
                reset_course_selection()

                st.session_state[
                    "knowledge_base_message"
                ] = (
                    f"课程已删除："
                    f"{course['course_name']}"
                )

                st.rerun()

            except (ValueError, OSError) as error:

                st.error(
                    f"删除失败：{error}"
                )

    with cancel_col:

        if st.button(
            "取消",
            width="stretch",
            key=f"cancel_delete_{course_id}"
        ):

            st.rerun()

# ==========================================
# Course Commonality Statistics Dialog
# ==========================================

@st.dialog(
    "课程共性统计",
    width="large"
)
def commonality_statistics_dialog(
    statistics: dict,
    courses: list
):

    st.caption(
        f"最近更新：{statistics['generated_at']}"
    )

    major_statistics = statistics[
        "major_statistics"
    ]

    if not major_statistics:

        st.info(
            "暂无符合条件的学生样本。"
        )

        if st.button(
            "关闭",
            key="close_empty_commonality_dialog"
        ):
            st.rerun()

        return

    # --------------------------------------
    # Select Major
    # --------------------------------------

    selected_major = st.selectbox(
        "选择专业",
        options=sorted(major_statistics.keys()),
        key="commonality_selected_major"
    )

    major_data = major_statistics[
        selected_major
    ]

    sample_size = major_data[
        "sample_size"
    ]

    course_statistics = major_data[
        "courses"
    ]

    # --------------------------------------
    # Major Statistics Overview
    # --------------------------------------

    col1, col2 = st.columns(2)

    with col1:

        st.metric(
            "有效样本",
            sample_size
        )

    with col2:

        st.metric(
            "涉及课程",
            len(course_statistics)
        )

    # --------------------------------------
    # Sample Size Assessment
    # --------------------------------------

    if sample_size < 10:

        st.warning(
            "样本量不足，请谨慎解读统计结果。"
        )

    elif sample_size < 30:

        st.caption(
            "初步统计参考。"
        )

    elif sample_size < 100:

        st.caption(
            "样本量具有一定参考价值。"
        )

    else:

        st.caption(
            "历史样本相对丰富。"
        )

    st.divider()

    # --------------------------------------
    # Build Course Name Index
    # --------------------------------------

    course_index = {
        course["course_id"]: course
        for course in courses
    }

    # --------------------------------------
    # Build Statistics Table
    # --------------------------------------

    rows = []

    for course_id, course_data in (
        course_statistics.items()
    ):

        course = course_index.get(
            course_id
        )

        rows.append({

            "Course ID": course_id,

            "Course Name": (
                course["course_name"]
                if course is not None
                else "[课程引用缺失]"
            ),

            "Student Count": course_data[
                "student_count"
            ],

            "Sample Size": sample_size,

            "Commonality": course_data[
                "commonality"
            ]
        })

    df = pd.DataFrame(
        rows,
        columns=[
            "Course ID",
            "Course Name",
            "Student Count",
            "Sample Size",
            "Commonality"
        ]
    )

    # --------------------------------------
    # Sort Statistics
    # --------------------------------------

    df = df.sort_values(
        by=[
            "Commonality",
            "Course Name"
        ],
        ascending=[
            False,
            True
        ]
    ).reset_index(drop=True)

    # --------------------------------------
    # Search Courses
    # --------------------------------------

    search_text = st.text_input(
        "搜索课程",
        placeholder="搜索课程名称或编号...",
        key="commonality_course_search"
    ).strip()

    if search_text:

        df = df[
            df["Course Name"].str.contains(
                search_text,
                case=False,
                regex=False
            )
            |
            df["Course ID"].str.contains(
                search_text,
                case=False,
                regex=False
            )
        ]

    st.caption(
        f"当前显示 {len(df)} / {len(course_statistics)} 门课程"
    )

    # --------------------------------------
    # Display Statistics Table
    # --------------------------------------

    st.dataframe(
        df,
        hide_index=True,
        width="stretch",
        height=450,
        column_config={

            "Course ID":
                st.column_config.TextColumn(
                    "课程编号", width="small"
                ),

            "Course Name":
                st.column_config.TextColumn(
                    "课程名称", width="medium"
                ),

            "Student Count": "修读人数",
            "Sample Size": "样本量",
            "Commonality":
                st.column_config.ProgressColumn(
                    "课程共性",
                    min_value=0.0,
                    max_value=1.0,
                    format="percent"
                )
        }
    )

    st.caption(
        "课程共性表示所选专业有效学生样本中修读该课程的比例，不代表 APS 考试抽题概率。"
    )

    st.divider()

    if st.button(
        "关闭",
        width="stretch",
        key="close_commonality_dialog"
    ):

        st.rerun()

# ==========================================
# Render Course Commonality Statistics
# ==========================================

def render_commonality_statistics(
    courses: list
):

    st.subheader(
        "课程共性统计"
    )

    # --------------------------------------
    # Load Saved Statistics
    # --------------------------------------

    statistics = None

    loading_error = None

    try:

        statistics = load_commonality_statistics()

    except (ValueError, OSError) as error:

        loading_error = str(error)

        st.error(
            f"统计加载失败：{error}"
        )

    summary = get_commonality_summary(
        statistics
    )

    # --------------------------------------
    # Display Action Message
    # --------------------------------------

    message = st.session_state.pop(
        "commonality_statistics_message",
        None
    )

    if message:

        st.success(message)

    # --------------------------------------
    # Statistics Overview
    # --------------------------------------

    col1, col2, col3, col4 = st.columns(4)

    with col1:

        st.metric(
            "学生总数",
            summary["total_students"]
            if statistics is not None
            else "—"
        )

    with col2:

        st.metric(
            "有效样本",
            summary["valid_students"]
            if statistics is not None
            else "—"
        )

    with col3:

        st.metric(
            "覆盖专业",
            summary["major_count"]
            if statistics is not None
            else "—"
        )

    with col4:

        st.metric(
            "涉及课程",
            summary["course_count"]
            if statistics is not None
            else "—"
        )

    # --------------------------------------
    # Valid Sample Ratio
    # --------------------------------------

    if statistics is not None:

        valid_ratio = summary[
            "valid_student_ratio"
        ]

        if valid_ratio is not None:

            st.progress(
                float(valid_ratio),
                text=(
                    f"有效样本比例："
                    f"{valid_ratio:.1%}"
                )
            )

        st.caption(
            f"未纳入统计的学生："
            f"{summary['excluded_students']}"
        )

    # --------------------------------------
    # Statistics Status
    # --------------------------------------

    if loading_error is not None:

        st.warning(
            "统计状态：加载失败"
        )

    elif statistics is None:

        st.info(
            "统计状态：尚未生成"
        )

    elif summary["valid_students"] == 0:

        st.warning(
            "统计状态：暂无有效样本"
        )

    else:

        st.write(
            "统计状态：可用"
        )

    st.caption(
        f"最近更新："
        f"{summary['generated_at'] or '—'}"
    )

    st.caption(
        "统计仅手动更新，打开页面不会扫描学生数据库。"
    )

    # --------------------------------------
    # Statistics Actions
    # --------------------------------------

    update_col, view_col, _ = st.columns(
        [1, 1, 6],
        gap="small"
    )

    with update_col:

        if st.button(
            "更新统计",
            icon=":material/refresh:",
            type="primary",
            width="stretch",
            key="update_commonality_statistics"
        ):

            try:

                with st.spinner(
                    "正在扫描学生成绩单并计算课程共性..."
                ):

                    updated_statistics = (
                        update_commonality_statistics()
                    )

                st.session_state[
                    "commonality_statistics_message"
                ] = (
                    "统计更新成功。"
                    f"有效样本："
                    f"{updated_statistics['valid_students']} "
                    f"/ "
                    f"{updated_statistics['total_students']}."
                )

                st.rerun()

            except (
                ValueError,
                OSError,
                TypeError,
                KeyError
            ) as error:

                st.error(
                    f"统计更新失败：{error}"
                )

    with view_col:

        if st.button(
            "查看统计",
            icon=":material/bar_chart:",
            width="stretch",
            disabled=statistics is None,
            key="view_commonality_statistics"
        ):

            commonality_statistics_dialog(
                statistics=statistics,
                courses=courses
            )

# ==========================================
# Page Header
# ==========================================

title_col, rules_col, refresh_col = st.columns([6, 3, 2], vertical_alignment="center")

with title_col:

    render_page_header("课程知识库管理", "Course Knowledge Base Management")

with rules_col:
    if st.button("课程分类规则", width="stretch", key="open_classification_rules"):
        classification_rules_dialog()

with refresh_col:

    if st.button(
        "刷新",
        icon=":material/refresh:",
        width="stretch",
        key="refresh_knowledge_base"
    ):

        try:

            with st.spinner("正在刷新知识库..."):

                refreshed_courses = load_all_courses()

                st.session_state[
                    "knowledge_base_courses"
                ] = refreshed_courses

            reset_course_selection()

            refresh_student_major_data()

            st.rerun()

        except (ValueError, OSError) as error:

            st.error(f"刷新失败：{error}")


# Display action message
message = st.session_state.pop(
    "knowledge_base_message",
    None
)

if message:

    st.success(message)

st.divider()

# ==========================================
# Knowledge Base Statistics
# ==========================================

statistics = get_course_statistics(courses)

render_metric_cards([
    {"label": "课程总数", "value": statistics["total_courses"]},
    {"label": "别名总数", "value": statistics["total_aliases"]},
    {"label": "待生成课程", "value": statistics["pending_courses"]},
    {"label": "已完成课程", "value": statistics["completed_courses"]},
])

st.divider()


# ==========================================
# Functional Tabs
# ==========================================

active_tab = st.segmented_control(
    "知识库导航",
    options=["Overview", "Course Management", "Major Family Management", "Matching Rules"],
    format_func=lambda value: {"Overview": "知识库概览", "Course Management": "课程管理", "Major Family Management": "专业大类管理", "Matching Rules": "匹配规则"}[value],
    default="Overview",
    key="knowledge_base_active_tab",
    selection_mode="single",
    label_visibility="collapsed"
) or "Overview"

# ==========================================
# Tab 1: Knowledge Base Overview
# ==========================================

if active_tab == "Overview":

    st.subheader("知识库建设进度")

    total_courses = statistics["total_courses"]

    completed_courses = statistics["completed_courses"]

    with st.container(border=True, key="knowledge_base_progress"):

        st.markdown("**完成进度**")

        st.progress(
            float(statistics["completion_progress"]),
            text=f"{completed_courses} / {total_courses}"
        )

    st.divider()

    left_col, right_col = st.columns(2)

    with left_col:

        with st.container(border=True):

            st.markdown("**课程状态分布**")

            status_df = pd.DataFrame(
                [
                    {
                        "状态": get_course_status_label(status),
                        "数量": count
                    }
                    for status, count
                    in statistics["status_counts"].items()
                ]
            )

            st.bar_chart(
                status_df,
                x="状态",
                y="数量",
                horizontal=True
            )

    with right_col:

        with st.container(border=True):

            st.markdown("**课程分类分布**")

            category_df = pd.DataFrame(
                [
                    {
                        "分类": localize_category_text(category),
                        "数量": count
                    }
                    for category, count
                    in statistics["category_distribution"].items()
                ]
            )

            if not category_df.empty:

                st.bar_chart(
                    category_df,
                    x="分类",
                    y="数量",
                    horizontal=True
                )

            else:

                st.info("暂无课程分类数据。")

    st.divider()

    st.subheader("别名统计")

    alias_col1, alias_col2, alias_col3 = st.columns(3)

    total_aliases = statistics["total_aliases"]
    courses_with_aliases = sum(
        any(
            normalize_course_name(alias)
            and normalize_course_name(alias) != normalize_course_name(course["course_name"])
            for alias in course.get("aliases", [])
        )
        for course in courses
    )

    with alias_col1:
        st.metric("别名总数", total_aliases)

    with alias_col2:
        st.metric("含别名课程", courses_with_aliases)

    with alias_col3:
        st.metric("无别名课程", len(courses) - courses_with_aliases)

    # ======================================
    # Course Commonality Statistics
    # ======================================

    st.divider()

    render_commonality_statistics(
        courses=courses
    )

# ==========================================
# Tab 2: Course Management
# ==========================================

elif active_tab == "Course Management":

    st.subheader("标准课程管理")

    # ======================================
    # Add New Course
    # ======================================

    with st.expander(
        "新增课程",
        icon=":material/add_circle:",
        expanded=False
    ):

        with st.form(
            "add_course_form",
            clear_on_submit=True
        ):

            new_course_name = st.text_input(
                "课程名称",
                placeholder="请输入标准课程名称"
            )

            submitted = st.form_submit_button(
                "创建课程",
                icon=":material/add:",
                type="primary"
            )

            if submitted:

                try:

                    new_course = add_course(
                        courses=courses,
                        course_name=new_course_name
                    )

                    st.session_state[
                        "knowledge_base_message"
                    ] = (
                        f"课程已创建："
                        f"{new_course['course_name']} "
                        f"({new_course['course_id']})"
                    )

                    reset_course_selection()

                    st.rerun()

                except (ValueError, OSError) as error:

                    st.error(
                        f"课程创建失败：{error}"
                    )

    st.divider()

    # ======================================
    # Search and Filter
    # ======================================

    search_col, filter_col = st.columns([7, 3])

    with search_col:

        search_text = st.text_input(
            "搜索课程",
            placeholder="搜索课程名称或别名...",
            label_visibility="collapsed",
            key="knowledge_base_course_search",
            on_change=reset_course_selection
        )

    with filter_col:

        status_filter = st.selectbox(
            "数据状态",
            options=["All", *COURSE_STATUSES],
            format_func=lambda value: "全部" if value == "All" else get_course_status_label(value),
            label_visibility="collapsed",
            key="knowledge_base_status_filter",
            on_change=reset_course_selection
        )

    filtered_courses = filter_courses(
        courses=courses,
        search_text=search_text,
        status=(
            None
            if status_filter == "All"
            else status_filter
        )
    )

    st.caption(
        f"当前显示 {len(filtered_courses)} / {len(courses)} 门课程"
    )

    # ======================================
    # Course List
    # ======================================

    table_columns = [
        "Course ID", "Course Name", "Course Name EN", "Major",
        "Course Category", "Tags", "Knowledge Domains", "Content",
        "Mind Map", "Data Status", "Aliases"
    ]

    def format_mind_map(mind_map):
        if not mind_map:
            return "-"
        branches = []
        for branch in mind_map or []:
            if not isinstance(branch, dict):
                branches.append(str(branch))
                continue
            topic = " / ".join(filter(None, [
                branch.get("topic"), branch.get("topic_en")
            ]))
            children = []
            for child in branch.get("children", []):
                if isinstance(child, dict):
                    children.append(" / ".join(filter(None, [
                        child.get("name"), child.get("name_en")
                    ])))
                else:
                    children.append(str(child))
            branches.append(f"{topic}: {', '.join(children)}" if children else topic)
        return " | ".join(branches)

    def format_aliases(course):
        aliases = []
        seen = {normalize_course_name(course["course_name"])}
        for alias in course.get("aliases", []):
            normalized = normalize_course_name(alias)
            if normalized and normalized not in seen:
                aliases.append(alias)
                seen.add(normalized)
        return "; ".join(aliases)

    course_rows = []
    for course in filtered_courses:
        category = course.get("course_category") or {}
        course_rows.append({
            "Course ID": course["course_id"],
            "Course Name": course["course_name"],
            "Course Name EN": course.get("course_name_en") or "",
            "Major": (course.get("legacy_reference") or {}).get("major") or "",
            "Course Category": " / ".join(filter(None, [
                category.get("primary"), category.get("secondary")
            ])),
            "Tags": "; ".join(course.get("course_tags", [])),
            "Knowledge Domains": "; ".join(course.get("knowledge_domains", [])),
            "Content": course.get("course_introduction") or "",
            "Mind Map": format_mind_map(course.get("mind_map", [])),
            "Data Status": course["data_status"],
            "Aliases": format_aliases(course)
        })

    course_df = pd.DataFrame(course_rows, columns=table_columns)
    display_df = course_df.copy()
    display_df["Data Status"] = display_df["Data Status"].map(get_course_status_label)
    display_df["Course Category"] = display_df["Course Category"].map(localize_category_text)

    # ======================================
    # Selectable Course Table and Actions
    # ======================================

    table_col, actions_col = st.columns([7, 3])

    with table_col:

        table_event = st.dataframe(
            display_df,
            hide_index=True,
            width="stretch",
            height=500,

            key=(
                "knowledge_base_course_table_"
                + str(
                    st.session_state[
                        "course_table_version"
                    ]
                )
            ),

            on_select="rerun",

            selection_mode="single-row",

            column_config={
                "Course ID": st.column_config.TextColumn("课程编号", width="small"),
                "Course Name": st.column_config.TextColumn("课程名称", width="medium"),
                "Content": st.column_config.TextColumn("课程简介", width="large"),
                "Mind Map": st.column_config.TextColumn("知识导图", width="large"),
                "Aliases": st.column_config.TextColumn("别名", width="large"),
                "Course Name EN": "英文课程名称",
                "Major": "原始专业",
                "Course Category": "课程分类",
                "Tags": "关联专业",
                "Knowledge Domains": "知识领域",
                "Data Status": "数据状态"
            }
        )

    selected_course = None
    selected_rows = table_event.selection.rows

    if selected_rows:
        selected_index = selected_rows[0]

        if 0 <= selected_index < len(course_df):
            selected_course_id = course_df.iloc[selected_index]["Course ID"]
            selected_course = get_course_by_id(courses, selected_course_id)

    with actions_col:
        with st.container(border=True, key="knowledge_base_actions"):
            st.subheader("课程操作")

            if selected_course is None:
                st.info("请从表格中选择一门课程。")

            else:
                st.write(selected_course["course_name"])
                st.caption(f"课程编号：{selected_course['course_id']}")
                st.write(f"状态：{get_course_status_label(selected_course['data_status'])}")
                st.write("别名：", format_aliases(selected_course) or "—")

            st.divider()

            if st.button(
                "课程知识生成",
                icon=":material/auto_awesome:",
                width="stretch",
                type="primary",
                disabled=(selected_course is None or selected_course["data_status"] != "pending"),
                key="generate_selected_course"
            ):
                course_generation_dialog(selected_course)

            if st.button(
                "再次生成",
                icon=":material/refresh:",
                width="stretch",
                disabled=(selected_course is None or selected_course["data_status"] != "completed"),
                key="regenerate_selected_course"
            ):
                course_generation_dialog(selected_course)

            if st.button(
                "课程详情",
                icon=":material/edit:",
                width="stretch",
                disabled=selected_course is None,
                key="edit_selected_course"
            ):
                edit_course_dialog(selected_course)

            if st.button(
                "删除课程",
                icon=":material/delete:",
                width="stretch",
                disabled=selected_course is None,
                key="delete_selected_course"
            ):
                delete_course_dialog(selected_course)

# ==========================================
# Tab 3: Major Family Management
# ==========================================

elif active_tab == "Major Family Management":

    render_major_family_management()

# ==========================================
# Tab 4: Matching Rules
# ==========================================

elif active_tab == "Matching Rules":

    render_matching_rule_management()

# ==========================================
# Debug Output
# ==========================================

st.divider()

st.subheader("课程原始数据（JSON）")

with st.expander(
    "查看课程知识库原始数据",
    expanded=False
):

    if courses:

        course_options = {
            course["course_id"]:
                course["course_name"]
            for course in courses
        }

        selected_course_id = st.selectbox(
            "选择课程",
            options=list(course_options.keys()),
            format_func=lambda course_id: (
                f"{course_id} | "
                f"{course_options[course_id]}"
            ),
            key="knowledge_base_debug_course"
        )

        selected_course = get_course_by_id(
            courses,
            selected_course_id
        )

        if selected_course is not None:

            st.json(selected_course)

    else:

        st.info("暂无课程 JSON 数据。")

