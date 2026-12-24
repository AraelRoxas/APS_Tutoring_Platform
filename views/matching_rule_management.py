
from copy import deepcopy

import pandas as pd
import streamlit as st

from ui.components import render_metric_cards
from ui.labels import (
    get_rule_match_type_label, get_boolean_label,
    get_matching_status_label, get_matching_method_label,
    get_impact_category_label, get_search_mode_label,
)

from repositories.course_repository import (
    load_all_courses
)

from services.special_course_service import (
    get_excluded_course_ids
)

from services.course_matching_rule_management_service import (
    get_matching_rule_config,
    get_matching_rule_by_id,
    get_matching_rule_table,
    normalize_keywords,
    add_rule_keywords,
    update_matching_rule,
    create_matching_rule,
    delete_matching_rule,
    get_matching_rule_warnings,
    save_matching_rule_config
)

from services.course_matching_analysis_service import (
    SEARCH_STATUSES,
    SEARCH_METHODS,
    IMPACT_CATEGORIES,
    load_historical_course_corpus,
    evaluate_historical_course_corpus,
    search_historical_courses,
    get_historical_course_table,
    compare_evaluated_corpora,
    get_impact_courses,
    get_impact_course_table
)


# ==========================================
# Session State Keys
# ==========================================

PREFIX = "matching_rule_management"

ORIGINAL_CONFIG = f"{PREFIX}_original_config"

DRAFT_CONFIG = f"{PREFIX}_draft_config"

KNOWLEDGE_BASE = f"{PREFIX}_knowledge_base"

CORPUS = f"{PREFIX}_corpus"

BASELINE = f"{PREFIX}_baseline"

IMPACT = f"{PREFIX}_impact"

ACTIVE_TAB = f"{PREFIX}_active_tab"

EDITOR_VERSION = f"{PREFIX}_editor_version"

MESSAGE = f"{PREFIX}_message"


MATCH_TYPES = [
    "contains",
    "exact",
    "prefix",
    "suffix"
]


# ==========================================
# Session State Management
# ==========================================



TABLE_LABELS = {
    "Rule ID": "规则编号", "Rule Name": "规则名称", "Target Course": "目标课程",
    "Target Course Name": "目标课程", "Priority": "优先级", "Match Type": "匹配类型",
    "Enabled": "启用状态", "Auto Match": "自动匹配", "Keywords": "匹配关键词",
    "Keyword Count": "关键词数量", "Exclusion Keywords": "排除关键词",
    "Exclude Keywords": "排除关键词", "Exclusion Count": "排除关键词数量",
    "Course Name": "课程名称", "Original Course Name": "原始课程名称",
    "Frequency": "出现次数", "Student Count": "学生人数", "Matching Status": "匹配状态",
    "Matching Method": "匹配方式", "Matched Rules": "命中规则", "Candidates": "候选课程",
    "Warnings": "警告", "Metric": "指标", "Before": "修改前", "After": "修改后",
    "Change": "变化", "Impact Category": "影响类别", "Records": "记录数",
    "Unique Names": "不同课程名称数", "Keyword": "关键词",
    "Before Status": "修改前状态", "After Status": "修改后状态",
    "Before Method": "修改前方式", "After Method": "修改后方式",
    "Before Target": "修改前目标", "After Target": "修改后目标",
    "Impact Categories": "影响类别", "Course ID": "课程编号",
    "Student ID": "学生编号", "Error": "错误信息",
}

METRIC_LABELS = {
    "matched_records": "已匹配记录数", "review_required_records": "待人工确认记录数",
    "unmatched_records": "未匹配记录数", "covered_records": "已覆盖记录数",
    "conflict_records": "冲突记录数", "matched_unique": "已匹配课程名称数",
    "covered_unique": "已覆盖课程名称数", "unmatched_unique": "未匹配课程名称数",
}


def localize_display_table(rows):
    df = pd.DataFrame(rows).copy()
    mappings = {
        "Match Type": get_rule_match_type_label,
        "Matching Status": get_matching_status_label,
        "Matching Method": get_matching_method_label,
        "Before Status": get_matching_status_label,
        "After Status": get_matching_status_label,
        "Before Method": get_matching_method_label,
        "After Method": get_matching_method_label,
        "Impact Category": get_impact_category_label,
        "Metric": lambda value: METRIC_LABELS.get(value, value),
        "Enabled": lambda value: get_boolean_label(value) if isinstance(value, bool) else value,
        "Auto Match": lambda value: get_boolean_label(value) if isinstance(value, bool) else value,
    }
    for column, formatter in mappings.items():
        if column in df.columns:
            df[column] = df[column].map(lambda value: formatter(value) if isinstance(value, (str, bool)) else value)
    return df.rename(columns=TABLE_LABELS)


