import json
import os
import tempfile

from copy import deepcopy
from pathlib import Path
from threading import RLock

from services.course_normalization_service import (
    generate_matching_key
)


# ==========================================
# Constants
# ==========================================

PROJECT_ROOT = Path(__file__).resolve().parents[1]

MAJOR_TAXONOMY_PATH = (
    PROJECT_ROOT
    / "config"
    / "major_taxonomy.json"
)

MAJOR_TAXONOMY_SCHEMA_VERSION = "1.0"

MAJOR_TAXONOMY_LOCK = RLock()


# ==========================================
# Validate Major Taxonomy
# ==========================================

def validate_major_taxonomy(taxonomy: dict) -> None:

    if not isinstance(taxonomy, dict):
        raise ValueError("Invalid major taxonomy.")

    if taxonomy.get("schema_version") != (
        MAJOR_TAXONOMY_SCHEMA_VERSION
    ):
        raise ValueError(
            "Unsupported major taxonomy schema version."
        )

    families = taxonomy.get("major_families")

    if not isinstance(families, list):
        raise ValueError("Invalid major family list.")

    used_family_ids = set()

    required_fields = {
        "family_id",
        "name_cn",
        "name_en",
        "name_de",
        "majors"
    }

    for family in families:

        if not isinstance(family, dict):
            raise ValueError("Invalid major family.")

        missing_fields = required_fields - family.keys()

        if missing_fields:
            raise ValueError(
                f"Missing family fields: "
                f"{sorted(missing_fields)}"
            )

        # Validate basic fields

        for field in (
            "family_id",
            "name_cn",
            "name_en",
            "name_de"
        ):

            value = family[field]

            if (
                not isinstance(value, str)
                or not value.strip()
            ):
                raise ValueError(
                    f"Invalid family field: {field}"
                )

        # Validate unique family ID

        family_id = family["family_id"]

        if family_id in used_family_ids:
            raise ValueError(
                f"Duplicate family ID: {family_id}"
            )

        used_family_ids.add(family_id)

        # Validate major list

        majors = family["majors"]

        if not isinstance(majors, list):
            raise ValueError(
                f"Invalid major list: {family_id}"
            )

        used_major_keys = set()

        for major in majors:

            if (
                not isinstance(major, str)
                or not major.strip()
            ):
                raise ValueError(
                    f"Invalid major name: {family_id}"
                )

            matching_key = generate_matching_key(
                major
            )

            if not matching_key:

                raise ValueError(
                    f"Invalid normalized major: {major}"
                )

            if matching_key in used_major_keys:

                raise ValueError(
                    f"Duplicate major '{major}' "
                    f"in family {family_id}."
                )

            used_major_keys.add(matching_key)


# ==========================================
# Load Major Taxonomy
# ==========================================

def load_major_taxonomy() -> dict:

    with MAJOR_TAXONOMY_LOCK:

        if not MAJOR_TAXONOMY_PATH.is_file():

            raise FileNotFoundError(
                f"Major taxonomy file not found: "
                f"{MAJOR_TAXONOMY_PATH}"
            )

        try:

            with MAJOR_TAXONOMY_PATH.open(
                "r",
                encoding="utf-8"
            ) as file:

                taxonomy = json.load(file)

        except json.JSONDecodeError as error:

            raise ValueError(
                f"Invalid major taxonomy JSON: {error}"
            ) from error

        validate_major_taxonomy(taxonomy)

        return taxonomy


# ==========================================
# Write Major Taxonomy JSON
# ==========================================

def write_major_taxonomy_json(
    path: Path,
    taxonomy: dict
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
        ) as file:

            temporary_path = Path(file.name)

            json.dump(
                taxonomy,
                file,
                ensure_ascii=False,
                indent=4,
                allow_nan=False
            )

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
# Save Major Taxonomy
# ==========================================

def save_major_taxonomy(
    taxonomy: dict
) -> dict:

    with MAJOR_TAXONOMY_LOCK:

        candidate = deepcopy(taxonomy)

        validate_major_taxonomy(candidate)

        write_major_taxonomy_json(
            path=MAJOR_TAXONOMY_PATH,
            taxonomy=candidate
        )

        return candidate