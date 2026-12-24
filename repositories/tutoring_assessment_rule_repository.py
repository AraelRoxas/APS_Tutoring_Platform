
import json
import re
import math

from copy import deepcopy
from pathlib import Path
from threading import RLock

from models.tutoring_session import (
    FEEDBACK_SCORE_FIELDS,
    FEEDBACK_SCORE_RANGES,
)

from repositories.student_repository import (
    write_student_json,
)


# ==========================================
# Constants
# ==========================================

PROJECT_ROOT = Path(__file__).resolve().parents[1]

ASSESSMENT_RULES_PATH = (
    PROJECT_ROOT
    / "config"
    / "tutoring_assessment_rules.json"
)

ASSESSMENT_RULES_VERSIONS_DIR = (
    PROJECT_ROOT
    / "data"
    / "tutoring_assessment_rules"
    / "versions"
)

ASSESSMENT_RULES_SCHEMA_VERSION = "1.0"

ASSESSMENT_RULES_LOCK = RLock()

RULES_VERSION_PATTERN = re.compile(
    r"(?:0|[1-9]\d*)"
    r"\.(?:0|[1-9]\d*)"
    r"(?:\.(?:0|[1-9]\d*))?"
)


# ==========================================
# Validation Helpers
# ==========================================

def validate_required_fields(
    data: dict,
    fields: tuple,
    context: str
) -> None:

    if not isinstance(data, dict):

        raise ValueError(
            f"{context} must be a dictionary."
        )

    for field in fields:

        if field not in data:

            raise ValueError(
                f"Missing field: {context}.{field}"
            )


def validate_nonempty_text(
    value,
    field: str
) -> None:

    if (
        not isinstance(value, str)
        or not value.strip()
    ):

        raise ValueError(
            f"{field} must be a non-empty string."
        )


def validate_fixed_values(
    data: dict,
    expected_values: dict,
    context: str
) -> None:

    validate_required_fields(
        data,
        tuple(expected_values),
        context
    )

    for field, expected in expected_values.items():

        actual = data[field]

        if (
            type(actual) is not type(expected)
            or actual != expected
        ):

            raise ValueError(
                f"Invalid value for "
                f"{context}.{field}."
            )


# ==========================================
# Validate Rules Version
# ==========================================

def validate_rules_version(
    version: str
) -> None:

    if (
        not isinstance(version, str)
        or not RULES_VERSION_PATTERN.fullmatch(
            version
        )
    ):

        raise ValueError(
            "Invalid assessment rules version."
        )


def get_rules_version_sort_key(
    version: str
) -> tuple:

    validate_rules_version(version)

    parts = [
        int(part)
        for part in version.split(".")
    ]

    while len(parts) < 3:

        parts.append(0)

    return tuple(parts)


# ==========================================
# Validate Repository Path
# ==========================================

def validate_rules_path(
    path: Path
) -> Path:

    if not path.resolve().is_relative_to(
        PROJECT_ROOT.resolve()
    ):

        raise ValueError(
            "Assessment rules path is outside "
            "the project directory."
        )

    current = path

    while current != PROJECT_ROOT:

        if current.is_symlink():

            raise ValueError(
                "Symbolic links are not allowed "
                "in assessment rules storage."
            )

        if current == current.parent:

            raise ValueError(
                "Invalid assessment rules path."
            )

        current = current.parent

    return path


# ==========================================
# Validate Scoring Dimension
# ==========================================

