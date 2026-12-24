
# ==========================================
# APS Tutoring Platform
# Centralized UI Labels
# ==========================================


# ==========================================
# 01. Student Status
# ==========================================

STUDENT_STATUS_LABELS = {
    "analysing": "待分析",
    "in_progress": "辅导中",
    "completed": "已完成",
    "deleted": "已删除"
}


# ==========================================
# 02. Course Knowledge Status
# ==========================================

COURSE_STATUS_LABELS = {
    "pending": "待生成",
    "completed": "已完成"
}


# ==========================================
# 03. Course Matching Status
# ==========================================

MATCHING_STATUS_LABELS = {
    "pending": "待匹配",
    "matched": "已匹配",
    "unmatched": "未匹配",
    "review_required": "待人工确认",
    "reference_missing": "课程引用缺失"
}


# ==========================================
# 04. Course Matching Method
# ==========================================

MATCHING_METHOD_LABELS = {
    "canonical": "标准课程名称匹配",
    "verified_alias": "已验证别名匹配",
    "alias": "普通别名匹配",
    "sequence_cleaned": "课程序号清洗匹配",
    "keyword_rule": "关键词规则匹配",
    "suffix_cleaned": "课程后缀清洗匹配",
    "practical_rule": "实践类课程规则匹配",
    "ambiguous": "存在多个匹配候选",
    "manual": "人工匹配",
    "unmatched": "未匹配"
}


# ==========================================
# 05. Course Classification Status
# ==========================================

CLASSIFICATION_STATUS_LABELS = {
    "pending": "待分类",
    "classified": "已分类",
    "review_required": "待人工确认",
    "rule_matched": "已命中分类规则"
}


# ==========================================
# 06. Course Classification Method
# ==========================================

CLASSIFICATION_METHOD_LABELS = {
    "rule": "分类规则",
    "major_context": "专业背景分类",
    "knowledge_base_reference": "知识库参考分类",
    "unresolved": "未确定分类",
    "manual": "人工分类"
}


# ==========================================
# 07. Primary Course Category
# ==========================================

PRIMARY_CATEGORY_LABELS = {
    "General Elective": "公共选修课",
    "Major-related Course": "专业相关课程",
    "Practical Course": "实践课程",
    "Major Course": "专业课程",
    "Graduation Project": "毕业设计"
}


# ==========================================
# 08. Secondary Course Category
# ==========================================

SECONDARY_CATEGORY_LABELS = {
    "Laboratory Course": "实验课程",
    "Course Design": "课程设计",
    "Internship and Practice": "实习与实践",
    "Core Course": "专业核心课",
    "Fundamental Course": "专业基础课",
    "Advanced Course": "专业进阶课"
}


# ==========================================
# 09. Course Preparation Status
# ==========================================

PREPARATION_STATUS_LABELS = {
    "not_prepared": "未准备",
    "prepared": "已准备",
    "needs_improvement": "待优化",
    "prepared_cn": "已中文准备",
    "prepared_foreign": "已英语/德语准备"
}


# ==========================================
# 10. Rule Matching Type
# ==========================================

RULE_MATCH_TYPE_LABELS = {
    "exact": "完全匹配",
    "contains": "包含匹配",
    "prefix": "前缀匹配",
    "suffix": "后缀匹配",
    "regex": "正则表达式匹配"
}


# ==========================================
# 11. Course Commonality Status
# ==========================================

COMMONALITY_STATUS_LABELS = {
    "not_generated": "尚未生成统计",
    "no_sample": "暂无有效样本",
    "available": "统计可用",
    "excluded": "不参与统计",
    "Not Generated": "尚未生成",
    "N/A": "暂无数据"
}


# ==========================================
# 12. Rule Impact Categories
# ==========================================

