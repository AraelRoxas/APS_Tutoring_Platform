
import json
import re

from pathlib import Path

from models.tutoring_session import (
    TUTORING_PHASES,
)

from models.teaching_material import (
    TEACHING_MATERIAL_SCHEMA_VERSION,
    validate_teaching_slide,
    validate_teaching_material,
)

from repositories.teaching_material_repository import (
    TEACHING_MATERIALS_DIR,
    TEACHING_MATERIAL_LOCK,
    initialize_teaching_material_directories,
    validate_material_phase,
    validate_repository_path,
    validate_material_assets,
)


# ==========================================
# 1. Constants
# ==========================================

MANIFEST_FILENAME = "manifest.json"

SLIDES_DIRECTORY_NAME = "slides"

SLIDE_ID_PATTERN = re.compile(
    r"P\d{2}S\d{3,}"
)

MANIFEST_FIELDS = (
    "schema_version",
    "phase",
    "title",
    "title_en",
    "description",
    "slide_order",
)

# ==========================================
# 2. Initialize Source Directories
# ==========================================

def initialize_teaching_source_directories() -> None:
    """Initialize editable teaching material directories."""

    with TEACHING_MATERIAL_LOCK:

        initialize_teaching_material_directories()

        for phase in TUTORING_PHASES:

            phase_dir = get_phase_source_directory(
                phase
            )

            slides_dir = get_slides_source_directory(
                phase
            )

            phase_dir.mkdir(
                parents=True,
                exist_ok=True
            )

            slides_dir.mkdir(
                parents=True,
                exist_ok=True
            )


# ==========================================
# 3. Source Paths
# ==========================================

def get_phase_source_directory(
    phase: int
) -> Path:
    """Return the editable source directory."""

    validate_material_phase(phase)

    path = (
        TEACHING_MATERIALS_DIR
        / f"phase_{phase:02d}"
    )

    return validate_repository_path(path)


def get_manifest_path(
    phase: int
) -> Path:
    """Return the manifest file path."""

    path = (
        get_phase_source_directory(phase)
        / MANIFEST_FILENAME
    )

    return validate_repository_path(path)


def get_slides_source_directory(
    phase: int
) -> Path:
    """Return the individual slide directory."""

    path = (
        get_phase_source_directory(phase)
        / SLIDES_DIRECTORY_NAME
    )

    return validate_repository_path(path)


# ==========================================
# 4. Validate Slide Identity
# ==========================================

def validate_source_slide_id(
    slide_id: str,
    phase: int
) -> None:
    """Validate a source slide ID."""

    validate_material_phase(phase)

    if (
        not isinstance(slide_id, str)
        or not SLIDE_ID_PATTERN.fullmatch(slide_id)
    ):
        raise ValueError(
            f"Invalid slide ID: {slide_id}"
        )

    expected_prefix = f"P{phase:02d}S"

    if not slide_id.startswith(expected_prefix):
        raise ValueError(
            f"Slide {slide_id} does not belong "
            f"to phase {phase}."
        )


def get_slide_source_path(
    phase: int,
    slide_id: str
) -> Path:
    """Return an individual slide file path."""

    validate_source_slide_id(
        slide_id,
        phase
    )

    path = (
        get_slides_source_directory(phase)
        / f"{slide_id}.json"
    )

    return validate_repository_path(path)


# ==========================================
# 5. Read Source JSON
# ==========================================

def reject_duplicate_json_keys(
    pairs: list
) -> dict:
    """Reject duplicate keys in JSON objects."""

    result = {}

    for key, value in pairs:

        if key in result:
            raise ValueError(
                f"Duplicate JSON key: {key}"
            )

        result[key] = value

    return result


def read_source_json(
    path: Path
) -> dict:
    """Read and validate a source JSON object."""

    validate_repository_path(path)

    if not path.is_file():
        raise FileNotFoundError(
            f"Teaching source file not found: {path}"
        )

    try:

        with path.open(
            "r",
            encoding="utf-8-sig"
        ) as file:

            data = json.load(
                file,
                object_pairs_hook=reject_duplicate_json_keys
            )

        if not isinstance(data, dict):
            raise ValueError(
                "Teaching source JSON must "
                "contain an object."
            )

        json.dumps(
            data,
            ensure_ascii=False,
            allow_nan=False
        )

    except ValueError as exc:

        raise ValueError(
            f"Invalid teaching source JSON: "
            f"{path.name}. {exc}"
        ) from exc

    return data


# ==========================================
# 6. Validate Teaching Manifest
# ==========================================