def initialize_matching_rule_state():

    if ORIGINAL_CONFIG not in st.session_state:

        config = get_matching_rule_config()

        st.session_state[ORIGINAL_CONFIG] = (
            deepcopy(config)
        )

        st.session_state[DRAFT_CONFIG] = (
            deepcopy(config)
        )

    if KNOWLEDGE_BASE not in st.session_state:

        st.session_state[KNOWLEDGE_BASE] = (
            load_all_courses()
        )

    st.session_state.setdefault(
        ACTIVE_TAB,
        "Rule Management"
    )

    st.session_state.setdefault(
        EDITOR_VERSION,
        0
    )


def has_unsaved_changes() -> bool:

    return (
        st.session_state[DRAFT_CONFIG]
        != st.session_state[ORIGINAL_CONFIG]
    )


def invalidate_impact():

    st.session_state.pop(
        IMPACT,
        None
    )


def invalidate_evaluation():

    st.session_state.pop(
        BASELINE,
        None
    )

    invalidate_impact()


def set_draft_config(config: dict):

    st.session_state[DRAFT_CONFIG] = (
        deepcopy(config)
    )

    st.session_state[EDITOR_VERSION] += 1

    invalidate_impact()


def show_message(message: str):

    st.session_state[MESSAGE] = message


def render_message():

    message = st.session_state.pop(
        MESSAGE,
        None
    )

    if message:

        st.success(message)


# ==========================================
# Eligible Knowledge Base Targets
# ==========================================

def get_target_course_names() -> list[str]:

    excluded_ids = get_excluded_course_ids(
        purpose="semantic_matching"
    )

    return sorted({
        course["course_name"]

        for course in st.session_state[
            KNOWLEDGE_BASE
        ]

        if course["course_id"]
        not in excluded_ids
    })


# ==========================================
# Header Metrics
# ==========================================

def render_rule_metrics():

    rules = st.session_state[
        DRAFT_CONFIG
    ]["rules"]

    enabled_rules = [
        rule

        for rule in rules

        if rule["enabled"]
    ]

    auto_match_rules = [
        rule

        for rule in enabled_rules

        if rule["auto_match"]
    ]

    total_keywords = sum(
        len(rule["keywords"])

        for rule in rules
    )

    render_metric_cards([
        {"label": "规则总数", "value": len(rules)},
        {"label": "已启用规则", "value": len(enabled_rules)},
        {"label": "自动匹配规则", "value": len(auto_match_rules)},
        {"label": "关键词总数", "value": total_keywords},
    ])


# ==========================================
# Configuration Controls
# ==========================================

def render_configuration_controls():

    dirty = has_unsaved_changes()

    if dirty:

        st.warning(
            '存在尚未保存的匹配规则修改。'
        )

    else:

        st.caption(
            '当前配置已保存。'
        )

    col1, col2, col3, col4 = st.columns(
        [1.2, 1.2, 1.5, 4]
    )

    if col1.button(
        '保存修改',
        type="primary",
        disabled=not dirty,
        use_container_width=True,
        key=f"{PREFIX}_save"
    ):

        try:

            # Reload current knowledge base
            # before saving rule targets.

            courses = load_all_courses()

            saved_config = (
                save_matching_rule_config(
                    config=st.session_state[
                        DRAFT_CONFIG
                    ],

                    expected_config=st.session_state[
                        ORIGINAL_CONFIG
                    ],

                    knowledge_base_courses=courses
                )
            )

            st.session_state[
                ORIGINAL_CONFIG
            ] = deepcopy(saved_config)

            st.session_state[
                DRAFT_CONFIG
            ] = deepcopy(saved_config)

            st.session_state[
                KNOWLEDGE_BASE
            ] = courses

            invalidate_evaluation()

            show_message(
                '匹配规则保存成功。'
            )

            st.rerun()

        except (ValueError, OSError) as error:

            st.error(str(error))

    if col2.button(
        '放弃修改',
        disabled=not dirty,
        use_container_width=True,
        key=f"{PREFIX}_discard"
    ):

        set_draft_config(
            st.session_state[
                ORIGINAL_CONFIG
            ]
        )

        show_message(
            '已放弃未保存的修改。'
        )

        st.rerun()

    if col3.button(
        '重新加载配置',
        disabled=dirty,
        use_container_width=True,
        key=f"{PREFIX}_reload"
    ):

        try:

            config = get_matching_rule_config()

            courses = load_all_courses()

            st.session_state[
                ORIGINAL_CONFIG
            ] = deepcopy(config)

            st.session_state[
                KNOWLEDGE_BASE
            ] = courses

            set_draft_config(config)

            invalidate_evaluation()

            show_message(
                '配置已重新加载。'
            )

            st.rerun()

        except (ValueError, OSError) as error:

            st.error(str(error))

    col4.caption(
        '保存规则不会修改历史成绩单记录。'
    )


