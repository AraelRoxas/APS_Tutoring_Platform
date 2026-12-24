
import json
import os
import tempfile

from copy import deepcopy
from pathlib import Path
from threading import RLock


# ==========================================
# Configuration
# ==========================================

PROJECT_ROOT = Path(__file__).resolve().parents[1]

MATCHING_RULES_FILE = (
    PROJECT_ROOT
    / "config"
    / "course_matching_rules.json"
)

MATCHING_RULES_LOCK = RLock()


# ==========================================
# Get Configuration Path
# ==========================================

def get_matching_rules_path() -> Path:

    return MATCHING_RULES_FILE


# ==========================================
# Validate Configuration
# ==========================================

def validate_rules_config(config: dict):

    # Local import to avoid circular imports
    from services.course_matching_rule_service import (
        validate_matching_rules
    )

    validate_matching_rules(config)


# ==========================================
# Load Matching Rules
# ==========================================

def load_matching_rules() -> dict:

    with MATCHING_RULES_LOCK:

        path = get_matching_rules_path()

        if not path.is_file():

            raise ValueError(
                f"Matching rules file not found: {path}"
            )

        try:

            with path.open(
                "r",
                encoding="utf-8"
            ) as file:

                config = json.load(file)

        except json.JSONDecodeError as error:

            raise ValueError(
                f"Invalid matching rules JSON: {path}"
            ) from error

        validate_rules_config(config)

        return config


# ==========================================
# Atomic JSON Writing
# ==========================================

def write_matching_rules_json(
    config: dict,
    path: Path
):

    path = Path(path)

    if not path.parent.is_dir():

        raise ValueError(
            f"Configuration directory not found: "
            f"{path.parent}"
        )

    temporary_path = None

    try:

        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            prefix=f".{path.stem}_",
            suffix=".tmp",
            delete=False
        ) as file:

            temporary_path = Path(file.name)

            json.dump(
                config,
                file,
                ensure_ascii=False,
                indent=4,
                allow_nan=False
            )

            file.write("\n")

            file.flush()

            os.fsync(file.fileno())

        os.replace(
            temporary_path,
            path
        )

    finally:

        if (
            temporary_path is not None
            and temporary_path.exists()
        ):

            temporary_path.unlink()


# ==========================================
# Save Matching Rules
# ==========================================

def save_matching_rules(
    config: dict,
    expected_config: dict | None = None
) -> dict:

    candidate = deepcopy(config)

    with MATCHING_RULES_LOCK:

        # Validate before writing
        validate_rules_config(candidate)

        # Load the current configuration
        current_config = load_matching_rules()

        # Prevent overwriting concurrent changes
        if (
            expected_config is not None
            and current_config != expected_config
        ):

            raise ValueError(
                "Matching rules changed on disk. "
                "Refresh before saving."
            )

        # Skip unnecessary writes
        if candidate == current_config:

            return deepcopy(current_config)

        # Save configuration atomically
        write_matching_rules_json(
            config=candidate,
            path=get_matching_rules_path()
        )

        return deepcopy(candidate)
