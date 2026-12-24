import json
import os
import re
import tempfile
from pathlib import Path

import streamlit as st

from models.course import COURSE_CATEGORIES

from ui.labels import (
    get_primary_category_label,
    get_secondary_category_label,
    get_rule_match_type_label,
    get_enabled_label
)


# ==========================================
# Configuration
# ==========================================

RULES_FILE = (
    Path(__file__).resolve().parents[1]
    / "config"
    / "course_classification_rules.json"
)

MATCH_TYPES = [
    "exact",
    "prefix",
    "suffix",
    "contains",
    "regex"
]


# ==========================================
# Parse Keywords
# ==========================================

def parse_keywords(text):

    return list(
        dict.fromkeys(
            line.strip()
            for line in text.splitlines()
            if line.strip()
        )
    )


# ==========================================
# Save Rules
# ==========================================

def save_rules(config, original_text):

    # Reject stale edits and replace the
    # configuration atomically.

    if RULES_FILE.read_text(
        encoding="utf-8"
    ) != original_text:

        raise ValueError(
            "配置文件已发生变化，请关闭并重新打开编辑器。"
        )

    ids = set()

    for rule in config["rules"]:

        rid = rule["rule_id"]

        if not rid or rid in ids:

            raise ValueError(
                "规则编号不能为空，且必须保持唯一。"
            )

        ids.add(rid)

        if (
            not rule["rule_name"].strip()
            or not rule["keywords"]
        ):

            raise ValueError(
                f"{rid}：规则名称和匹配关键词不能为空。"
            )

        if rule["match_type"] not in MATCH_TYPES:

            raise ValueError(
                f"{rid}：无效的匹配类型。"
            )

        category = rule["category"]

        primary = category["primary"]

        secondary = category["secondary"]

        if (
            primary not in COURSE_CATEGORIES
            or secondary not in (
                list(COURSE_CATEGORIES[primary])
                or [None]
            )
        ):

            raise ValueError(
                f"{rid}：无效的课程分类。"
            )

        if rule["match_type"] == "regex":

            for pattern in rule["keywords"]:

                re.compile(pattern)

    temp_path = None

    try:

        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=RULES_FILE.parent,
            delete=False
        ) as handle:

            temp_path = Path(handle.name)

            json.dump(
                config,
                handle,
                ensure_ascii=False,
                indent=4
            )

            handle.flush()

            os.fsync(handle.fileno())

        os.replace(temp_path, RULES_FILE)

    finally:

        if (
            temp_path is not None
            and temp_path.exists()
        ):

            temp_path.unlink()


# ==========================================
# Classification Rules Dialog
# ==========================================

