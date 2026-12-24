
from copy import deepcopy
import re

from repositories.course_matching_rule_repository import (
    load_matching_rules,
    save_matching_rules
)

from services.course_matching_rule_service import (
    validate_matching_rules
)

from services.course_normalization_service import (
    generate_matching_key
)


# ==========================================
# Constants
# ==========================================

EDITABLE_RULE_FIELDS = {
    "rule_name",
    "enabled",
    "priority",
    "target_course_name",
    "match_type",
    "keywords",
    "exclude_keywords",
    "auto_match"
}


# ==========================================
# Normalize Keywords
# ==========================================

def normalize_keywords(
    keywords: str | list[str]
) -> list[str]:

    if isinstance(keywords, str):

        keywords = re.split(
            r"[,，;；\n\r]+",
            keywords
        )

    if not isinstance(keywords, list):

        raise ValueError(
            "Keywords must be a string or list."
        )

    normalized_keywords = []

    existing_keys = set()

    for keyword in keywords:

        if not isinstance(keyword, str):

            raise ValueError(
                "Each keyword must be a string."
            )

        keyword = keyword.strip()

        if not keyword:
            continue

        matching_key = generate_matching_key(
            keyword
        )

        if not matching_key:
            continue

        if matching_key in existing_keys:
            continue

        existing_keys.add(matching_key)

        normalized_keywords.append(keyword)

    return normalized_keywords


# ==========================================
# Load Configuration
# ==========================================

def get_matching_rule_config() -> dict:

    return load_matching_rules()


# ==========================================
# Find Rule
# ==========================================

def get_matching_rule_by_id(
    config: dict,
    rule_id: str
) -> dict:

    for rule in config["rules"]:

        if rule["rule_id"] == rule_id:

            return deepcopy(rule)

    raise ValueError(
        f"Matching rule not found: {rule_id}"
    )


# ==========================================
# Rule Table
# ==========================================

def get_matching_rule_table(
    config: dict
) -> list[dict]:

    validate_matching_rules(config)

    rules = sorted(
        config["rules"],
        key=lambda rule: (
            -rule["priority"],
            rule["rule_id"]
        )
    )

    return [
        {
            "Rule ID": rule["rule_id"],

            "Rule Name": rule["rule_name"],

            "Target Course":
                rule["target_course_name"],

            "Priority": rule["priority"],

            "Match Type": rule["match_type"],

            "Keywords":
                len(rule["keywords"]),

            "Exclusions":
                len(rule["exclude_keywords"]),

            "Enabled": rule["enabled"],

            "Auto Match": rule["auto_match"]
        }

        for rule in rules
    ]


# ==========================================
# Update Rule
# ==========================================

def update_matching_rule(
    config: dict,
    rule_id: str,
    updates: dict
) -> dict:

    validate_matching_rules(config)

    if not isinstance(updates, dict):

        raise ValueError(
            "Rule updates must be a dictionary."
        )

    invalid_fields = (
        set(updates) - EDITABLE_RULE_FIELDS
    )

    if invalid_fields:

        raise ValueError(
            "Unsupported rule fields: "
            f"{sorted(invalid_fields)}"
        )

    candidate = deepcopy(config)

    updates = deepcopy(updates)

    for field in [
        "keywords",
        "exclude_keywords"
    ]:

        if field in updates:

            updates[field] = normalize_keywords(
                updates[field]
            )

    for field in [
        "rule_name",
        "target_course_name",
        "match_type"
    ]:

        if (
            field in updates
            and isinstance(updates[field], str)
        ):

            updates[field] = updates[field].strip()

    for rule in candidate["rules"]:

        if rule["rule_id"] != rule_id:
            continue

        rule.update(updates)

        validate_matching_rules(candidate)

        return candidate

    raise ValueError(
        f"Matching rule not found: {rule_id}"
    )


# ==========================================
# Add Keywords
# ==========================================

def add_rule_keywords(
    config: dict,
    rule_id: str,
    keywords: str | list[str],
    exclusion: bool = False
) -> dict:

    rule = get_matching_rule_by_id(
        config,
        rule_id
    )

    field = (
        "exclude_keywords"
        if exclusion
        else "keywords"
    )

    new_keywords = normalize_keywords(
        keywords
    )

    combined_keywords = normalize_keywords(
        rule[field] + new_keywords
    )

    return update_matching_rule(
        config=config,
        rule_id=rule_id,
        updates={
            field: combined_keywords
        }
    )


# ==========================================
# Remove Keywords
# ==========================================

def remove_rule_keywords(
    config: dict,
    rule_id: str,
    keywords: str | list[str],
    exclusion: bool = False
) -> dict:

    rule = get_matching_rule_by_id(
        config,
        rule_id
    )

    field = (
        "exclude_keywords"
        if exclusion
        else "keywords"
    )

    removal_keys = {
        generate_matching_key(keyword)

        for keyword in normalize_keywords(
            keywords
        )
    }

    remaining_keywords = [
        keyword

        for keyword in rule[field]

        if generate_matching_key(keyword)
        not in removal_keys
    ]

    return update_matching_rule(
        config=config,
        rule_id=rule_id,
        updates={
            field: remaining_keywords
        }
    )


