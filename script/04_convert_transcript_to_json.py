
import json
import re
import os
import tempfile

from pathlib import Path
from openpyxl import load_workbook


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

OUTPUT_FILENAME = "transcript_analysis.json"

DRY_RUN = False
OVERWRITE = True


# ==========================================
# Excel Version Configuration
# ==========================================

EXCEL_VERSIONS = {
    "version_1": {
        "pattern": re.compile(
            r"^课程分析[（(].+[）)]\.xlsx$",
            re.IGNORECASE
        ),
        "start_row": 2,
        "course_column": 2,
        "grade_column": 3
    },

    "version_2": {
        "pattern": re.compile(
            r"^(?:Trascript|Transcript)_Analyse_.+\.xlsx$",
            re.IGNORECASE
        ),
        "start_row": 4,
        "course_column": 2,
        "grade_column": 3
    },

    "version_3": {
        "pattern": re.compile(
            r"^.+课程分析[（(]附加[）)]\.xlsx$",
            re.IGNORECASE
        ),
        "start_row": 2,
        "course_column": 2,
        "grade_column": 3
    },

        "version_4": {
        "pattern": re.compile(
            r"^.+课程分析\.xlsx$",
            re.IGNORECASE
        ),
        "start_row": 2,
        "course_column": 2,
        "grade_column": 3
    },

    "version_5": {
        "pattern": re.compile(
            r"^.+课程分析frompython\.xlsx$",
            re.IGNORECASE
        ),
        "start_row": 2,
        "course_column": 2,
        "grade_column": 3
    }
}


# ==========================================
# Identify Excel Version
# ==========================================

def identify_excel_version(file_path: Path):

    for version, config in EXCEL_VERSIONS.items():

        if config["pattern"].fullmatch(file_path.name):

            return version

    return None


# ==========================================
# Find Transcript Files
# ==========================================

def find_transcript_files(student_dir: Path):

    transcript_files = []

    for file_path in sorted(student_dir.rglob("*.xlsx")):

        # Ignore temporary Excel files
        if file_path.name.startswith("~$"):
            continue

        version = identify_excel_version(file_path)

        if version:

            transcript_files.append({
                "path": file_path,
                "version": version
            })

    return transcript_files


# ==========================================
# Normalize Grade
# ==========================================

def normalize_grade(value):

    if value is None:
        return None

    if isinstance(value, str):

        value = value.strip()

        return value if value else None

    if isinstance(value, (int, float)):
        return value

    return str(value)


# ==========================================
# Create Standard Course Object
# ==========================================

def create_course(course_no, course_name, grade):

    return {
        "course_no": course_no,
        "course_name": course_name,
        "grade": grade,
        "course_category": None,
        "course_tags": [],
        "knowledge_domains": [],
        "course_commonality": None,
        "course_introduction": None,
        "mind_map": []
    }


# ==========================================
# Validate Course Number
# ==========================================

def is_numeric(value):

    if value is None or isinstance(value, bool):
        return False

    try:

        return str(value).strip().isdigit() or (
            float(value).is_integer()
        )

    except (ValueError, TypeError, OverflowError):

        return False


# ==========================================
# Read Transcript Excel
# ==========================================

def read_transcript_excel(
    file_path: Path,
    version: str
):

    config = EXCEL_VERSIONS[version]

    workbook = load_workbook(
        file_path,
        read_only=True,
        data_only=True
    )

    courses = []

    try:

        # Read the first worksheet
        worksheet = workbook.worksheets[0]

        for row_number, row in enumerate(
            worksheet.iter_rows(
                min_row=config["start_row"],
                min_col=1,
                max_col=3,
                values_only=True
            ),
            start=config["start_row"]
        ):

            course_number = row[0]
            course_name = row[1]
            grade = row[2]

            # Detect the end of the course list
            if courses and not is_numeric(course_number):

                if course_number is None or str(course_number).strip() == "":

                    print(
                        f"[COMPLETE] {file_path.name} "
                        f"| {len(courses)} courses collected"
                    )

                else:

                    print(
                        f"[COMPLETE] {file_path.name} "
                        f"| {len(courses)} courses collected "
                        f"| Additional content detected at row {row_number}"
                    )

                break

            # Ignore empty course names
            if course_name is None:
                continue

            course_name = str(course_name).strip()

            if not course_name:
                continue

            # Normalize grade
            grade = normalize_grade(grade)

            # Create standardized course object
            course = create_course(
                course_no=len(courses) + 1,
                course_name=course_name,
                grade=grade
            )

            courses.append(course)

    finally:

        workbook.close()

    return courses