def validate_scoring_dimension(
    dimension: dict
) -> None:

    validate_required_fields(
        dimension,
        (
            "field",
            "name",
            "name_en",
            "company_label",
            "description",
            "assessment_method",
            "allowed_scores",
            "weight",
            "criteria",
        ),
        "dimension"
    )

    field = dimension["field"]

    if field not in FEEDBACK_SCORE_FIELDS:

        raise ValueError(
            f"Unsupported scoring dimension: "
            f"{field}"
        )

    for text_field in (
        "name",
        "name_en",
        "company_label",
        "description",
    ):

        validate_nonempty_text(
            dimension[text_field],
            f"{field}.{text_field}"
        )

    # Validate assessment method.

    expected_method = (
        "automatic_with_manual_override"
        if field == "basic_knowledge"
        else "manual"
    )

    if (
        dimension["assessment_method"]
        != expected_method
    ):

        raise ValueError(
            f"Invalid assessment method: {field}"
        )

    # Validate allowed scores.

    minimum, maximum = (
        FEEDBACK_SCORE_RANGES[field]
    )

    expected_scores = list(
        range(minimum, maximum + 1)
    )

    allowed_scores = dimension[
        "allowed_scores"
    ]

    if (
        not isinstance(allowed_scores, list)
        or any(
            type(score) is not int
            for score in allowed_scores
        )
        or allowed_scores != expected_scores
    ):

        raise ValueError(
            f"Invalid allowed scores: {field}"
        )

    # Validate dimension weight.

    weight = dimension["weight"]

    if (
        type(weight) not in (int, float)
        or not math.isfinite(weight)
        or weight <= 0
        or weight > 100
    ):

        raise ValueError(
            f"Invalid scoring weight: {field}"
        )

    # Validate scoring criteria.

    criteria = dimension["criteria"]

    if not isinstance(criteria, list):

        raise ValueError(
            f"Invalid scoring criteria: {field}"
        )

    criterion_scores = []

    for criterion in criteria:

        validate_required_fields(
            criterion,
            (
                "score",
                "label",
                "description",
            ),
            f"{field}.criterion"
        )

        score = criterion["score"]

        if (
            type(score) is not int
            or score not in expected_scores
        ):

            raise ValueError(
                f"Invalid criterion score: {field}"
            )

        validate_nonempty_text(
            criterion["label"],
            f"{field}.criterion.label"
        )

        validate_nonempty_text(
            criterion["description"],
            f"{field}.criterion.description"
        )

        criterion_scores.append(score)

    if criterion_scores != expected_scores:

        raise ValueError(
            f"Scoring criteria must cover every "
            f"allowed score exactly once: {field}"
        )

    # Validate knowledge analysis sources.

    if field == "knowledge_analysis":

        validate_required_fields(
            dimension,
            ("assessment_sources",),
            field
        )

        expected_sources = [
            "comprehensive_question",
            "knowledge_comparison",
            "mind_map_presentation",
        ]

        if (
            dimension["assessment_sources"]
            != expected_sources
        ):

            raise ValueError(
                "Invalid knowledge analysis "
                "assessment sources."
            )


# ==========================================
# Validate Knowledge Scoring
# ==========================================

def validate_knowledge_scoring(
    rules: dict
) -> None:

    validate_fixed_values(
        rules,
        {
            "enabled": True,
            "source": "knowledge_assessments",
            "score_field": "knowledge_score",
            "scope": "current_session",
            "group_by": [
                "course_no",
                "course_id",
                "topic",
                "knowledge_point",
            ],
            "duplicate_strategy": (
                "latest_assessment"
            ),
            "aggregation": "arithmetic_mean",
            "rounding": "half_up",
            "exclude_unassessed": True,
            "empty_result": None,
            "allow_manual_override": True,
            "require_override_reason": True,
        },
        "knowledge_scoring"
    )

    validate_required_fields(
        rules,
        ("minimum_sample_count",),
        "knowledge_scoring"
    )

    minimum_sample_count = rules[
        "minimum_sample_count"
    ]

    if (
        type(minimum_sample_count) is not int
        or minimum_sample_count < 1
    ):

        raise ValueError(
            "Invalid minimum knowledge "
            "assessment sample count."
        )


# ==========================================
# Validate Language Scoring
# ==========================================


def validate_language_scoring(
    rules: dict
) -> None:

    # Validate fixed language settings.

    validate_fixed_values(
        rules,
        {
            "assessment_language": (
                "student_target_language"
            ),
            "supported_languages": [
                "en",
                "de",
            ],
        },
        "language_scoring"
    )

    # Validate configurable language settings.

    for field in (
        "require_actual_language_performance",
        "allow_score_without_observation",
    ):

        if type(rules.get(field)) is not bool:

            raise ValueError(
                f"Invalid value for "
                f"language_scoring.{field}."
            )



# ==========================================
# Validate Overall Scoring
# ==========================================

def validate_overall_scoring(
    rules: dict
) -> None:

    validate_fixed_values(
        rules,
        {
            "enabled": True,
            "method": "weighted_normalized_sum",
            "maximum_score": 100,
            "rounding": "half_up",
            "require_all_dimensions": True,
            "allow_manual_override": True,
            "require_override_reason": True,
            "require_teacher_confirmation": True,
        },
        "overall_scoring"
    )


# ==========================================
# Validate Completion Rules
# ==========================================

def validate_completion_rules(
    rules: dict
) -> None:

    validate_fixed_values(
        rules,
        {
            "require_all_scores": True,
            "require_overall_score": True,
            "require_recommendations": True,
            "require_phase_evaluation": True,
            "require_incomplete_phase_comment": True,
        },
        "completion_rules"
    )


# ==========================================
# Validate Complete Assessment Rules
# ==========================================

