
import json
from pathlib import Path
import os
import re
import tempfile
from threading import Lock

# ==========================================
# Configuration
# ==========================================

PROJECT_ROOT = Path(__file__).resolve().parents[1]

STUDENTS_DIR = PROJECT_ROOT / "data" / "students"

STUDENT_STATUSES = [
    "analysing",
    "in_progress",
    "completed"
]

COUNTER_FILE = STUDENTS_DIR / "student_counters.json"

STUDENT_CREATION_LOCK = Lock()


# ==========================================
# Initialize Student Directories
# ==========================================

def initialize_student_directories():

    for status in STUDENT_STATUSES:

        status_dir = STUDENTS_DIR / status

        status_dir.mkdir(
            parents=True,
            exist_ok=True
        )


# ==========================================
# Load Single Student
# ==========================================

def load_student(student_dir: Path) -> dict:

    json_path = student_dir / "student.json"

    if not json_path.is_file():

        raise FileNotFoundError(
            f"Student JSON not found: {json_path}"
        )

    # Read student profile
    with json_path.open(
        "r",
        encoding="utf-8"
    ) as file:

        student = json.load(file)

    if not isinstance(student, dict):
        raise ValueError("Invalid student data.")

    # Validate required identity fields
    for field in ["student_id", "name"]:

        if not student.get(field):

            raise ValueError(
                f"Missing required field: {field}"
            )

    # Normalize optional fields
    student.setdefault("student_code", None)
    student.setdefault("source", None)
    student.setdefault("completed_stage", None)
    student.setdefault("tutoring_records", [])

    student["major"] = student.get("major") or "未记录"

    # Synchronize status with directory location
    student["status"] = student_dir.parent.name

    # Initialize document structure
    documents = student.setdefault("documents", {})

    documents.setdefault("transcript", None)
    documents.setdefault("tutoring_feedback", [])
    documents.setdefault("summary_report", None)

    # Synchronize tutoring count
    student["tutoring_count"] = len(
        student["tutoring_records"]
    )

    # Store runtime folder path
    student["folder_path"] = str(
        student_dir.resolve()
    )

    return student


# ==========================================
# Load All Students
# ==========================================

def load_all_students() -> list:

    initialize_student_directories()

    students = []

    loaded_ids = set()
    loaded_codes = set()

    for status in STUDENT_STATUSES:

        status_dir = STUDENTS_DIR / status

        for student_dir in sorted(
            status_dir.iterdir()
        ):

            if (
                not student_dir.is_dir()
                or student_dir.is_symlink()
            ):
                continue

            try:

                student = load_student(student_dir)

                student_id = student["student_id"]

                student_code = student["student_code"]

                # Prevent duplicate student identities
                if student_id in loaded_ids:

                    raise ValueError(
                        f"Duplicate student ID: {student_id}"
                    )

                if (
                    student_code
                    and student_code in loaded_codes
                ):

                    raise ValueError(
                        f"Duplicate student code: "
                        f"{student_code}"
                    )

                students.append(student)

                loaded_ids.add(student_id)

                if student_code:
                    loaded_codes.add(student_code)

                print(
                    f"[LOADED] "
                    f"{student_code} | "
                    f"{student['name']} | "
                    f"{student['major']} | "
                    f"{status}"
                )

            except Exception as error:

                print(
                    f"[ERROR] "
                    f"{student_dir.name}: {error}"
                )

    print(
        f"[INFO] Total students loaded: "
        f"{len(students)}"
    )

    return students

# ==========================================
# Validate Student Directory
# ==========================================

def validate_student_directory(student: dict) -> Path:

    folder_path = student.get("folder_path")

    if not folder_path:
        raise ValueError("学生尚未关联真实档案目录。")

    student_dir = Path(folder_path).resolve()

    valid_parents = [
        (STUDENTS_DIR / status).resolve()
        for status in STUDENT_STATUSES
    ]

    if student_dir.parent not in valid_parents:
        raise ValueError("无效的学生档案路径。")

    if not student_dir.is_dir():
        raise FileNotFoundError("学生档案目录不存在。")

    json_path = student_dir / "student.json"

    if not json_path.is_file():
        raise FileNotFoundError("student.json 不存在。")

    with json_path.open("r", encoding="utf-8") as file:
        existing_student = json.load(file)

    if existing_student.get("student_id") != student.get("student_id"):
        raise ValueError("学生档案 ID 不匹配。")

    return student_dir

# ==========================================
# Atomic JSON Write
# ==========================================

def write_student_json(
    json_path: Path,
    student_data: dict
) -> None:

    temp_path = None

    try:

        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=json_path.parent,
            suffix=".tmp",
            delete=False
        ) as file:

            temp_path = Path(file.name)

            json.dump(
                student_data,
                file,
                ensure_ascii=False,
                indent=4
            )

            file.flush()
            os.fsync(file.fileno())

        os.replace(temp_path, json_path)

    finally:

        if temp_path and temp_path.exists():
            temp_path.unlink()


# ==========================================
# Save Student Information
# ==========================================