# ==========================================
# Rule Editor
# ==========================================

@st.dialog(
    '编辑匹配规则',
    width="large"
)
def edit_matching_rule_dialog(
    rule_id: str
):

    config = st.session_state[
        DRAFT_CONFIG
    ]

    rule = get_matching_rule_by_id(
        config,
        rule_id
    )

    version = st.session_state[
        EDITOR_VERSION
    ]

    key = (
        f"{PREFIX}_edit_"
        f"{rule_id}_{version}"
    )

    target_names = get_target_course_names()

    if rule["target_course_name"] not in target_names:

        target_names.insert(
            0,
            rule["target_course_name"]
        )

        st.warning(
            '当前目标课程不在可用知识库课程范围内。'
        )

    st.caption(
        f"规则编号：{rule_id}"
    )

    with st.form(
        key=f"{key}_form"
    ):

        rule_name = st.text_input(
            '规则名称',
            value=rule["rule_name"]
        )

        target_course_name = st.selectbox(
            '目标课程',

            options=target_names,

            index=target_names.index(
                rule["target_course_name"]
            )
        )

        col1, col2 = st.columns(2)

        priority = col1.number_input(
            '优先级',

            value=rule["priority"],

            step=1
        )

        match_type = col2.selectbox(
            '匹配类型',

            options=MATCH_TYPES,
            format_func=get_rule_match_type_label,

            index=MATCH_TYPES.index(
                rule["match_type"]
            )
        )

        col1, col2 = st.columns(2)

        enabled = col1.checkbox(
            '启用规则',

            value=rule["enabled"]
        )

        auto_match = col2.checkbox(
            '自动匹配',

            value=rule["auto_match"]
        )

        st.divider()

        st.markdown(
            '**匹配关键词**'
        )

        keywords = st.text_area(
            '每行一个关键词',

            value="\n".join(
                rule["keywords"]
            ),

            height=260,

            key=f"{key}_keywords"
        )

        st.caption(
            '支持换行、逗号及分号分隔，重复关键词将自动去除。'
        )

        st.markdown(
            '**排除关键词**'
        )

        exclude_keywords = st.text_area(
            '排除关键词',

            value="\n".join(
                rule["exclude_keywords"]
            ),

            height=120,

            key=f"{key}_exclusions"
        )

        col1, col2 = st.columns(2)

        apply_changes = (
            col1.form_submit_button(
                '应用修改',
                type="primary",
                use_container_width=True
            )
        )

        cancel = col2.form_submit_button(
            '取消',
            use_container_width=True
        )

    if cancel:

        st.rerun()

    if apply_changes:

        try:

            updated_config = (
                update_matching_rule(
                    config=config,

                    rule_id=rule_id,

                    updates={
                        "rule_name":
                            rule_name,

                        "target_course_name":
                            target_course_name,

                        "priority":
                            int(priority),

                        "match_type":
                            match_type,

                        "enabled":
                            enabled,

                        "auto_match":
                            auto_match,

                        "keywords":
                            keywords,

                        "exclude_keywords":
                            exclude_keywords
                    }
                )
            )

            set_draft_config(
                updated_config
            )

            show_message(
                f"规则 {rule_id} 已更新"
                "至配置草稿。"
            )

            st.rerun()

        except (ValueError, OSError) as error:

            st.error(str(error))


# ==========================================
# Create Rule Dialog
# ==========================================