def validate_tutoring_assessment_rules(
    rules: dict
) -> bool:

    validate_required_fields(
        rules,
        (
            "schema_version",
            "rules_version",
            "name",
            "name_en",
            "visibility",
            "dimensions",
            "knowledge_scoring",
            "language_scoring",
            "overall_scoring",
            "completion_rules",
        ),
        "assessment_rules"
    )

    if (
        rules["schema_version"]
        != ASSESSMENT_RULES_SCHEMA_VERSION
    ):

        raise ValueError(
            "Unsupported assessment rules "
            "schema version."
        )

    validate_rules_version(
        rules["rules_version"]
    )

    validate_nonempty_text(
        rules["name"],
        "name"
    )

    validate_nonempty_text(
        rules["name_en"],
        "name_en"
    )

    # Assessment rules are teacher-only.

    if rules["visibility"] != "teacher_only":

        raise ValueError(
            "Assessment rules must be teacher-only."
        )

    dimensions = rules["dimensions"]

    if not isinstance(dimensions, list):

        raise ValueError(
            "Invalid scoring dimensions."
        )

    fields = []

    total_weight = 0

    for dimension in dimensions:

        validate_scoring_dimension(
            dimension
        )

        fields.append(
            dimension["field"]
        )

        total_weight += dimension["weight"]

    # All six dimensions must exist
    # in the defined order.

    if fields != list(FEEDBACK_SCORE_FIELDS):

        raise ValueError(
            "Scoring dimensions do not match "
            "the tutoring session model."
        )

    if not math.isclose(
        total_weight,
        100,
        rel_tol=0,
        abs_tol=1e-8
    ):

        raise ValueError(
            "Total scoring weight must equal 100."
        )

    validate_knowledge_scoring(
        rules["knowledge_scoring"]
    )

    validate_language_scoring(
        rules["language_scoring"]
    )

    validate_overall_scoring(
        rules["overall_scoring"]
    )

    validate_completion_rules(
        rules["completion_rules"]
    )

    # Reject invalid JSON numeric values.

    json.dumps(
        rules,
        ensure_ascii=False,
        allow_nan=False
    )

    return True


# ==========================================
# Get Historical Rules Path
# ==========================================

def get_assessment_rules_version_path(
    rules_version: str
) -> Path:

    validate_rules_version(
        rules_version
    )

    path = (
        ASSESSMENT_RULES_VERSIONS_DIR
        / f"{rules_version}.json"
    )

    return validate_rules_path(path)


# ==========================================
# Read Assessment Rules JSON
# ==========================================

def read_assessment_rules_json(
    path: Path
) -> dict:

    validate_rules_path(path)

    with path.open(
        "r",
        encoding="utf-8"
    ) as file:

        rules = json.load(file)

    validate_tutoring_assessment_rules(
        rules
    )

    return rules


# ==========================================
# Load Current Assessment Rules
# ==========================================

def load_tutoring_assessment_rules() -> dict:

    with ASSESSMENT_RULES_LOCK:

        path = validate_rules_path(
            ASSESSMENT_RULES_PATH
        )

        if not path.is_file():

            raise FileNotFoundError(
                "Tutoring assessment rules "
                "configuration does not exist."
            )

        return read_assessment_rules_json(
            path
        )


# ==========================================
# Load Historical Assessment Rules
# ==========================================

def load_tutoring_assessment_rules_version(
    rules_version: str
) -> dict | None:

    with ASSESSMENT_RULES_LOCK:

        path = (
            get_assessment_rules_version_path(
                rules_version
            )
        )

        if not path.exists():

            return None

        rules = read_assessment_rules_json(
            path
        )

        if rules["rules_version"] != rules_version:

            raise ValueError(
                "Assessment rules version does "
                "not match its filename."
            )

        return rules


# ==========================================
# List Historical Rules Versions
# ==========================================

def list_tutoring_assessment_rules_versions(
) -> list[str]:

    with ASSESSMENT_RULES_LOCK:

        versions_dir = validate_rules_path(
            ASSESSMENT_RULES_VERSIONS_DIR
        )

        if not versions_dir.exists():

            return []

        versions = []

        for path in versions_dir.iterdir():

            if path.suffix != ".json":

                continue

            version = path.stem

            validate_rules_version(
                version
            )

            rules = (
                load_tutoring_assessment_rules_version(
                    version
                )
            )

            if rules is None:

                raise FileNotFoundError(
                    "Assessment rules archive "
                    "is missing."
                )

            versions.append(version)

        return sorted(
            versions,
            key=get_rules_version_sort_key
        )


# ==========================================
# Archive Assessment Rules
# ==========================================

def archive_tutoring_assessment_rules(
    rules: dict
) -> Path:

    with ASSESSMENT_RULES_LOCK:

        candidate = deepcopy(rules)

        validate_tutoring_assessment_rules(
            candidate
        )

        rules_version = candidate[
            "rules_version"
        ]

        path = (
            get_assessment_rules_version_path(
                rules_version
            )
        )

        # Prevent overwriting historical rules.

        if path.exists():

            existing = (
                load_tutoring_assessment_rules_version(
                    rules_version
                )
            )

            if existing != candidate:

                raise FileExistsError(
                    "Assessment rules version "
                    "already exists with "
                    "different content."
                )

            return path

        # Prevent equivalent version numbers.

        candidate_key = (
            get_rules_version_sort_key(
                rules_version
            )
        )

        for version in (
            list_tutoring_assessment_rules_versions()
        ):

            if (
                get_rules_version_sort_key(version)
                == candidate_key
            ):

                raise ValueError(
                    "An equivalent assessment "
                    "rules version already exists."
                )

        path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        write_student_json(
            path,
            candidate
        )

        return path