# ==========================================
# Read Student Profile
# ==========================================

def read_student_profile(student_dir: Path):

    json_path = student_dir / "student.json"

    if not json_path.is_file():

        raise FileNotFoundError(
            "student.json not found."
        )

    with json_path.open(
        "r",
        encoding="utf-8"
    ) as file:

        return json.load(file)


# ==========================================
# Create Transcript Analysis Data
# ==========================================

def create_transcript_data(student, courses):

    return {
        "schema_version": "1.0",
        "student_id": student["student_id"],
        "student_code": student["student_code"],
        "major": student["major"],
        "course_count": len(courses),
        "courses": courses
    }


# ==========================================
# Save JSON Atomically
# ==========================================

def save_json(output_path: Path, data: dict):

    temp_path = None

    try:

        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=output_path.parent,
            suffix=".tmp",
            delete=False
        ) as file:

            temp_path = Path(file.name)

            json.dump(
                data,
                file,
                ensure_ascii=False,
                indent=4,
                allow_nan=False
            )

            file.flush()
            os.fsync(file.fileno())

        os.replace(temp_path, output_path)

    finally:

        if temp_path and temp_path.exists():

            temp_path.unlink()


# ==========================================
# Process Individual Student
# ==========================================

def process_student(student_dir: Path):

    output_path = student_dir / OUTPUT_FILENAME

    # Protect existing analysis results
    if output_path.exists() and not OVERWRITE:

        print(
            f"[SKIPPED] {student_dir.name} "
            f"| JSON already exists"
        )

        return "skipped"

    transcript_files = find_transcript_files(
        student_dir
    )

    if not transcript_files:

        print(
            f"[MISSING] {student_dir.name} "
            f"| No transcript found"
        )

        return "missing"

    # Avoid selecting the wrong transcript
    if len(transcript_files) > 1:

        print(
            f"[CONFLICT] {student_dir.name} "
            f"| Multiple transcripts found"
        )

        for item in transcript_files:

            print(f"    - {item['path']}")

        return "conflict"

    transcript = transcript_files[0]

    file_path = transcript["path"]
    version = transcript["version"]

    student = read_student_profile(student_dir)

    courses = read_transcript_excel(
        file_path,
        version
    )

    if not courses:

        print(
            f"[EMPTY] {student_dir.name} "
            f"| No courses found"
        )

        return "empty"

    data = create_transcript_data(
        student=student,
        courses=courses
    )

    if DRY_RUN:

        print(
            f"[PREVIEW] {student_dir.name} "
            f"| {version} "
            f"| {len(courses)} courses"
        )

        return "preview"

    save_json(output_path, data)

    print(
        f"[SUCCESS] {student_dir.name} "
        f"| {version} "
        f"| {len(courses)} courses"
    )

    return "success"


# ==========================================
# Main Batch Processing
# ==========================================

def main():

    statistics = {
        "success": 0,
        "preview": 0,
        "skipped": 0,
        "missing": 0,
        "conflict": 0,
        "empty": 0,
        "error": 0
    }

    print("=" * 60)
    print("Transcript Conversion")
    print(f"DRY_RUN: {DRY_RUN}")
    print(f"OVERWRITE: {OVERWRITE}")
    print("=" * 60)

    for status in STUDENT_STATUSES:

        status_dir = STUDENTS_DIR / status

        if not status_dir.is_dir():
            continue

        print(f"\n[STATUS] {status}")

        for student_dir in sorted(status_dir.iterdir()):

            if not student_dir.is_dir():
                continue

            if student_dir.is_symlink():
                continue

            try:

                result = process_student(student_dir)

                statistics[result] += 1

            except Exception as error:

                statistics["error"] += 1

                print(
                    f"[ERROR] {student_dir.name} "
                    f"| {error}"
                )

    print("\n" + "=" * 60)
    print("Conversion Summary")
    print("=" * 60)

    for key, value in statistics.items():

        print(f"{key.upper():15}: {value}")

    print("-" * 60)

    print(
        f"{'TOTAL':15}: "
        f"{sum(statistics.values())}"
    )


if __name__ == "__main__":

    main()