@st.dialog(
    '新增匹配规则',
    width="large"
)
def add_matching_rule_dialog():

    target_names = get_target_course_names()

    if not target_names:

        st.warning(
            '没有可用的目标课程。'
        )

        return

    with st.form(
        key=f"{PREFIX}_create_form"
    ):

        rule_name = st.text_input(
            '规则名称'
        )

        target_course_name = st.selectbox(
            '目标课程',

            options=target_names,

            index=None
        )

        col1, col2 = st.columns(2)

        priority = col1.number_input(
            '优先级',

            value=0,

            step=1
        )

        match_type = col2.selectbox(
            '匹配类型',

            options=MATCH_TYPES,
            format_func=get_rule_match_type_label
        )

        col1, col2 = st.columns(2)

        enabled = col1.checkbox(
            '启用规则',
            value=True
        )

        auto_match = col2.checkbox(
            '自动匹配',
            value=False
        )

        keywords = st.text_area(
            '匹配关键词',

            height=200
        )

        exclude_keywords = st.text_area(
            '排除关键词',

            height=100
        )

        col1, col2 = st.columns(2)

        create = col1.form_submit_button(
            '创建规则',
            type="primary",
            use_container_width=True
        )

        cancel = col2.form_submit_button(
            '取消',
            use_container_width=True
        )

    if cancel:

        st.rerun()

    if create:

        if not target_course_name:

            st.error(
                '请选择目标课程。'
            )

            return

        try:

            updated_config = (
                create_matching_rule(
                    config=st.session_state[
                        DRAFT_CONFIG
                    ],

                    rule_name=rule_name,

                    target_course_name=
                        target_course_name,

                    keywords=keywords,

                    exclude_keywords=
                        exclude_keywords,

                    priority=int(priority),

                    match_type=match_type,

                    enabled=enabled,

                    auto_match=auto_match
                )
            )

            set_draft_config(
                updated_config
            )

            show_message(
                '新规则已加入配置草稿。'
            )

            st.rerun()

        except (ValueError, OSError) as error:

            st.error(str(error))


# ==========================================
# Delete Rule Dialog
# ==========================================

@st.dialog(
    '删除匹配规则'
)
def delete_matching_rule_dialog(
    rule_id: str
):

    rule = get_matching_rule_by_id(
        st.session_state[DRAFT_CONFIG],
        rule_id
    )

    st.warning(
        f"确认删除 {rule_id} — "
        f"{rule['rule_name']}？"
    )

    st.caption(
        '该规则将从配置草稿中移除。'
    )

    confirmed = st.checkbox(
        '确认删除规则',

        key=f"{PREFIX}_delete_confirm_{rule_id}"
    )

    col1, col2 = st.columns(2)

    if col1.button(
        '删除规则',

        disabled=not confirmed,

        type="primary",

        use_container_width=True
    ):

        try:

            config = delete_matching_rule(
                config=st.session_state[
                    DRAFT_CONFIG
                ],

                rule_id=rule_id
            )

            set_draft_config(config)

            show_message(
                f"规则 {rule_id} 已移除。"
            )

            st.rerun()

        except ValueError as error:

            st.error(str(error))

    if col2.button(
        '取消',

        use_container_width=True
    ):

        st.rerun()


# ==========================================
# Quick Keyword Addition
# ==========================================

def render_quick_keyword_addition(
    rule_id: str
):

    version = st.session_state[
        EDITOR_VERSION
    ]

    key = (
        f"{PREFIX}_quick_"
        f"{rule_id}_{version}"
    )

    with st.form(
        key=f"{key}_form"
    ):

        keywords = st.text_area(
            '添加关键词',

            placeholder=(
                '请输入一个或多个关键词…'
            ),

            height=100
        )

        exclusion = st.checkbox(
            '作为排除关键词添加'
        )

        submitted = st.form_submit_button(
            '添加关键词',
            type="primary"
        )

    if submitted:

        if not normalize_keywords(keywords):

            st.warning(
                '请至少输入一个关键词。'
            )

            return

        try:

            updated_config = add_rule_keywords(
                config=st.session_state[
                    DRAFT_CONFIG
                ],

                rule_id=rule_id,

                keywords=keywords,

                exclusion=exclusion
            )

            if updated_config == st.session_state[
                DRAFT_CONFIG
            ]:

                st.info(
                    '没有新增关键词。'
                )

                return

            set_draft_config(
                updated_config
            )

            show_message(
                f"关键词已添加至 {rule_id}。"
            )

            st.rerun()

        except ValueError as error:

            st.error(str(error))


