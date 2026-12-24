
from copy import deepcopy

import pytest

from services.course_matching_rule_service import (
    load_matching_rules,
    validate_matching_rules,
    get_enabled_matching_rules,
    match_course_keyword_rules,
    build_rule_target_index,
    resolve_keyword_course_match
)

from services.course_alias_service import (
    build_alias_index
)

from services.transcript_matching_service import (
    resolve_course_match_with_rules
)


# ==========================================
# Test Fixtures
# ==========================================

@pytest.fixture
def keyword_rules():

    return get_enabled_matching_rules()


@pytest.fixture
def knowledge_base_courses():

    course_names = [
        "中国特色课程",
        "大学生基础教育课程",
        "体育",
        "英语相关",
        "德语相关",
        "德国相关",
        "高等数学",
        "数字电路实验"
    ]

    return [
        {
            "course_id": f"C{index:06d}",
            "course_name": name,
            "course_name_en": None,
            "aliases": [],
            "verified_aliases": []
        }
        for index, name in enumerate(
            course_names,
            start=1
        )
    ]


# ==========================================
# Configuration Validation
# ==========================================

def test_matching_rules_configuration():

    config = load_matching_rules()

    validate_matching_rules(config)

    assert config["schema_version"] == "1.0"


def test_required_rules_exist(keyword_rules):

    rule_ids = {
        rule["rule_id"]
        for rule in keyword_rules
    }

    assert {
        "M001",
        "M002",
        "M003",
        "M004",
        "M005",
        "M006"
    }.issubset(rule_ids)


# ==========================================
# Keyword Recognition
# ==========================================

@pytest.mark.parametrize(
    "course_name, expected_rule",
    [
        ("毛泽东思想概论", "M001"),
        ("中国近现代史纲要", "M001"),
        ("军事理论", "M001"),

        ("大学生心理健康教育", "M002"),
        ("大学生职业生涯规划", "M002"),

        ("篮球运动基础", "M003"),
        ("体育选修课", "M003"),
        ("游泳基础", "M003"),

        ("大学英语4", "M004"),
        ("English Writing", "M004"),

        ("基础德语Ⅱ", "M005"),

        ("德国文化概论", "M006")
    ]
)
def test_keyword_recognition(
    course_name,
    expected_rule,
    keyword_rules
):

    results = match_course_keyword_rules(
        course_name=course_name,
        rules=keyword_rules
    )

    matched_rule_ids = {
        result["rule_id"]
        for result in results
    }

    assert expected_rule in matched_rule_ids


# ==========================================
# Exclusion Keywords
# ==========================================

@pytest.mark.parametrize(
    "course_name, excluded_rule",
    [
        ("体育产业管理", "M003"),
        ("体育经济学", "M003"),
        ("体育心理学", "M003"),
        ("英语语言学", "M004"),
        ("德语文学", "M005")
    ]
)
def test_exclusion_keywords(
    course_name,
    excluded_rule,
    keyword_rules
):

    results = match_course_keyword_rules(
        course_name=course_name,
        rules=keyword_rules
    )

    assert excluded_rule not in {
        result["rule_id"]
        for result in results
    }


# ==========================================
# Unrelated Courses
# ==========================================

@pytest.mark.parametrize(
    "course_name",
    [
        "数字电路实验",
        "自动控制原理",
        "计算机网络",
        "机械设计基础",
        "高等数学"
    ]
)
def test_unrelated_courses(
    course_name,
    keyword_rules
):

    results = match_course_keyword_rules(
        course_name=course_name,
        rules=keyword_rules
    )

    assert results == []


# ==========================================
# Rule Priority
# ==========================================

def test_rule_priority(keyword_rules):

    priorities = [
        rule["priority"]
        for rule in keyword_rules
    ]

    assert priorities == sorted(
        priorities,
        reverse=True
    )


# ==========================================
# Target Course Index
# ==========================================

def test_target_course_index(
    knowledge_base_courses
):

    target_index = build_rule_target_index(
        knowledge_base_courses
    )

    assert "体育" in target_index

    assert len(target_index["体育"]) == 1

    assert (
        target_index["体育"][0]["course_id"]
        == "C000003"
    )


# ==========================================
# Review Required
# ==========================================

def test_keyword_review_required(
    keyword_rules,
    knowledge_base_courses
):

    rules = deepcopy(keyword_rules)

    for rule in rules:
        rule["auto_match"] = False

    result = resolve_keyword_course_match(
        course_name="篮球运动基础",
        knowledge_base_courses=knowledge_base_courses,
        rules=rules
    )

    assert result["status"] == "review_required"

    assert result["method"] == "keyword_rule"

    assert result["course_id"] is None

    assert len(result["candidates"]) == 1

    assert (
        result["candidates"][0]["course_name"]
        == "体育"
    )