# ==========================================
# Allocate Rule ID
# ==========================================

def allocate_matching_rule_id(
    config: dict
) -> str:

    numbers = []

    for rule in config["rules"]:

        match = re.fullmatch(
            r"M(\d+)",
            rule["rule_id"]
        )

        if match:

            numbers.append(
                int(match.group(1))
            )

    next_number = max(
        numbers,
        default=0
    ) + 1

    return f"M{next_number:03d}"


# ==========================================
# Create Rule
# ==========================================

def create_matching_rule(
    config: dict,
    rule_name: str,
    target_course_name: str,
    keywords: str | list[str],
    exclude_keywords: str | list[str] | None = None,
    priority: int = 0,
    match_type: str = "contains",
    enabled: bool = True,
    auto_match: bool = False
) -> dict:

    validate_matching_rules(config)

    candidate = deepcopy(config)

    rule = {
        "rule_id": allocate_matching_rule_id(
            candidate
        ),

        "rule_name": rule_name.strip(),

        "enabled": enabled,

        "priority": priority,

        "target_course_name":
            target_course_name.strip(),

        "match_type": match_type,

        "keywords": normalize_keywords(
            keywords
        ),

        "exclude_keywords": normalize_keywords(
            exclude_keywords
            if exclude_keywords is not None
            else []
        ),

        "auto_match": auto_match
    }

    candidate["rules"].append(rule)

    validate_matching_rules(candidate)

    return candidate


# ==========================================
# Delete Rule
# ==========================================

def delete_matching_rule(
    config: dict,
    rule_id: str
) -> dict:

    validate_matching_rules(config)

    get_matching_rule_by_id(
        config,
        rule_id
    )

    candidate = deepcopy(config)

    candidate["rules"] = [
        rule

        for rule in candidate["rules"]

        if rule["rule_id"] != rule_id
    ]

    validate_matching_rules(candidate)

    return candidate


# ==========================================
# Detect Configuration Warnings
# ==========================================

def get_matching_rule_warnings(
    config: dict
) -> list[dict]:

    validate_matching_rules(config)

    warnings = []

    keyword_index = {}

    for rule in config["rules"]:

        if not rule["enabled"]:
            continue

        positive_keys = {
            generate_matching_key(keyword)
            for keyword in rule["keywords"]
        }

        exclusion_keys = {
            generate_matching_key(keyword)
            for keyword in rule["exclude_keywords"]
        }

        # Same keyword in inclusion and exclusion

        for key in sorted(
            positive_keys & exclusion_keys
        ):

            warnings.append({
                "type": "keyword_exclusion_conflict",

                "rule_ids": [
                    rule["rule_id"]
                ],

                "keyword": key,

                "message":
                    "Keyword also exists in "
                    "exclusion keywords."
            })

        # Same keyword in multiple rules

        for keyword in rule["keywords"]:

            key = generate_matching_key(
                keyword
            )

            keyword_index.setdefault(
                key,
                []
            ).append(rule)

    for key, rules in keyword_index.items():

        rule_ids = sorted({
            rule["rule_id"]
            for rule in rules
        })

        target_keys = {
            generate_matching_key(
                rule["target_course_name"]
            )
            for rule in rules
        }

        if len(target_keys) > 1:

            warnings.append({
                "type": "shared_keyword",

                "rule_ids": rule_ids,

                "keyword": key,

                "message":
                    "Keyword is shared by rules "
                    "with different target courses."
            })

    return warnings


# ==========================================
# Validate Rule Targets
# ==========================================

def validate_matching_rule_targets(
    config: dict,
    knowledge_base_courses: list[dict]
):

    validate_matching_rules(config)

    from services.special_course_service import (
        get_excluded_course_ids
    )

    excluded_ids = get_excluded_course_ids(
        purpose="semantic_matching"
    )

    target_index = {}

    for course in knowledge_base_courses:

        if course["course_id"] in excluded_ids:
            continue

        key = generate_matching_key(
            course["course_name"]
        )

        target_index.setdefault(
            key,
            []
        ).append(course)

    for rule in config["rules"]:

        if not rule["enabled"]:
            continue

        key = generate_matching_key(
            rule["target_course_name"]
        )

        targets = target_index.get(
            key,
            []
        )

        if len(targets) != 1:

            raise ValueError(
                f"Rule {rule['rule_id']} must "
                "reference exactly one eligible "
                "knowledge base course: "
                f"{rule['target_course_name']}"
            )


# ==========================================
# Save Configuration
# ==========================================

def save_matching_rule_config(
    config: dict,
    expected_config: dict,
    knowledge_base_courses: list[dict]
) -> dict:

    validate_matching_rules(config)

    validate_matching_rule_targets(
        config,
        knowledge_base_courses
    )

    return save_matching_rules(
        config=config,
        expected_config=expected_config
    )