# ==========================================
# Rule Management Tab
# ==========================================

def render_rule_management():

    config = st.session_state[
        DRAFT_CONFIG
    ]

    rows = get_matching_rule_table(
        config
    )

    st.subheader(
        '课程匹配规则'
    )

    st.dataframe(
        localize_display_table(rows),

        use_container_width=True,

        hide_index=True
    )

    rules = config["rules"]

    if not rules:

        st.info(
            '暂无匹配规则。'
        )

        if st.button(
            '新增规则',
            type="primary"
        ):

            add_matching_rule_dialog()

        return

    rule_ids = [
        rule["rule_id"]

        for rule in rules
    ]

    rule_names = {
        rule["rule_id"]:
            rule["rule_name"]

        for rule in rules
    }

    selection_key = (
        f"{PREFIX}_selected_rule"
    )

    if (
        selection_key in st.session_state

        and st.session_state[
            selection_key
        ] not in rule_ids
    ):

        st.session_state.pop(
            selection_key,
            None
        )

    rule_id = st.selectbox(
        '选择规则',

        options=rule_ids,

        format_func=lambda value: (
            f"{value} — "
            f"{rule_names[value]}"
        ),

        key=selection_key
    )

    col1, col2, col3, _ = st.columns(
        [1, 1, 1, 5]
    )

    if col1.button(
        '编辑规则',
        use_container_width=True
    ):

        edit_matching_rule_dialog(
            rule_id
        )

    if col2.button(
        '新增规则',
        use_container_width=True
    ):

        add_matching_rule_dialog()

    if col3.button(
        '删除规则',
        use_container_width=True
    ):

        delete_matching_rule_dialog(
            rule_id
        )

    rule = get_matching_rule_by_id(
        config,
        rule_id
    )

    st.divider()

    st.subheader(
        f"{rule_id} — {rule['rule_name']}"
    )

    col1, col2, col3 = st.columns(3)

    col1.metric(
        '关键词',
        len(rule["keywords"])
    )

    col2.metric(
        '排除关键词',
        len(rule["exclude_keywords"])
    )

    col3.metric(
        '优先级',
        rule["priority"]
    )

    st.caption(
        f"目标课程：{rule['target_course_name']}"
        f" | 匹配类型：{get_rule_match_type_label(rule['match_type'])}"
        f" | 启用：{get_boolean_label(rule['enabled'])}"
        f" | 自动匹配：{get_boolean_label(rule['auto_match'])}"
    )

    col1, col2 = st.columns(2)

    with col1:

        st.markdown(
            '**匹配关键词**'
        )

        st.dataframe(
            pd.DataFrame({
                "关键词": rule["keywords"]
            }),

            hide_index=True,

            use_container_width=True,

            height=300
        )

    with col2:

        st.markdown(
            '**排除关键词**'
        )

        st.dataframe(
            pd.DataFrame({
                "关键词":
                    rule["exclude_keywords"]
            }),

            hide_index=True,

            use_container_width=True,

            height=300
        )

    render_quick_keyword_addition(
        rule_id
    )

    warnings = get_matching_rule_warnings(
        config
    )

    if warnings:

        st.divider()

        st.subheader(
            '配置警告'
        )

        for warning in warnings:

            st.warning(
                f"{', '.join(warning['rule_ids'])}"
                f" | {warning['keyword']}"
                f" | {warning['message']}"
            )


# ==========================================
# Historical Corpus Loading
# ==========================================

def load_corpus_into_session():

    corpus = load_historical_course_corpus()

    courses = load_all_courses()

    evaluated = evaluate_historical_course_corpus(
        corpus=corpus,

        knowledge_base_courses=courses,

        config=st.session_state[
            ORIGINAL_CONFIG
        ]
    )

    st.session_state[
        CORPUS
    ] = corpus

    st.session_state[
        KNOWLEDGE_BASE
    ] = courses

    st.session_state[
        BASELINE
    ] = evaluated

    invalidate_impact()