# ==========================================
# Automatic Matching
# ==========================================

def test_keyword_auto_matching(
    keyword_rules,
    knowledge_base_courses
):

    rules = deepcopy(keyword_rules)

    for rule in rules:

        if rule["rule_id"] == "M003":
            rule["auto_match"] = True

    result = resolve_keyword_course_match(
        course_name="篮球运动基础",
        knowledge_base_courses=knowledge_base_courses,
        rules=rules
    )

    assert result["status"] == "matched"

    assert result["method"] == "keyword_rule"

    assert result["course_id"] == "C000003"


# ==========================================
# Missing Target Course
# ==========================================

def test_missing_target_course(keyword_rules):

    result = resolve_keyword_course_match(
        course_name="篮球运动基础",
        knowledge_base_courses=[],
        rules=keyword_rules
    )

    assert result["status"] == "review_required"

    assert result["course_id"] is None

    assert result["candidates"] == []

    assert result["warnings"]


# ==========================================
# Duplicate Target Courses
# ==========================================

def test_duplicate_target_courses(
    keyword_rules,
    knowledge_base_courses
):

    courses = deepcopy(knowledge_base_courses)

    courses.append({
        "course_id": "C999999",
        "course_name": "体育",
        "aliases": [],
        "verified_aliases": []
    })

    result = resolve_keyword_course_match(
        course_name="篮球运动基础",
        knowledge_base_courses=courses,
        rules=keyword_rules
    )

    assert result["status"] == "review_required"

    assert result["course_id"] is None

    assert result["warnings"]


# ==========================================
# Multiple Rule Conflict
# ==========================================

def test_multiple_rule_conflict(
    keyword_rules,
    knowledge_base_courses
):

    rules = deepcopy(keyword_rules)

    for rule in rules:
        rule["auto_match"] = True

    result = resolve_keyword_course_match(
        course_name="德国大学英语",
        knowledge_base_courses=knowledge_base_courses,
        rules=rules
    )

    assert result["status"] == "review_required"

    assert result["course_id"] is None

    assert len(result["candidates"]) == 2

    assert result["warnings"]


# ==========================================
# Disabled Rule
# ==========================================

def test_disabled_rule(
    keyword_rules,
    knowledge_base_courses
):

    rules = deepcopy(keyword_rules)

    for rule in rules:

        if rule["rule_id"] == "M003":
            rule["enabled"] = False

    result = resolve_keyword_course_match(
        course_name="篮球运动基础",
        knowledge_base_courses=knowledge_base_courses,
        rules=rules
    )

    assert result["status"] == "unmatched"

    assert result["course_id"] is None


# ==========================================
# Exact Matching Priority
# ==========================================

def test_exact_matching_priority(
    keyword_rules,
    knowledge_base_courses
):

    courses = deepcopy(knowledge_base_courses)

    courses.append({
        "course_id": "C000100",
        "course_name": "篮球运动基础",
        "aliases": [],
        "verified_aliases": []
    })

    alias_index = build_alias_index(courses)

    result = resolve_course_match_with_rules(
        course_name="篮球运动基础",
        alias_index=alias_index,
        knowledge_base_courses=courses,
        keyword_rules=keyword_rules,
        rule_target_index=build_rule_target_index(
            courses
        )
    )

    assert result["status"] == "matched"

    assert result["method"] == "canonical"

    assert result["course_id"] == "C000100"


# ==========================================
# Sequence Cleaning Priority
# ==========================================

def test_sequence_cleaning_priority(
    keyword_rules,
    knowledge_base_courses
):

    alias_index = build_alias_index(
        knowledge_base_courses
    )

    result = resolve_course_match_with_rules(
        course_name="高等数学1",
        alias_index=alias_index,
        knowledge_base_courses=knowledge_base_courses,
        keyword_rules=keyword_rules
    )

    assert result["status"] == "matched"

    assert result["method"] == "sequence_cleaned"

    assert result["course_id"] == "C000007"


# ==========================================
# Keyword Matching Fallback
# ==========================================

def test_keyword_matching_fallback(
    keyword_rules,
    knowledge_base_courses
):

    rules = deepcopy(keyword_rules)

    for rule in rules:
        rule["auto_match"] = False

    alias_index = build_alias_index(
        knowledge_base_courses
    )

    result = resolve_course_match_with_rules(
        course_name="篮球运动基础",
        alias_index=alias_index,
        knowledge_base_courses=knowledge_base_courses,
        keyword_rules=rules
    )

    assert result["status"] == "review_required"

    assert result["method"] == "keyword_rule"

    assert (
        result["candidates"][0]["course_name"]
        == "体育"
    )
