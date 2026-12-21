
import json
import re

from pathlib import Path
from functools import lru_cache

from services.course_normalization_service import (
    normalize_course_name,
    generate_matching_key
)


# ==========================================
# Configuration
# ==========================================

PROJECT_ROOT = Path(__file__).resolve().parents[1]

RULES_FILE = (
    PROJECT_ROOT
    / "config"
    / "course_cleaning_rules.json"
)


# ==========================================
# Load Cleaning Rules
# ==========================================

@lru_cache(maxsize=1)
def load_cleaning_rules() -> dict:

    with RULES_FILE.open(
        "r",
        encoding="utf-8"
    ) as file:

        rules = json.load(file)

    if rules.get("schema_version") != "1.0":

        raise ValueError(
            "Unsupported cleaning rules version."
        )

    return rules


# ==========================================
# Parse Course Sequence
# ==========================================

def parse_sequence(
    token: str,
    rules: dict
) -> int | None:

    token = token.strip()

    sequence_rules = rules["sequence"]

    number = None

    if re.fullmatch(r"[0-9]+", token):

        number = int(token)

    elif token in sequence_rules["chinese_numbers"]:

        number = sequence_rules[
            "chinese_numbers"
        ][token]

    elif token.upper() in sequence_rules["roman_numbers"]:

        number = sequence_rules[
            "roman_numbers"
        ][token.upper()]

    if number is None:

        return None

    if not 1 <= number <= sequence_rules["max_value"]:

        return None

    return number


# ==========================================
# Check Protected Course Name
# ==========================================

def is_protected_course(
    course_name: str,
    rules: dict
) -> bool:

    matching_key = generate_matching_key(
        course_name
    )

    return any(

        generate_matching_key(keyword)
        in matching_key

        for keyword in rules["protected_keywords"]
    )


# ==========================================
# Extract Course Sequence
# ==========================================

def extract_sequence(
    course_name: str,
    rules: dict
) -> tuple[str, int | None, list]:

    """
    Extract a trailing course sequence.

    Preserve technical versions and
    meaningful course name components.
    """

    # Step 1: Check bracketed sequence
    match = re.search(
        r"\(\s*([^()]*)\s*\)$",
        course_name
    )

    if match:

        sequence = parse_sequence(
            match.group(1),
            rules
        )

        base_name = course_name[
            :match.start()
        ].strip()

        if sequence is not None and base_name:

            return (
                base_name,
                sequence,
                [match.group(0)]
            )

    # Step 2: Protect technical course names
    if is_protected_course(
        course_name,
        rules
    ):

        return course_name, None, []

    # Step 3: Check unbracketed sequence
    patterns = [

        # Arabic numbers after Chinese characters
        # or course levels such as A and B
        r"(?<=[\u4e00-\u9fffA-D])\s*([0-9]+)$",

        # Roman numbers after Chinese characters
        r"(?<=[\u4e00-\u9fff])\s*([IVXivx]+)$",

        # Chinese numbers
        r"(?<=[\u4e00-\u9fff])"
        r"([一二三四五六七八九十]+)$"
    ]

    for pattern in patterns:

        match = re.search(
            pattern,
            course_name
        )

        if not match:

            continue

        sequence = parse_sequence(
            match.group(1),
            rules
        )

        if sequence is None:

            continue

        base_name = course_name[
            :match.start()
        ].strip()

        if not base_name:

            continue

        return (
            base_name,
            sequence,
            [match.group(1)]
        )

    return course_name, None, []


# ==========================================
# Clean Single Course Name
# ==========================================

def clean_course_name(
    course_name: str | None
) -> dict:

    rules = load_cleaning_rules()

    normalized_name = normalize_course_name(
        course_name
    )

    base_name, sequence, removed_tokens = (
        extract_sequence(
            normalized_name,
            rules
        )
    )

    warnings = []

    if not base_name:

        warnings.append(
            "Empty course name."
        )

    # Flag potentially ambiguous sequence extraction
    if sequence is not None:

        warnings.append(
            "Course sequence extracted; "
            "course equivalence requires confirmation."
        )

    return {

        "original_name": course_name,

        "normalized_name": normalized_name,

        "base_name": base_name,

        "matching_key": generate_matching_key(
            base_name
        ),

        "sequence": sequence,

        "removed_tokens": removed_tokens,

        "warnings": warnings,

        "is_changed": (
            course_name != base_name
        )
    }


# ==========================================
# Batch Course Cleaning
# ==========================================

def clean_course_names(
    course_names: list[str]
) -> list[dict]:

    if not isinstance(course_names, list):

        raise TypeError(
            "Course names must be provided as a list."
        )

    return [

        clean_course_name(course_name)

        for course_name in course_names
    ]


# ==========================================
# Manual Test
# ==========================================

if __name__ == "__main__":

    test_courses = [

        "高等数学1",
        "高等数学 II",
        "高等数学（四）",
        "高等数学A(一)",
        "高等数学B2",
        "Python 3",
        "HTML5",
        "数字电路实验2"
    ]

    results = clean_course_names(
        test_courses
    )

    print(
        json.dumps(
            results,
            ensure_ascii=False,
            indent=4
        )
    )