def ensure_baseline():

    if CORPUS not in st.session_state:

        load_corpus_into_session()

        return

    if BASELINE not in st.session_state:

        st.session_state[BASELINE] = (
            evaluate_historical_course_corpus(
                corpus=st.session_state[
                    CORPUS
                ],

                knowledge_base_courses=
                    st.session_state[
                        KNOWLEDGE_BASE
                    ],

                config=st.session_state[
                    ORIGINAL_CONFIG
                ]
            )
        )


# ==========================================
# Historical Corpus Tab
# ==========================================

def render_historical_corpus():

    st.subheader(
        '历史课程搜索'
    )

    if st.button(
        '刷新历史课程',

        key=f"{PREFIX}_refresh_corpus",

        type="primary"
    ):

        try:

            with st.spinner(
                '正在加载并评估历史课程…'
            ):

                load_corpus_into_session()

        except (ValueError, OSError) as error:

            st.error(str(error))

            return

    if CORPUS not in st.session_state:

        st.info(
            '点击刷新历史课程以加载历史成绩单数据。'
        )

        return

    try:

        if BASELINE not in st.session_state:

            with st.spinner(
                '正在更新匹配评估…'
            ):

                ensure_baseline()

    except (ValueError, OSError) as error:

        st.error(str(error))

        return

    corpus = st.session_state[
        CORPUS
    ]

    evaluated = st.session_state[
        BASELINE
    ]

    col1, col2, col3, col4 = (
        st.columns(4)
    )

    col1.metric(
        '学生数量',
        corpus["total_students"]
    )

    col2.metric(
        '课程记录数',
        f"{corpus['total_records']:,}"
    )

    col3.metric(
        '不同课程名称数',
        f"{corpus['unique_course_names']:,}"
    )

    col4.metric(
        '加载错误',
        len(corpus["errors"])
    )

    if corpus["errors"]:

        st.warning(
            '历史课程数据不完整。'
        )

        with st.expander(
            '加载错误'
        ):

            st.dataframe(
                pd.DataFrame(
                    corpus["errors"]
                ),

                hide_index=True
            )

    st.caption(
        '搜索结果基于已保存的规则配置，而非未保存的草稿。'
    )

    col1, col2, col3 = st.columns(
        [2, 1, 1]
    )

    query = col1.text_input(
        '搜索关键词',

        placeholder=(
            '例如：国家安全、国防、社会主义'
        ),

        key=f"{PREFIX}_search_query"
    )

    matching_status = col2.selectbox(
        '匹配状态',

        options=SEARCH_STATUSES,
        format_func=lambda value: "全部" if value in ("all", "All") else get_matching_status_label(value),

        index=SEARCH_STATUSES.index(
            "unmatched"
        ),

        key=f"{PREFIX}_search_status"
    )

    matching_method = col3.selectbox(
        '匹配方式',

        options=SEARCH_METHODS,
        format_func=lambda value: "全部" if value in ("all", "All") else get_matching_method_label(value),

        key=f"{PREFIX}_search_method"
    )

    col1, col2, col3 = st.columns(
        [2, 1, 1]
    )

    target = col1.selectbox(
        '目标课程',

        options=[
            "All Targets",
            *get_target_course_names()
        ],

        format_func=lambda value: "全部目标课程" if value == "All Targets" else value,
        key=f"{PREFIX}_search_target"
    )

    min_frequency = col2.number_input(
        '最低出现次数',

        min_value=1,

        value=1,

        step=1,

        key=f"{PREFIX}_min_frequency"
    )

    search_mode = col3.selectbox(
        '搜索模式',

        options=["any", "all"],

        format_func=get_search_mode_label,

        key=f"{PREFIX}_search_mode"
    )

    limit = st.selectbox(
        '显示数量上限',

        options=[50, 100, 200, 500, 1000],

        index=2,

        key=f"{PREFIX}_search_limit"
    )

    result = search_historical_courses(
        evaluated_corpus=evaluated,

        query=query,

        matching_status=matching_status,

        matching_method=matching_method,

        target_course_name=(
            None

            if target == "All Targets"

            else target
        ),

        min_frequency=int(min_frequency),

        search_mode=search_mode,

        limit=limit
    )

    col1, col2 = st.columns(2)

    col1.metric(
        '找到的不同课程名称数',
        result["total_unique"]
    )

    col2.metric(
        '找到的课程记录数',
        result["total_records"]
    )

    if result["is_truncated"]:

        st.caption(
            f"显示 {result['displayed_count']} 门，"
            f"共 {result['total_unique']} 门。"
        )

    rows = get_historical_course_table(
        result
    )

    if rows:

        st.dataframe(
            localize_display_table(rows),

            use_container_width=True,

            hide_index=True,

            height=450
        )

    else:

        st.info(
            '未找到符合条件的课程名称。'
        )

    render_keyword_discovery()


