
import json
from pathlib import Path


# ==========================================
# Configuration
# ==========================================

PROJECT_ROOT = Path(__file__).resolve().parents[1]

STUDENTS_DIR = PROJECT_ROOT / "data" / "students"

STUDENT_STATUSES = [
    "in_progress",
    "completed"
]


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