IMPACT_CATEGORY_LABELS = {
    "newly_covered": "新增匹配覆盖",
    "lost_coverage": "失去匹配覆盖",
    "new_automatic_matches": "新增自动匹配",
    "lost_automatic_matches": "失去自动匹配",
    "new_conflicts": "新增匹配冲突",
    "resolved_conflicts": "已解决匹配冲突",
    "target_changed": "匹配目标发生变化",
    "rule_hits_changed": "命中规则发生变化",
    "other_change": "其他变化"
}


# ==========================================
# 13. Search and Filter
# ==========================================

FILTER_LABELS = {
    "all": "全部",
    "All": "全部",
    "any": "满足任一关键词",
    "unmatched": "未匹配",
    "matched": "已匹配",
    "review_required": "待人工确认"
}

SEARCH_MODE_LABELS = {
    "any": "满足任一关键词",
    "all": "满足全部关键词"
}


# ==========================================
# 14. Common Label Utility
# ==========================================

def get_label(
    value,
    labels: dict,
    empty_label: str = "—"
) -> str:

    if value is None or value == "":
        return empty_label

    return labels.get(value, str(value))


# ==========================================
# 15. Student Labels
# ==========================================

def get_student_status_label(value) -> str:

    return get_label(
        value,
        STUDENT_STATUS_LABELS
    )


# ==========================================
# 16. Course Knowledge Labels
# ==========================================

def get_course_status_label(value) -> str:

    return get_label(
        value,
        COURSE_STATUS_LABELS
    )


# ==========================================
# 17. Matching Labels
# ==========================================

def get_matching_status_label(value) -> str:

    return get_label(
        value,
        MATCHING_STATUS_LABELS
    )


def get_matching_method_label(value) -> str:

    return get_label(
        value,
        MATCHING_METHOD_LABELS
    )


# ==========================================
# 18. Classification Labels
# ==========================================

def get_classification_status_label(value) -> str:

    return get_label(
        value,
        CLASSIFICATION_STATUS_LABELS
    )


def get_classification_method_label(value) -> str:

    return get_label(
        value,
        CLASSIFICATION_METHOD_LABELS
    )


# ==========================================
# 19. Course Category Labels
# ==========================================

def get_primary_category_label(value) -> str:

    return get_label(
        value,
        PRIMARY_CATEGORY_LABELS,
        empty_label="未分类"
    )


def get_secondary_category_label(value) -> str:

    return get_label(
        value,
        SECONDARY_CATEGORY_LABELS
    )


def get_course_category_label(category) -> str:

    if not category:
        return "未分类"

    primary = category.get("primary")
    secondary = category.get("secondary")

    if not primary:
        return "未分类"

    primary_label = get_primary_category_label(
        primary
    )

    if not secondary:
        return primary_label

    secondary_label = get_secondary_category_label(
        secondary
    )

    return (
        f"{primary_label} / {secondary_label}"
    )


# ==========================================
# 20. Preparation Labels
# ==========================================

def get_preparation_status_label(value) -> str:

    return get_label(
        value,
        PREPARATION_STATUS_LABELS
    )


# ==========================================
# 21. Rule Labels
# ==========================================

def get_rule_match_type_label(value) -> str:

    return get_label(
        value,
        RULE_MATCH_TYPE_LABELS
    )


def get_impact_category_label(value) -> str:

    return get_label(
        value,
        IMPACT_CATEGORY_LABELS
    )


# ==========================================
# 22. Commonality Labels
# ==========================================

def get_commonality_status_label(value) -> str:

    return get_label(
        value,
        COMMONALITY_STATUS_LABELS
    )


# ==========================================
# 23. Filter Labels
# ==========================================

def get_filter_label(value) -> str:

    return get_label(
        value,
        FILTER_LABELS
    )


def get_search_mode_label(value) -> str:

    return get_label(
        value,
        SEARCH_MODE_LABELS
    )


# ==========================================
# 24. Boolean Labels
# ==========================================

def get_boolean_label(value) -> str:

    if value is True:
        return "是"

    if value is False:
        return "否"

    return "—"


def get_enabled_label(value) -> str:

    if value is True:
        return "已启用"

    if value is False:
        return "已禁用"

    return "—"
