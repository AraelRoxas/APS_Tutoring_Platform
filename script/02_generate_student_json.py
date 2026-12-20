
import json
import re

from pathlib import Path
from uuid import uuid4
from datetime import datetime, date
from openpyxl import load_workbook


# ==========================================
# Configuration
# ==========================================

STUDENTS_DIR = Path(
    r"D:\APS_Tutoring_Platform\data\students"
)

DRY_RUN = False

OVERWRITE = False

STUDENT_PATTERN = re.compile(
    r"^(.+)_(HQ|BR)([0-9]{6,})$"
)

FEEDBACK_PATTERN = re.compile(
    r"^专业面试辅导反馈表[（(].+[）)]\s*([0-9]+)\.xlsx$",
    re.IGNORECASE
)


# ==========================================
# Normalize Tutoring Date
# ==========================================

def normalize_date(value):

    if value is None:
        return None

    if isinstance(value, (datetime, date)):
        return value.strftime("%Y-%m-%d")

    value = str(value).strip()

    formats = [
        "%Y-%m-%d",
        "%Y/%m/%d",
        "%Y.%m.%d",
        "%Y年%m月%d日",
        "%d.%m.%Y"
    ]

    for date_format in formats:

        try:
            return datetime.strptime(
                value,
                date_format
            ).strftime("%Y-%m-%d")

        except ValueError:
            continue

    print(f"[WARNING] Unrecognized date: {value}")

    return None


# ==========================================
# Read Feedback Excel
# ==========================================

def read_feedback_file(file_path):

    workbook = load_workbook(
        file_path,
        read_only=True,
        data_only=True
    )

    try:

        # Read the first worksheet
        worksheet = workbook.worksheets[0]

        # Read student major from E2
        major = worksheet["E2"].value

        if major is not None:
            major = str(major).strip()

        # Read tutoring date from B3
        tutoring_date = normalize_date(
            worksheet["B3"].value
        )

        return major, tutoring_date

    finally:

        workbook.close()


# ==========================================
# Extract Student Information
# ==========================================

def extract_student_info(student_dir, status):

    match = STUDENT_PATTERN.match(
        student_dir.name
    )

    if not match:

        print(
            f"[SKIP] Invalid folder name: "
            f"{student_dir.name}"
        )

        return None

    # Extract student identity
    student_name = match.group(1)
    source_prefix = match.group(2)
    student_code = source_prefix + match.group(3)

    source = {
        "HQ": "headquarters",
        "BR": "branch"
    }[source_prefix]

    # Find all matching feedback files
    feedback_files = [
        file_path
        for file_path in student_dir.rglob("*.xlsx")
        if file_path.is_file()
        and not file_path.name.startswith("~$")
        and FEEDBACK_PATTERN.match(file_path.name)
    ]

    # Sort feedback files by tutoring number
    feedback_files.sort(
        key=lambda file_path: (
            int(
                FEEDBACK_PATTERN.match(
                    file_path.name
                ).group(1)
            ),
            file_path.as_posix()
        )
    )

    major = None

    tutoring_records = []

    feedback_paths = []

    # Extract information from feedback files
    for file_path in feedback_files:

        feedback_path = file_path.relative_to(
            student_dir
        ).as_posix()

        feedback_paths.append(feedback_path)

        tutoring_date = None

        try:

            current_major, tutoring_date = (
                read_feedback_file(file_path)
            )

            # Use the first available major
            if current_major:

                if major is None:
                    major = current_major

                elif major != current_major:

                    print(
                        f"[WARNING] Major mismatch: "
                        f"{student_name} | "
                        f"{major} != {current_major}"
                    )

        except Exception as error:

            print(
                f"[ERROR] {file_path.name}: {error}"
            )

        # Keep one record for each feedback file
        tutoring_records.append({
            "date": tutoring_date
        })

    # Initialize student profile
    student = {
        "student_id": str(uuid4()),
        "student_code": student_code,
        "name": student_name,
        "major": major,
        "source": source,
        "status": status,
        "tutoring_count": len(feedback_files),
        "completed_stage": None,
        "tutoring_records": tutoring_records,
        "documents": {
            "transcript": None,
            "tutoring_feedback": feedback_paths,
            "summary_report": None
        }
    }

    return student


# ==========================================
# Generate Student JSON
# ==========================================

def generate_student_json():

    if not STUDENTS_DIR.is_dir():

        raise ValueError(
            f"目录不存在：{STUDENTS_DIR}"
        )

    success_count = 0
    skipped_count = 0
    failed_count = 0

    # Process both student status directories
    for status in ["in_progress", "completed"]:

        status_dir = STUDENTS_DIR / status

        if not status_dir.is_dir():
            continue

        print(f"\nProcessing: {status}")

        for student_dir in sorted(
            status_dir.iterdir()
        ):

            if (
                not student_dir.is_dir()
                or student_dir.is_symlink()
            ):
                continue

            json_path = student_dir / "student.json"

            existing_student = None

            try:

                # Protect existing student profiles
                if json_path.exists():

                    if not OVERWRITE:

                        print(
                            f"[SKIP] JSON already exists: "
                            f"{student_dir.name}"
                        )

                        skipped_count += 1
                        continue

                    with json_path.open(
                        "r", encoding="utf-8"
                    ) as file:

                        existing_student = json.load(file)

                student = extract_student_info(
                    student_dir,
                    status
                )

                if student is None:

                    skipped_count += 1
                    continue

                # Preserve existing identity and other data
                if existing_student is not None:

                    existing_student.update({
                        "major": student["major"],
                        "tutoring_count": student[
                            "tutoring_count"
                        ],
                        "tutoring_records": student[
                            "tutoring_records"
                        ]
                    })

                    existing_student.setdefault(
                        "documents", {}
                    )["tutoring_feedback"] = student[
                        "documents"
                    ]["tutoring_feedback"]

                    student = existing_student

                # Preview extracted information
                print("\n" + "-" * 50)

                print(f"Student: {student['name']}")
                print(f"Code: {student['student_code']}")
                print(f"Major: {student['major']}")

                print(
                    f"Tutoring Count: "
                    f"{student['tutoring_count']}"
                )

                print(
                    "Tutoring Dates:",
                    [
                        record["date"]
                        for record in
                        student["tutoring_records"]
                    ]
                )

                # Preview or save student JSON
                if DRY_RUN:

                    print(f"[PREVIEW] {json_path}")

                else:

                    temp_path = json_path.with_suffix(
                        ".json.tmp"
                    )

                    with temp_path.open(
                        "w", encoding="utf-8"
                    ) as file:

                        json.dump(
                            student,
                            file,
                            ensure_ascii=False,
                            indent=4
                        )

                    temp_path.replace(json_path)

                    print(f"[SUCCESS] {json_path}")

                success_count += 1

            except Exception as error:

                print(
                    f"[ERROR] {student_dir.name}: "
                    f"{error}"
                )

                failed_count += 1

    # Display processing summary
    print("\n" + "=" * 50)
    print("Processing Summary")
    print("=" * 50)

    print(f"Processed: {success_count}")
    print(f"Skipped: {skipped_count}")
    print(f"Failed: {failed_count}")
    print(f"Dry Run: {DRY_RUN}")


# ==========================================
# Main
# ==========================================

if __name__ == "__main__":

    generate_student_json()