@st.dialog("课程分类规则", width="large")
def classification_rules_dialog():

    # --------------------------------------
    # Load Configuration
    # --------------------------------------

    try:

        original_text = RULES_FILE.read_text(
            encoding="utf-8"
        )

        config = json.loads(original_text)

        if (
            config["schema_version"] != "1.0"
            or not isinstance(config["rules"], list)
        ):

            raise ValueError(
                "不支持的分类规则配置格式。"
            )

        rules = config["rules"]

        by_id = {
            r["rule_id"]: r
            for r in rules
        }

        if len(by_id) != len(rules):

            raise ValueError(
                "存在重复的规则编号。"
            )

    except (
        OSError,
        ValueError,
        KeyError,
        TypeError
    ) as error:

        st.error(f"分类规则加载失败：{error}")

        return

    # --------------------------------------
    # Dialog Description
    # --------------------------------------

    st.caption("Course Classification Rules")

    st.caption(
        "每次编辑一条分类规则，每行输入一个关键词。"
    )

    # --------------------------------------
    # Rule Overview
    # --------------------------------------

    with st.container(
        border=True,
        key="classification_rules_overview"
    ):

        st.subheader("规则概览")

        enabled_count = sum(
            1
            for rule in rules
            if rule["enabled"]
        )

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "规则总数",
            len(rules)
        )

        col2.metric(
            "已启用",
            enabled_count
        )

        col3.metric(
            "已禁用",
            len(rules) - enabled_count
        )

        st.dataframe(
            [
                {
                    "ID": r["rule_id"],
                    "Rule": r["rule_name"],
                    "Priority": r["priority"],
                    "Enabled": get_enabled_label(
                        r["enabled"]
                    ),
                    "Keywords": len(r["keywords"])
                }
                for r in sorted(
                    rules,
                    key=lambda r: r["priority"]
                )
            ],
            column_config={
                "ID": "规则编号",
                "Rule": "规则名称",
                "Priority": "优先级",
                "Enabled": "启用状态",
                "Keywords": "关键词数量"
            },
            hide_index=True,
            width="stretch"
        )

    st.divider()

    # --------------------------------------
    # Select Rule
    # --------------------------------------

    st.subheader("规则编辑")

    selected = st.selectbox(
        "选择规则",
        [None, *by_id],
        format_func=lambda x: (
            "＋ 新增分类规则"
            if x is None
            else f"{x} — {by_id[x]['rule_name']}"
        ),
        key="classification_rule_selection"
    )

    new_id = next(
        f"R{i:03d}"
        for i in range(1, len(rules) + 2)
        if f"R{i:03d}" not in by_id
    )

    rule = (
        by_id[selected]
        if selected is not None
        else {
            "rule_id": new_id,
            "rule_name": "",
            "priority": 100,
            "enabled": True,
            "match_type": "exact",
            "keywords": [],
            "exclude_keywords": [],
            "category": {
                "primary": next(
                    iter(COURSE_CATEGORIES)
                ),
                "secondary": None
            }
        }
    )

    key = (
        "classification_editor_"
        + (selected or "new")
        + "_"
        + str(
            st.session_state.get(
                "classification_editor_version",
                0
            )
        )
    )

    st.caption(
        f"规则编号：{rule['rule_id']}"
    )

    # --------------------------------------
    # Classification Selection
    # --------------------------------------

    primary_options = list(COURSE_CATEGORIES)

    primary = st.selectbox(
        "一级分类",
        primary_options,
        index=primary_options.index(
            rule["category"]["primary"]
        ),
        format_func=get_primary_category_label,
        key=key + "_primary"
    )

    secondary_options = (
        list(COURSE_CATEGORIES[primary])
        or [None]
    )

    old_secondary = rule["category"]["secondary"]

    # --------------------------------------
    # Rule Editor Form
    # --------------------------------------

    with st.form(key):

        secondary = st.selectbox(
            "二级分类",
            secondary_options,
            index=(
                secondary_options.index(
                    old_secondary
                )
                if old_secondary in secondary_options
                else 0
            ),
            format_func=lambda x: (
                get_secondary_category_label(x)
                if x is not None
                else "无二级分类"
            ),
            key=key + "_secondary_" + primary
        )

        name = st.text_input(
            "规则名称",
            value=rule["rule_name"]
        )

        a, b = st.columns(2)

        priority = a.number_input(
            "优先级",
            min_value=0,
            step=1,
            value=int(rule["priority"])
        )

        match_type = b.selectbox(
            "匹配类型",
            MATCH_TYPES,
            index=MATCH_TYPES.index(
                rule["match_type"]
            ),
            format_func=get_rule_match_type_label
        )

        enabled = st.checkbox(
            "启用规则",
            value=rule["enabled"]
        )

        st.divider()

        keywords = st.text_area(
            "匹配关键词（每行一个）",
            value="\n".join(rule["keywords"]),
            height=180,
            placeholder="请输入匹配关键词"
        )

        excludes = st.text_area(
            "排除关键词（每行一个）",
            value="\n".join(
                rule["exclude_keywords"]
            ),
            placeholder="请输入排除关键词"
        )

        submitted = st.form_submit_button(
            "保存规则",
            type="primary",
            width="stretch"
        )

    # --------------------------------------
    # Save Rule
    # --------------------------------------

    if submitted:

        updated = {
            **rule,
            "rule_name": name.strip(),
            "priority": int(priority),
            "enabled": enabled,
            "match_type": match_type,
            "keywords": parse_keywords(keywords),
            "exclude_keywords": parse_keywords(
                excludes
            ),
            "category": {
                "primary": primary,
                "secondary": secondary
            }
        }

        config["rules"] = (
            [
                updated
                if r["rule_id"] == selected
                else r
                for r in rules
            ]
            if selected is not None
            else [*rules, updated]
        )

        try:

            save_rules(
                config,
                original_text
            )

        except (
            OSError,
            ValueError,
            re.error
        ) as error:

            st.error(
                f"规则保存失败：{error}"
            )

        else:

            st.session_state[
                "classification_editor_version"
            ] = (
                st.session_state.get(
                    "classification_editor_version",
                    0
                ) + 1
            )

            st.session_state[
                "knowledge_base_message"
            ] = "课程分类规则已保存。"

            st.rerun()