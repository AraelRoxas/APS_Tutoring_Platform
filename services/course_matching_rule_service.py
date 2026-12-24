
import json

from pathlib import Path

from services.course_normalization_service import (
    generate_matching_key
)


# ==========================================
# Configuration
# ==========================================

PROJECT_ROOT = Path(__file__).resolve().parents[1]

MATCHING_RULES_FILE = (
    PROJECT_ROOT
    / "config"
    / "course_matching_rules.json"
)

MATCHING_RULES_SCHEMA_VERSION = "1.0"

SUPPORTED_MATCH_TYPES = {
    "exact",
    "contains",
    "prefix",
    "suffix"
}


# ==========================================
# Validate Matching Rules
# ==========================================

def validate_matching_rules(config: dict) -> None:

    if not isinstance(config, dict):
        raise ValueError(
            "Matching rules must be a JSON object."
        )

    if config.get("schema_version") != (
        MATCHING_RULES_SCHEMA_VERSION
    ):
        raise ValueError(
            "Unsupported matching rules schema version."
        )

    rules = config.get("rules")

    if not isinstance(rules, list):
        raise ValueError(
            "Matching rules must contain a rule list."
        )

    required_fields = {
        "rule_id",
        "rule_name",
        "enabled",
        "priority",
        "target_course_name",
        "match_type",
        "keywords",
        "exclude_keywords",
        "auto_match"
    }

    rule_ids = set()

    for rule in rules:

        if not isinstance(rule, dict):
            raise ValueError(
                "Each matching rule must be an object."
            )

        missing_fields = required_fields - rule.keys()

        if missing_fields:
            raise ValueError(
                f"Missing rule fields: {missing_fields}"
            )

        rule_id = rule["rule_id"]

        for field in [
            "rule_id",
            "rule_name",
            "target_course_name"
        ]:

            value = rule[field]

            if (
                not isinstance(value, str)
                or not value.strip()
            ):
                raise ValueError(
                    f"Invalid {field} in matching rule."
                )

        if rule_id in rule_ids:
            raise ValueError(
                f"Duplicate rule ID: {rule_id}"
            )

        rule_ids.add(rule_id)

        if type(rule["enabled"]) is not bool:
            raise ValueError(
                f"{rule_id}: Invalid enabled value."
            )

        if type(rule["auto_match"]) is not bool:
            raise ValueError(
                f"{rule_id}: Invalid auto_match value."
            )

        if type(rule["priority"]) is not int:
            raise ValueError(
                f"{rule_id}: Invalid priority."
            )

        if (
            not isinstance(rule["match_type"], str)
            or rule["match_type"]
            not in SUPPORTED_MATCH_TYPES
        ):
            raise ValueError(
                f"{rule_id}: Unsupported match type."
            )

        for field in [
            "keywords",
            "exclude_keywords"
        ]:

            values = rule[field]

            if not isinstance(values, list):
                raise ValueError(
                    f"{rule_id}: {field} must be a list."
                )

            for value in values:

                if (
                    not isinstance(value, str)
                    or not generate_matching_key(value)
                ):
                    raise ValueError(
                        f"{rule_id}: Invalid keyword."
                    )

        if not rule["keywords"]:
            raise ValueError(
                f"{rule_id}: Keywords cannot be empty."
            )

        if not generate_matching_key(
            rule["target_course_name"]
        ):
            raise ValueError(
                f"{rule_id}: Invalid target course name."
            )


# ==========================================
# Load Matching Rules
# ==========================================

def load_matching_rules() -> dict:

    from repositories.course_matching_rule_repository import (
        load_matching_rules as repository_load
    )

    return repository_load()


# ==========================================
# Get Enabled Rules
# ==========================================

def get_enabled_matching_rules(
    config: dict | None = None
) -> list:

    if config is None:
        config = load_matching_rules()

    else:
        validate_matching_rules(config)

    rules = [
        rule
        for rule in config["rules"]
        if rule["enabled"]
    ]

    return sorted(
        rules,
        key=lambda rule: (
            -rule["priority"],
            rule["rule_id"]
        )
    )


# ==========================================
# Keyword Matching
# ==========================================

def keyword_matches(
    course_key: str,
    keyword_key: str,
    match_type: str
) -> bool:

    if not course_key or not keyword_key:
        return False

    if match_type == "exact":
        return course_key == keyword_key

    if match_type == "contains":
        return keyword_key in course_key

    if match_type == "prefix":
        return course_key.startswith(keyword_key)

    if match_type == "suffix":
        return course_key.endswith(keyword_key)

    return False


# ==========================================
# Match Course Against Keyword Rules
# ==========================================

