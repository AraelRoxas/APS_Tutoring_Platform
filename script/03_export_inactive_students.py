
import json
import calendar

from pathlib import Path
from datetime import date

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment


# ==========================================
# Configuration
# ==========================================

PROJECT_ROOT = Path(__file__).resolve().parents[1]

STUDENTS_DIR = PROJECT_ROOT / "data" / "students"

OUTPUT_DIR = PROJECT_ROOT / "data" / "exports"

OUTPUT_FILE = OUTPUT_DIR / "inactive_students.xlsx"

INACTIVE_MONTHS = 6

STUDENT_STATUSES = [
    "in_progress"
]

OVERWRITE = False


# ==========================================
# Calculate Cutoff Date
# ==========================================

def subtract_months(current_date, months):

    month_index = (
        current_date.year * 12
        + current_date.month - 1
        - months
    )

    year, month = divmod(month_index, 12)

    month += 1

    last_day = calendar.monthrange(
        year, month
    )[1]

    day = min(current_date.day, last_day)

    return date(year, month, day)


# ==========================================
# Get Latest Tutoring Date
# ==========================================

def get_latest_tutoring_date(student):

    dates = []

    for record in student.get(
        "tutoring_records", []
    ):

        value = record.get("date")

        if not value:
            continue

        try:

            tutoring_date = date.fromisoformat(
                value
            )

            dates.append(tutoring_date)

        except (ValueError, TypeError):

            print(
                f"[WARNING] Invalid date: {value}"
            )

    return max(dates, default=None)


# ==========================================
# Collect Inactive Students
# ==========================================

def collect_inactive_students(cutoff_date):

    if not STUDENTS_DIR.is_dir():

        raise FileNotFoundError(
            f"Student directory not found: "
            f"{STUDENTS_DIR}"
        )

    results = {
        "HQ": [],
        "BR": []
    }

    loaded_ids = set()

    for status in STUDENT_STATUSES:

        status_dir = STUDENTS_DIR / status

        if not status_dir.is_dir():
            continue

        for student_dir in sorted(
            status_dir.iterdir()
        ):

            if (
                not student_dir.is_dir()
                or student_dir.is_symlink()
            ):
                continue

            json_path = student_dir / "student.json"

            if not json_path.is_file():

                print(
                    f"[SKIP] Missing JSON: "
                    f"{student_dir.name}"
                )

                continue

            try:

                # Load student profile
                with json_path.open(
                    "r", encoding="utf-8"
                ) as file:

                    student = json.load(file)

                student_id = student["student_id"]

                student_name = student["name"]

                student_code = student["student_code"]

                # Prevent duplicate student records
                if student_id in loaded_ids:

                    print(
                        f"[SKIP] Duplicate student: "
                        f"{student_code}"
                    )

                    continue

                loaded_ids.add(student_id)

                # Identify student source
                if student_code.startswith("HQ"):

                    source = "HQ"

                elif student_code.startswith("BR"):

                    source = "BR"

                else:

                    print(
                        f"[SKIP] Unknown source: "
                        f"{student_code}"
                    )

                    continue

                # Calculate tutoring statistics
                tutoring_count = len(
                    student.get("tutoring_records", [])
                )

                latest_date = (
                    get_latest_tutoring_date(student)
                )

                if latest_date is None:

                    print(
                        f"[SKIP] No valid tutoring date: "
                        f"{student_name}"
                    )

                    continue

                # Filter inactive students
                if latest_date >= cutoff_date:
                    continue

                results[source].append({
                    "name": student_name,
                    "tutoring_count": tutoring_count,
                    "latest_date": latest_date
                })

                print(
                    f"[MATCH] {student_code} | "
                    f"{student_name} | "
                    f"{tutoring_count} | "
                    f"{latest_date}"
                )

            except Exception as error:

                print(
                    f"[ERROR] {student_dir.name}: "
                    f"{error}"
                )

    # Sort students by latest tutoring date
    for source in ["HQ", "BR"]:

        results[source].sort(
            key=lambda student: student["latest_date"],
            reverse=True
        )

    return results


# ==========================================
# Format Excel Worksheet
# ==========================================

def format_worksheet(worksheet):

    # Format header
    for cell in worksheet[1]:

        cell.font = Font(
            bold=True,
            color="FFFFFF"
        )

        cell.fill = PatternFill(
            fill_type="solid",
            fgColor="217346"
        )

        cell.alignment = Alignment(
            horizontal="center",
            vertical="center"
        )

    # Set column widths
    worksheet.column_dimensions["A"].width = 35
    worksheet.column_dimensions["B"].width = 20
    worksheet.column_dimensions["C"].width = 22

    worksheet.row_dimensions[1].height = 25

    # Format data rows
    for row in worksheet.iter_rows(min_row=2):

        row[1].alignment = Alignment(
            horizontal="center"
        )

        row[2].alignment = Alignment(
            horizontal="center"
        )

        row[2].number_format = "yyyy-mm-dd"

    # Freeze header and enable filtering
    worksheet.freeze_panes = "A2"

    worksheet.auto_filter.ref = worksheet.dimensions


# ==========================================
# Export Excel Report
# ==========================================

def export_excel(results):

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    if OUTPUT_FILE.exists() and not OVERWRITE:

        raise FileExistsError(
            f"Output file already exists: "
            f"{OUTPUT_FILE}"
        )

    workbook = Workbook()

    workbook.remove(workbook.active)

    for source in ["HQ", "BR"]:

        worksheet = workbook.create_sheet(
            title=source
        )

        worksheet.append([
            "姓名",
            "总共辅导次数",
            "最近辅导日期"
        ])

        for student in results[source]:

            worksheet.append([
                student["name"],
                student["tutoring_count"],
                student["latest_date"]
            ])

        format_worksheet(worksheet)

    workbook.save(OUTPUT_FILE)

    workbook.close()


# ==========================================
# Main
# ==========================================

if __name__ == "__main__":

    today = date.today()

    cutoff_date = subtract_months(
        today,
        INACTIVE_MONTHS
    )

    print(f"Current Date: {today}")
    print(f"Cutoff Date: {cutoff_date}")
    print(f"Inactive Months: {INACTIVE_MONTHS}")
    print("-" * 50)

    results = collect_inactive_students(
        cutoff_date
    )

    export_excel(results)

    print("\n" + "=" * 50)
    print("Export Summary")
    print("=" * 50)

    print(f"HQ Students: {len(results['HQ'])}")

    print(f"BR Students: {len(results['BR'])}")

    print(
        f"Total Students: "
        f"{len(results['HQ']) + len(results['BR'])}"
    )

    print(f"Output File: {OUTPUT_FILE}")

    print("[SUCCESS] Excel export completed.")
