from pathlib import Path
from threading import RLock

from models.tutoring_session import (
    TUTORING_PHASES,
)

from models.teaching_material import (
    validate_teaching_material,
    validate_asset_path,
)


# ==========================================
# Constants
# ==========================================

PROJECT_ROOT = Path(__file__).resolve().parents[1]

TEACHING_MATERIALS_DIR = (
    PROJECT_ROOT
    / "data"
    / "teaching_materials"
)

TEACHING_SOURCE_DIR = (
    TEACHING_MATERIALS_DIR / "source"
)

TEACHING_ASSETS_DIR = (
    TEACHING_MATERIALS_DIR / "assets"
)

TEACHING_MATERIAL_LOCK = RLock()


# ==========================================
# Validate Phase
# ==========================================

def validate_material_phase(
    phase: int
) -> None:

    if (
        type(phase) is not int
        or phase not in TUTORING_PHASES
    ):

        raise ValueError(
            "Teaching material phase must "
            "be from 1 to 4."
        )


# ==========================================
# Validate Repository Path
# ==========================================

def validate_repository_path(
    path: Path
) -> Path:

    root = PROJECT_ROOT.resolve()

    if not path.resolve().is_relative_to(root):

        raise ValueError(
            "Teaching material path is outside "
            "the project directory."
        )

    # Reject symbolic links in the entire
    # path below the project root.

    current = path

    while current != PROJECT_ROOT:

        if current.is_symlink():

            raise ValueError(
                f"Symbolic links are not allowed: "
                f"{current}"
            )

        if current == current.parent:

            raise ValueError(
                "Invalid teaching material path."
            )

        current = current.parent

    return path


# ==========================================
# Initialize Teaching Material Directories
# ==========================================

def initialize_teaching_material_directories() -> None:

    with TEACHING_MATERIAL_LOCK:

        directories = [

            TEACHING_MATERIALS_DIR,

            TEACHING_SOURCE_DIR,

            TEACHING_ASSETS_DIR,

            TEACHING_ASSETS_DIR / "common",

        ]

        for phase in TUTORING_PHASES:

            directories.append(
                TEACHING_ASSETS_DIR
                / f"phase_{phase:02d}"
            )

        for directory in directories:

            validate_repository_path(
                directory
            )

            directory.mkdir(
                parents=True,
                exist_ok=True,
            )


# ==========================================
# Get Teaching Asset Path
# ==========================================

def get_teaching_asset_path(
    asset_path: str,
    require_exists: bool = True
) -> Path:

    validate_asset_path(
        asset_path
    )

    path = (
        TEACHING_ASSETS_DIR
        / asset_path
    )

    validate_repository_path(
        path
    )

    if not path.resolve().is_relative_to(
        TEACHING_ASSETS_DIR.resolve()
    ):

        raise ValueError(
            "Invalid teaching asset path."
        )

    if require_exists and not path.is_file():

        raise FileNotFoundError(
            f"Teaching asset not found: "
            f"{asset_path}"
        )

    return path


# ==========================================
# Collect Material Asset References
# ==========================================

def collect_material_asset_references(
    material: dict
) -> list[str]:

    validate_teaching_material(
        material
    )

    asset_paths = set()

    for slide in material["slides"]:

        for content in slide["content"]:

            content_type = content["type"]

            if content_type == "image":

                asset_paths.add(
                    content["asset_path"]
                )

            elif content_type in (
                "cards",
                "process",
            ):

                for item in content["items"]:

                    if "asset_path" in item:

                        asset_paths.add(
                            item["asset_path"]
                        )

    return sorted(
        asset_paths
    )


# ==========================================
# Validate Material Assets
# ==========================================

def validate_material_assets(
    material: dict
) -> None:

    asset_paths = (
        collect_material_asset_references(
            material
        )
    )

    for asset_path in asset_paths:

        get_teaching_asset_path(
            asset_path=asset_path,
            require_exists=True,
        )