# ==========================================
# Add Discovered Keywords
# ==========================================

def render_keyword_discovery():

    st.divider()

    st.subheader(
        '添加发现的关键词'
    )

    rules = st.session_state[
        DRAFT_CONFIG
    ]["rules"]

    if not rules:

        st.info(
            '请先创建匹配规则。'
        )

        return

    rule_index = {
        rule["rule_id"]: rule

        for rule in rules
    }

    version = st.session_state[
        EDITOR_VERSION
    ]

    with st.form(
        key=f"{PREFIX}_discover_{version}"
    ):

        rule_id = st.selectbox(
            '目标规则',

            options=list(rule_index),

            format_func=lambda value: (
                f"{value} — "
                f"{rule_index[value]['rule_name']}"
            )
        )

        keywords = st.text_area(
            '发现的关键词',

            placeholder=(
                '从搜索结果中提取共同关键词。'
            ),

            height=100
        )

        submitted = st.form_submit_button(
            '添加至草稿',
            type="primary"
        )

    if submitted:

        if not normalize_keywords(keywords):

            st.warning(
                '请至少输入一个关键词。'
            )

            return

        try:

            updated_config = add_rule_keywords(
                config=st.session_state[
                    DRAFT_CONFIG
                ],

                rule_id=rule_id,

                keywords=keywords
            )

            if updated_config == st.session_state[
                DRAFT_CONFIG
            ]:

                st.info(
                    '没有新增关键词。'
                )

                return

            set_draft_config(
                updated_config
            )

            show_message(
                f"发现的关键词已添加"
                f"至 {rule_id}。"
            )

            st.rerun()

        except ValueError as error:

            st.error(str(error))


# ==========================================
# Impact Summary
# ==========================================

def render_impact_summary(
    impact: dict
):

    before = impact["before_metrics"]

    after = impact["after_metrics"]

    changes = impact["metric_changes"]

    summary = impact["impact_summary"]

    col1, col2, col3, col4 = (
        st.columns(4)
    )

    col1.metric(
        '新增覆盖记录',

        summary[
            "newly_covered"
        ]["records"]
    )

    col2.metric(
        '丢失覆盖记录',

        summary[
            "lost_coverage"
        ]["records"],

        delta_color="off"
    )

    col3.metric(
        '新增冲突记录',

        summary[
            "new_conflicts"
        ]["records"],

        delta_color="off"
    )

    col4.metric(
        '受影响记录',

        impact["changed_records"]
    )

    col1, col2 = st.columns(2)

    col1.metric(
        '覆盖率',

        f"{after['coverage_rate']:.2%}",

        delta=(
            f"{changes['coverage_rate'] * 100:+.2f}"
            " 个百分点"
        )
    )

    col2.metric(
        '自动匹配率',

        f"{after['automatic_matching_rate']:.2%}",

        delta=(
            f"{changes['automatic_matching_rate'] * 100:+.2f}"
            " 个百分点"
        )
    )

    if summary["new_conflicts"]["records"]:

        st.warning(
            '当前草稿引入了新的匹配冲突。'
        )

    if summary["lost_coverage"]["records"]:

        st.warning(
            '当前草稿导致部分原有覆盖丢失。'
        )

    if impact["corpus_errors"]:

        st.warning(
            '影响分析基于不完整的历史课程数据。'
        )

    st.caption(
        '覆盖率提高不代表匹配准确率提高。'
    )

    comparison = []

    for field in [
        "matched_records",
        "review_required_records",
        "unmatched_records",
        "covered_records",
        "conflict_records",
        "matched_unique",
        "covered_unique",
        "unmatched_unique"
    ]:

        comparison.append({
            "Metric": field,

            "Before": before[field],

            "After": after[field],

            "Change": changes[field]
        })

    st.markdown(
        '**匹配结果对比**'
    )

    st.dataframe(
        localize_display_table(comparison),

        use_container_width=True,

        hide_index=True
    )

    chart_data = pd.DataFrame(
        {
            "修改前": [
                before["matched_records"],
                before["review_required_records"],
                before["unmatched_records"]
            ],

            "修改后": [
                after["matched_records"],
                after["review_required_records"],
                after["unmatched_records"]
            ]
        },

        index=[
            "已匹配",
            "待人工确认",
            "未匹配"
        ]
    )

    st.bar_chart(
        chart_data
    )

    summary_rows = [
        {
            "Impact Category": category,

            "Records": counts["records"],

            "Unique Names": counts["unique"]
        }

        for category, counts in summary.items()
    ]

    st.markdown(
        '**影响类别统计**'
    )

    st.dataframe(
        localize_display_table(summary_rows),

        use_container_width=True,

        hide_index=True
    )