def validate_teaching_manifest(
    manifest: dict,
    phase: int
) -> bool:
    """Validate manifest metadata and slide order."""

    validate_material_phase(phase)

    if not isinstance(manifest, dict):
        raise ValueError(
            "Teaching manifest must be a dictionary."
        )

    missing_fields = (
        set(MANIFEST_FIELDS)
        - set(manifest)
    )

    if missing_fields:
        raise ValueError(
            f"Missing manifest fields: "
            f"{sorted(missing_fields)}"
        )

    unknown_fields = (
        set(manifest)
        - set(MANIFEST_FIELDS)
    )

    if unknown_fields:
        raise ValueError(
            f"Unsupported manifest fields: "
            f"{sorted(unknown_fields)}"
        )

    if (
        manifest["schema_version"]
        != TEACHING_MATERIAL_SCHEMA_VERSION
    ):
        raise ValueError(
            "Unsupported manifest schema version."
        )

    validate_material_phase(
        manifest["phase"]
    )

    if manifest["phase"] != phase:
        raise ValueError(
            "Manifest phase does not match "
            "its source directory."
        )

    for field in (
        "title",
        "title_en",
        "description"
    ):

        if not isinstance(manifest[field], str):
            raise ValueError(
                f"Manifest field {field} "
                "must be a string."
            )

    for field in ("title", "title_en"):

        if not manifest[field].strip():
            raise ValueError(
                f"Manifest field {field} "
                "cannot be empty."
            )

    slide_order = manifest["slide_order"]

    if not isinstance(slide_order, list):
        raise ValueError(
            "Manifest slide_order must be a list."
        )

    if not slide_order:
        raise ValueError(
            "Manifest slide_order cannot be empty."
        )

    slide_ids = set()

    for slide_id in slide_order:

        validate_source_slide_id(
            slide_id,
            phase
        )

        if slide_id in slide_ids:
            raise ValueError(
                f"Duplicate manifest slide ID: "
                f"{slide_id}"
            )

        slide_ids.add(slide_id)

    return True


# ==========================================
# 7. Load Teaching Manifest
# ==========================================

def load_teaching_manifest(
    phase: int
) -> dict:
    """Load a phase manifest."""

    path = get_manifest_path(phase)

    manifest = read_source_json(path)

    validate_teaching_manifest(
        manifest,
        phase
    )

    return manifest


# ==========================================
# 8. Load Individual Slide
# ==========================================

def load_slide_source(
    phase: int,
    slide_id: str
) -> dict:
    """Load and validate an individual slide."""

    path = get_slide_source_path(
        phase,
        slide_id
    )

    slide = read_source_json(path)

    validate_teaching_slide(slide)

    if slide["slide_id"] != slide_id:
        raise ValueError(
            f"Slide ID does not match filename: "
            f"{path.name}"
        )

    return slide


# ==========================================
# 9. Build Complete Teaching Material
# ==========================================

def build_teaching_material(
    phase: int,
    check_assets: bool = True
) -> dict:
    """Assemble source slides into a complete material."""

    with TEACHING_MATERIAL_LOCK:

        manifest = load_teaching_manifest(
            phase
        )

        slides = []

        for slide_id in manifest["slide_order"]:

            slide = load_slide_source(
                phase,
                slide_id
            )

            slides.append(slide)

        material = {
            "schema_version": manifest[
                "schema_version"
            ],
            "phase": manifest["phase"],
            "title": manifest["title"],
            "title_en": manifest["title_en"],
            "description": manifest["description"],
            "slides": slides,
        }

        validate_teaching_material(
            material,
            require_ready=True
        )

        if check_assets:

            validate_material_assets(
                material
            )

        return material


# ==========================================
# 10. Get Source Overview
# ==========================================

def get_teaching_source_overview(
    phase: int
) -> dict:
    """Return the current source material overview."""

    with TEACHING_MATERIAL_LOCK:

        manifest = load_teaching_manifest(
            phase
        )

        slides_dir = get_slides_source_directory(
            phase
        )

        expected_ids = set(
            manifest["slide_order"]
        )

        existing_ids = set()

        if slides_dir.is_dir():

            for path in slides_dir.glob("*.json"):

                validate_repository_path(path)

                if path.is_file():
                    existing_ids.add(path.stem)

        missing_ids = sorted(
            expected_ids - existing_ids
        )

        unused_ids = sorted(
            existing_ids - expected_ids
        )

        return {
            "phase": phase,
            "total_slides": len(
                manifest["slide_order"]
            ),
            "available_slides": len(
                expected_ids & existing_ids
            ),
            "missing_slides": missing_ids,
            "unused_slides": unused_ids,
            "all_slide_files_present": (
                not missing_ids
            ),
        }