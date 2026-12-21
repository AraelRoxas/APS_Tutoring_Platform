
import json
import re
from pathlib import Path

from models.course import COURSE_CATEGORIES

from services.course_normalization_service import (
    generate_matching_key
)

from services.course_cleaning_service import (
    clean_course_name
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]

RULES_FILE = (
    PROJECT_ROOT
    / "config"
    / "course_classification_rules.json"
)

MATCH_TYPES = {
    "exact",
    "prefix",
    "suffix",
    "contains",
    "regex"
}


# ==========================================
# Load classification rules
# ==========================================

def load_classification_rules() -> dict:

    with RULES_FILE.open("r", encoding="utf-8") as file:
        config = json.load(file)

    validate_rules(config)

    return config


# ==========================================
# Validate classification rules
# ==========================================

def validate_rules(config: dict) -> None:

    if not isinstance(config, dict):
        raise ValueError("Invalid classification configuration.")

    if config.get("schema_version") != "1.0":
        raise ValueError("Unsupported rule schema version.")

    rules = config.get("rules")

    if not isinstance(rules, list):
        raise ValueError("Rules must be a list.")

    rule_ids = set()

    for rule in rules:

        if not isinstance(rule, dict):
            raise ValueError("Each rule must be an object.")

        rule_id = rule.get("rule_id")

        if not isinstance(rule_id, str) or not rule_id.strip():
            raise ValueError("Invalid rule ID.")

        if rule_id in rule_ids:
            raise ValueError(f"Duplicate rule ID: {rule_id}")

        rule_ids.add(rule_id)

        rule_name = rule.get("rule_name")

        if not isinstance(rule_name, str) or not rule_name.strip():
            raise ValueError(f"Invalid rule name: {rule_id}")

        priority = rule.get("priority")

        if type(priority) is not int or priority < 0:
            raise ValueError(f"Invalid priority: {rule_id}")

        if type(rule.get("enabled")) is not bool:
            raise ValueError(f"Invalid enabled status: {rule_id}")

        match_type = rule.get("match_type")

        if match_type not in MATCH_TYPES:
            raise ValueError(f"Invalid match type: {rule_id}")

        keywords = rule.get("keywords")
        exclude_keywords = rule.get("exclude_keywords", [])

        for values in (keywords, exclude_keywords):

            if not isinstance(values, list):
                raise ValueError(f"Invalid keyword list: {rule_id}")

            if any(
                not isinstance(value, str)
                or not generate_matching_key(value)
                for value in values
            ):
                raise ValueError(f"Invalid keyword: {rule_id}")

        if rule["enabled"] and not keywords:
            raise ValueError(f"Missing keywords: {rule_id}")

        category = rule.get("category")

        if not isinstance(category, dict):
            raise ValueError(f"Invalid category: {rule_id}")

        primary = category.get("primary")
        secondary = category.get("secondary")

        if primary not in COURSE_CATEGORIES:
            raise ValueError(f"Invalid primary category: {rule_id}")

        allowed_secondary = COURSE_CATEGORIES[primary]

        if allowed_secondary:

            if secondary not in allowed_secondary:
                raise ValueError(
                    f"Invalid secondary category: {rule_id}"
                )

        elif secondary is not None:

            raise ValueError(
                f"Secondary category must be null: {rule_id}"
            )

        if match_type == "regex":

            for keyword in keywords:
                re.compile(keyword, re.IGNORECASE)


# ==========================================
# Keyword matching
# ==========================================

def keyword_matches(
    course_name: str,
    keyword: str,
    match_type: str
) -> bool:

    if match_type == "regex":

        return bool(
            re.search(
                keyword,
                course_name,
                re.IGNORECASE
            )
        )

    name_key = generate_matching_key(course_name)
    keyword_key = generate_matching_key(keyword)

    if not keyword_key:
        return False

    if match_type == "exact":
        return name_key == keyword_key

    if match_type == "prefix":
        return name_key.startswith(keyword_key)

    if match_type == "suffix":
        return name_key.endswith(keyword_key)

    if match_type == "contains":
        return keyword_key in name_key

    raise ValueError(f"Unsupported match type: {match_type}")


# ==========================================
# Internal classification
# ==========================================

def _classify_course(
    course_name: str,
    rules: list[dict]
) -> dict:

    # Clean the name without changing the original input.
    cleaning_result = clean_course_name(course_name)

    cleaned_name = cleaning_result["base_name"]

    result = {
        "original_name": course_name,
        "cleaned_name": cleaned_name,
        "sequence": cleaning_result["sequence"],
        "status": "pending",
        "course_category": {
            "primary": None,
            "secondary": None
        },
        "rule_id": None,
        "rule_name": None,
        "matched_keyword": None,
        "match_type": None,
        "excluded_rules": []
    }

    if not cleaned_name:
        return result

    # Apply enabled rules in priority order.
    for rule in rules:

        if not rule["enabled"]:
            continue

        matched_keyword = next(
            (
                keyword
                for keyword in rule["keywords"]
                if keyword_matches(
                    cleaned_name,
                    keyword,
                    rule["match_type"]
                )
            ),
            None
        )

        if matched_keyword is None:
            continue

        # Check exclusion keywords after a positive match.
        excluded_keyword = next(
            (
                keyword
                for keyword in rule.get("exclude_keywords", [])
                if keyword_matches(
                    cleaned_name,
                    keyword,
                    "contains"
                )
            ),
            None
        )

        if excluded_keyword is not None:

            result["excluded_rules"].append({
                "rule_id": rule["rule_id"],
                "excluded_keyword": excluded_keyword
            })

            continue

        result.update({
            "status": "rule_matched",
            "course_category": dict(rule["category"]),
            "rule_id": rule["rule_id"],
            "rule_name": rule["rule_name"],
            "matched_keyword": matched_keyword,
            "match_type": rule["match_type"]
        })

        return result

    return result


# ==========================================
# Single course classification
# ==========================================

def classify_course(course_name: str) -> dict:

    config = load_classification_rules()

    rules = sorted(
        config["rules"],
        key=lambda rule: rule["priority"]
    )

    return _classify_course(course_name, rules)


# ==========================================
# Batch course classification
# ==========================================

def classify_courses(course_names: list[str]) -> list[dict]:

    if not isinstance(course_names, list):
        raise TypeError("Course names must be a list.")

    # Load and sort rules only once per batch.
    config = load_classification_rules()

    rules = sorted(
        config["rules"],
        key=lambda rule: rule["priority"]
    )

    return [
        _classify_course(course_name, rules)
        for course_name in course_names
    ]