def match_course_keyword_rules(
    course_name: str,
    rules: list | None = None
) -> list:

    if rules is None:
        rules = get_enabled_matching_rules()

    course_key = generate_matching_key(
        course_name
    )

    if not course_key:
        return []

    matched_rules = []

    for rule in rules:

        if not rule["enabled"]:
            continue

        # Check exclusion keywords first.
        # Exclusions always use contains matching.

        excluded = any(
            keyword_matches(
                course_key,
                generate_matching_key(keyword),
                "contains"
            )
            for keyword in rule["exclude_keywords"]
        )

        if excluded:
            continue

        # Check positive keywords.

        matched_keywords = [
            keyword
            for keyword in rule["keywords"]
            if keyword_matches(
                course_key,
                generate_matching_key(keyword),
                rule["match_type"]
            )
        ]

        if not matched_keywords:
            continue

        matched_rules.append({
            "rule_id": rule["rule_id"],
            "rule_name": rule["rule_name"],
            "priority": rule["priority"],
            "target_course_name": (
                rule["target_course_name"]
            ),
            "matched_keywords": matched_keywords,
            "auto_match": rule["auto_match"]
        })

    return sorted(
        matched_rules,
        key=lambda rule: (
            -rule["priority"],
            rule["rule_id"]
        )
    )


# ==========================================
# Build Knowledge Base Course Index
# ==========================================

def build_rule_target_index(
    knowledge_base_courses: list
) -> dict:

    course_index = {}

    for course in knowledge_base_courses:

        course_key = generate_matching_key(
            course["course_name"]
        )

        if not course_key:
            continue

        course_index.setdefault(
            course_key,
            []
        ).append(course)

    return course_index


# ==========================================
# Resolve Keyword Course Match
# ==========================================

def resolve_keyword_course_match(
    course_name: str,
    knowledge_base_courses: list,
    rules: list | None = None,
    target_index: dict | None = None
) -> dict:

    result = {
        "course_name": course_name,
        "course_id": None,
        "status": "unmatched",
        "method": None,
        "candidates": [],
        "matched_rules": [],
        "warnings": []
    }

    matched_rules = match_course_keyword_rules(
        course_name=course_name,
        rules=rules
    )

    result["matched_rules"] = matched_rules

    if not matched_rules:
        return result

    if target_index is None:

        target_index = build_rule_target_index(
            knowledge_base_courses
        )

    candidates = {}

    # Track every distinct rule target,
    # including targets missing from the knowledge base.

    target_keys = set()

    for rule in matched_rules:

        target_name = rule["target_course_name"]

        target_key = generate_matching_key(
            target_name
        )

        target_keys.add(target_key)

        target_courses = target_index.get(
            target_key,
            []
        )

        if not target_courses:

            result["warnings"].append(
                f"Target course not found: {target_name}"
            )

            continue

        if len(target_courses) > 1:

            result["warnings"].append(
                f"Multiple target courses found: "
                f"{target_name}"
            )

        for course in target_courses:

            course_id = course["course_id"]

            if course_id not in candidates:

                candidates[course_id] = {
                    "course_id": course_id,
                    "course_name": course["course_name"],
                    "matched_name": target_name,
                    "match_type": "keyword_rule",
                    "rule_ids": [],
                    "matched_keywords": [],
                    "priority": rule["priority"],
                    "auto_match": True
                }

            candidate = candidates[course_id]

            candidate["rule_ids"].append(
                rule["rule_id"]
            )

            candidate["matched_keywords"] = list(
                dict.fromkeys(
                    candidate["matched_keywords"]
                    + rule["matched_keywords"]
                )
            )

            candidate["priority"] = max(
                candidate["priority"],
                rule["priority"]
            )

            candidate["auto_match"] = (
                candidate["auto_match"]
                and rule["auto_match"]
            )

    result["candidates"] = sorted(
        candidates.values(),
        key=lambda candidate: (
            -candidate["priority"],
            candidate["course_id"]
        )
    )

    # Rules were detected but no valid target exists.

    if not result["candidates"]:

        result["status"] = "review_required"
        result["method"] = "keyword_rule"

        return result

    # Multiple distinct rule targets require review.

    if len(target_keys) > 1:

        result["warnings"].append(
            "Multiple keyword rule targets detected."
        )

    # Any conflict or unresolved target blocks
    # automatic matching.

    if (
        len(result["candidates"]) != 1
        or result["warnings"]
    ):

        result["status"] = "review_required"
        result["method"] = "keyword_rule"

        return result

    candidate = result["candidates"][0]

    result["method"] = "keyword_rule"

    if candidate["auto_match"]:

        result["course_id"] = candidate["course_id"]
        result["status"] = "matched"

    else:

        result["status"] = "review_required"

    return result


# ==========================================
# Match Multiple Courses
# ==========================================

def match_courses_by_keyword_rules(
    course_names: list,
    knowledge_base_courses: list
) -> list:

    rules = get_enabled_matching_rules()

    target_index = build_rule_target_index(
        knowledge_base_courses
    )

    return [
        resolve_keyword_course_match(
            course_name=course_name,
            knowledge_base_courses=knowledge_base_courses,
            rules=rules,
            target_index=target_index
        )
        for course_name in course_names
    ]