def save_student(student: dict) -> dict:

    old_dir = validate_student_directory(student)

    old_json_path = old_dir / "student.json"

    # Load original student data
    with old_json_path.open(
        "r", encoding="utf-8"
    ) as file:

        existing_student = json.load(file)

    name = student["name"].strip()
    major = student["major"].strip()
    status = student["status"]

    student_code = existing_student.get("student_code")

    # Validate student information
    if not name:
        raise ValueError("学生姓名不能为空。")

    if not major:
        raise ValueError("学生专业不能为空。")

    if status not in STUDENT_STATUSES:
        raise ValueError("无效的辅导状态。")

    # Validate Windows folder name
    if re.search(r'[<>:"/\\|?*\x00-\x1f]', name):
        raise ValueError("学生姓名包含非法文件夹字符。")

    if not student_code or not re.fullmatch(
        r"(HQ|BR)\d{6,}", student_code
    ):
        raise ValueError("学生编号无效。")

    # Determine target directory
    target_parent = STUDENTS_DIR / status

    target_parent.mkdir(
        parents=True,
        exist_ok=True
    )

    target_dir = target_parent / (
        f"{name}_{student_code}"
    )

    directory_changed = old_dir != target_dir

    # Prevent overwriting another student folder
    if directory_changed and target_dir.exists():

        raise FileExistsError(
            f"目标学生文件夹已存在：{target_dir.name}"
        )

    # Update editable fields only
    existing_student["name"] = name
    existing_student["major"] = major
    existing_student["status"] = status

    moved = False

    try:

        # Rename or move the student directory
        if directory_changed:

            old_dir.rename(target_dir)

            moved = True

        # Save updated student JSON
        write_student_json(
            target_dir / "student.json",
            existing_student
        )

    except Exception:

        # Restore original directory on failure
        if moved:

            if target_dir.exists() and not old_dir.exists():

                target_dir.rename(old_dir)

        raise

    # Return updated runtime data
    updated_student = student.copy()

    updated_student["name"] = name
    updated_student["major"] = major
    updated_student["status"] = status

    updated_student["folder_path"] = str(
        target_dir.resolve()
    )

    print(
        f"[UPDATED] {student_code} | "
        f"{name} | {status}"
    )

    return updated_student


# ==========================================
# Soft Delete Student
# ==========================================

def delete_student_directory(student: dict) -> Path:

    student_dir = validate_student_directory(student)

    # Initialize deleted student directory
    deleted_dir = STUDENTS_DIR / "deleted"

    deleted_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    target_dir = deleted_dir / student_dir.name

    # Prevent overwriting deleted student data
    if target_dir.exists():

        raise FileExistsError(
            f"回收目录中已存在同名档案："
            f"{target_dir.name}"
        )

    # Move the entire student directory
    student_dir.rename(target_dir)

    print(
        f"[DELETED] {student.get('student_code')} | "
        f"{student['name']}"
    )

    return target_dir


# ==========================================
# Allocate Student Code
# ==========================================

def allocate_student_code(source: str) -> str:

    prefix_mapping = {
        "headquarters": "HQ",
        "branch": "BR"
    }

    if source not in prefix_mapping:
        raise ValueError("无效的学生来源。")

    prefix = prefix_mapping[source]

    # Initialize counters
    counters = {
        "HQ": 0,
        "BR": 0
    }

    # Load persistent counters
    if COUNTER_FILE.exists():

        with COUNTER_FILE.open(
            "r", encoding="utf-8"
        ) as file:

            counters.update(json.load(file))

    # Scan all existing and deleted student folders
    scan_statuses = [
        "analysing",
        "in_progress",
        "completed",
        "deleted"
    ]

    for status in scan_statuses:

        status_dir = STUDENTS_DIR / status

        if not status_dir.is_dir():
            continue

        for folder in status_dir.iterdir():

            if not folder.is_dir():
                continue

            match = re.search(
                r"_(HQ|BR)([0-9]{6,})$",
                folder.name
            )

            if match:

                existing_prefix = match.group(1)
                existing_number = int(match.group(2))

                counters[existing_prefix] = max(
                    counters[existing_prefix],
                    existing_number
                )

    # Allocate next available number
    counters[prefix] += 1

    student_code = (
        f"{prefix}{counters[prefix]:06d}"
    )

    # Persist allocated number
    write_student_json(
        COUNTER_FILE,
        counters
    )

    return student_code


# ==========================================
# Create Student Directory
# ==========================================

def create_student_directory(student: dict) -> dict:

    initialize_student_directories()

    name = student["name"].strip()

    # Validate Windows folder name
    if not name:
        raise ValueError("学生姓名不能为空。")

    if re.search(r'[<>:"/\\|?*\x00-\x1f]', name):
        raise ValueError("学生姓名包含非法文件夹字符。")

    # Prevent concurrent student creation
    with STUDENT_CREATION_LOCK:

        # Allocate student code
        student_code = allocate_student_code(
            student["source"]
        )

        student_data = student.copy()

        student_data["student_code"] = student_code
        student_data["status"] = "analysing"
        student_data["tutoring_count"] = 0

        # Determine student directory
        student_dir = (
            STUDENTS_DIR
            / "analysing"
            / f"{name}_{student_code}"
        )

        # Create new directory without overwriting
        student_dir.mkdir(
            parents=False,
            exist_ok=False
        )

        json_path = student_dir / "student.json"

        try:

            # Create persistent student profile
            write_student_json(
                json_path,
                student_data
            )

        except Exception:

            # Remove newly created empty directory
            if not any(student_dir.iterdir()):
                student_dir.rmdir()

            raise

        # Add runtime folder path
        student_data["folder_path"] = str(
            student_dir.resolve()
        )

    print(
        f"[CREATED] {student_code} | "
        f"{name} | analysing"
    )

    return student_data
