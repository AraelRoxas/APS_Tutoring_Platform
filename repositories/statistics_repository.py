
import json
import os
import tempfile

from copy import deepcopy
from pathlib import Path
from threading import RLock

from models.course_commonality import (
    validate_commonality_statistics
)


# ==========================================
# Repository Configuration
# ==========================================

PROJECT_ROOT = Path(__file__).resolve().parents[1]

STATISTICS_DIR = (
    PROJECT_ROOT
    / "data"
    / "knowledge_base"
    / "statistics"
)

COMMONALITY_FILENAME = "course_commonality.json"

STATISTICS_LOCK = RLock()


# ==========================================
# Initialize Statistics Directory
# ==========================================

def initialize_statistics_directory() -> None:

    STATISTICS_DIR.mkdir(
        parents=True,
        exist_ok=True
    )


# ==========================================
# Get Commonality Statistics Path
# ==========================================

def get_commonality_statistics_path() -> Path:

    return (
        STATISTICS_DIR
        / COMMONALITY_FILENAME
    )


# ==========================================
# Check Statistics Availability
# ==========================================

def commonality_statistics_exists() -> bool:

    with STATISTICS_LOCK:

        path = get_commonality_statistics_path()

        return path.is_file()


# ==========================================
# Load Commonality Statistics
# ==========================================

def load_commonality_statistics() -> dict | None:

    with STATISTICS_LOCK:

        path = get_commonality_statistics_path()

        if not path.exists():

            return None

        if not path.is_file():

            raise ValueError(
                f"Invalid statistics file path: {path}"
            )

        try:

            with path.open(
                "r",
                encoding="utf-8"
            ) as file:

                statistics = json.load(file)

        except json.JSONDecodeError as error:

            raise ValueError(
                "Invalid course commonality JSON file."
            ) from error

        # Validate loaded statistics

        validate_commonality_statistics(
            statistics
        )

        return statistics


# ==========================================
# Atomic JSON Writing
# ==========================================

def write_statistics_json(
    path: Path,
    statistics: dict
) -> None:

    path.parent.mkdir(
        parents=True,
        exist_ok=True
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
        ) as temporary_file:

            temporary_path = Path(
                temporary_file.name
            )

            json.dump(
                statistics,
                temporary_file,
                ensure_ascii=False,
                indent=4,
                allow_nan=False
            )

            temporary_file.flush()

            os.fsync(
                temporary_file.fileno()
            )

        # Replace existing file atomically

        os.replace(
            temporary_path,
            path
        )

    finally:

        if (
            temporary_path is not None
            and temporary_path.exists()
        ):

            temporary_path.unlink(
                missing_ok=True
            )


# ==========================================
# Save Commonality Statistics
# ==========================================

def save_commonality_statistics(
    statistics: dict
) -> None:

    with STATISTICS_LOCK:

        candidate = deepcopy(
            statistics
        )

        # Validate before writing

        validate_commonality_statistics(
            candidate
        )

        initialize_statistics_directory()

        path = get_commonality_statistics_path()

        write_statistics_json(
            path=path,
            statistics=candidate
        )