# ==========================================
# Impact Preview Tab
# ==========================================

def render_impact_preview():

    st.subheader(
        '关键词影响分析'
    )

    if not has_unsaved_changes():

        st.info(
            '请先修改匹配规则，再进行影响分析。'
        )

        return

    st.caption(
        '对比已保存配置与当前草稿。'
    )

    if st.button(
        '预览影响',

        type="primary",

        key=f"{PREFIX}_preview_impact"
    ):

        try:

            with st.spinner(
                '正在评估规则修改…'
            ):

                ensure_baseline()

                after_corpus = (
                    evaluate_historical_course_corpus(
                        corpus=st.session_state[
                            CORPUS
                        ],

                        knowledge_base_courses=
                            st.session_state[
                                KNOWLEDGE_BASE
                            ],

                        config=st.session_state[
                            DRAFT_CONFIG
                        ]
                    )
                )

                impact = compare_evaluated_corpora(
                    before_corpus=st.session_state[
                        BASELINE
                    ],

                    after_corpus=after_corpus
                )

                st.session_state[
                    IMPACT
                ] = impact

        except (ValueError, OSError) as error:

            invalidate_impact()

            st.error(str(error))

            return

    impact = st.session_state.get(
        IMPACT
    )

    if impact is None:

        st.info(
            '点击预览影响以评估当前草稿。'
        )

        return

    render_impact_summary(
        impact
    )

    st.divider()

    st.subheader(
        '受影响课程'
    )

    col1, col2 = st.columns(
        [3, 1]
    )

    category = col1.selectbox(
        '影响类别',

        options=[
            "all",
            *IMPACT_CATEGORIES
        ],

        format_func=lambda value: "全部" if value == "all" else get_impact_category_label(value),

        key=f"{PREFIX}_impact_category"
    )

    limit = col2.selectbox(
        '显示数量上限',

        options=[
            50, 100, 200, 500, 1000
        ],

        index=2,

        key=f"{PREFIX}_impact_limit"
    )

    result = get_impact_courses(
        impact=impact,

        category=category,

        limit=limit
    )

    st.caption(
        f"{result['total_unique']} 个不同课程名称"
        f" | {result['total_records']} 条记录"
    )

    rows = get_impact_course_table(
        result
    )

    if rows:

        st.dataframe(
            localize_display_table(rows),

            use_container_width=True,

            hide_index=True,

            height=450
        )

    else:

        st.info(
            '该类别下没有受影响课程。'
        )

    if result["is_truncated"]:

        st.caption(
            f"显示 {result['displayed_count']} 门，"
            f"共 {result['total_unique']} 门。"
        )


# ==========================================
# Main Page Entry
# ==========================================

def render_matching_rule_management():

    try:

        initialize_matching_rule_state()

    except (ValueError, OSError) as error:

        st.error(str(error))

        return

    st.header(
        '匹配规则管理'
    )

    render_message()

    render_rule_metrics()

    with st.container(border=True, key="matching_rule_config_controls"):
        render_configuration_controls()

    st.divider()

    active_tab = st.segmented_control(
        '匹配规则管理',

        options=[
            "Rule Management",
            "Historical Corpus",
            "Impact Preview"
        ],

        format_func=lambda value: {"Rule Management": "规则管理", "Historical Corpus": "历史课程搜索", "Impact Preview": "影响分析"}.get(value, value),
        key=ACTIVE_TAB,

        label_visibility="collapsed"
    )

    if active_tab == "Rule Management":

        render_rule_management()

    elif active_tab == "Historical Corpus":

        render_historical_corpus()

    elif active_tab == "Impact Preview":

        render_impact_preview()