# ==========================================
# Resolve Assessment Rules Version
# ==========================================

def resolve_assessment_rules_version(
    rules: dict
) -> dict:

    with ASSESSMENT_RULES_LOCK:

        candidate = deepcopy(rules)

        validate_tutoring_assessment_rules(candidate)

        versions = list_tutoring_assessment_rules_versions()

        # Compare content without version number.

        candidate_content = deepcopy(candidate)
        candidate_content.pop("rules_version", None)

        # Reuse an existing version with identical content.

        for version in reversed(versions):

            existing = load_tutoring_assessment_rules_version(
                version
            )

            if existing is None:
                continue

            existing_content = deepcopy(existing)
            existing_content.pop("rules_version", None)

            if existing_content == candidate_content:
                return existing

        # Automatically assign a new version.

        if versions:

            latest_version = max(
                versions,
                key=get_rules_version_sort_key
            )

            major, minor, patch = (
                get_rules_version_sort_key(latest_version)
            )

            candidate["rules_version"] = (
                f"{major}.{minor}.{patch + 1}"
            )

        archive_tutoring_assessment_rules(candidate)

        return candidate

# ==========================================
# Get Rules for New Tutoring Session
# ==========================================

def get_current_session_assessment_rules(
) -> dict:

    with ASSESSMENT_RULES_LOCK:

        rules = load_tutoring_assessment_rules()

        resolved_rules = resolve_assessment_rules_version(
            rules
        )

        # Synchronize the current configuration.

        if resolved_rules != rules:

            path = validate_rules_path(
                ASSESSMENT_RULES_PATH
            )

            write_student_json(
                path,
                resolved_rules
            )

        return resolved_rules


# ==========================================
# Get Rules for Existing Tutoring Session
# ==========================================

def get_session_assessment_rules(
    session: dict
) -> dict:

    with ASSESSMENT_RULES_LOCK:

        metadata = session.get(
            "assessment_metadata"
        )

        if not isinstance(metadata, dict):

            raise ValueError(
                "Session assessment metadata "
                "is missing."
            )

        rules_version = metadata.get(
            "rules_version"
        )

        if rules_version is None:

            raise ValueError(
                "No assessment rules version "
                "is bound to this session."
            )

        rules = (
            load_tutoring_assessment_rules_version(
                rules_version
            )
        )

        if rules is None:

            raise FileNotFoundError(
                f"Assessment rules version "
                f"{rules_version} does not exist."
            )

        return rules


# ==========================================
# Save Current Assessment Rules
# ==========================================

def save_tutoring_assessment_rules(
    rules: dict,
    expected_rules: dict
) -> dict:

    with ASSESSMENT_RULES_LOCK:

        candidate = deepcopy(rules)

        validate_tutoring_assessment_rules(candidate)

        existing = load_tutoring_assessment_rules()

        # Prevent stale configuration updates.

        if existing != expected_rules:

            raise RuntimeError(
                "Assessment rules have changed. "
                "Reload them before saving."
            )

        # Preserve the previous rules.

        resolve_assessment_rules_version(existing)

        # Automatically resolve the new version.

        candidate = resolve_assessment_rules_version(
            candidate
        )

        if candidate == existing:
            return existing

        path = validate_rules_path(
            ASSESSMENT_RULES_PATH
        )

        write_student_json(
            path,
            candidate
        )

        return candidate

# ==========================================
# Get Scoring Dimension
# ==========================================

def get_scoring_dimension(
    rules: dict,
    field: str
) -> dict:

    validate_tutoring_assessment_rules(
        rules
    )

    for dimension in rules["dimensions"]:

        if dimension["field"] == field:

            return deepcopy(dimension)

    raise ValueError(
        f"Unknown scoring dimension: {field}"
    )


# ==========================================
# Get Score Criterion
# ==========================================

def get_score_criterion(
    rules: dict,
    field: str,
    score: int
) -> dict:

    dimension = get_scoring_dimension(
        rules,
        field
    )

    if (
        type(score) is not int
        or score not in dimension["allowed_scores"]
    ):

        raise ValueError(
            f"Invalid score for {field}: {score}"
        )

    for criterion in dimension["criteria"]:

        if criterion["score"] == score:

            return deepcopy(criterion)

    raise ValueError(
        f"Score criterion not found: "
        f"{field}, {score}"
    )
