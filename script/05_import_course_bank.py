
import json
import re
import unicodedata

from pathlib import Path
from collections import defaultdict

from openpyxl import load_workbook


# ==========================================
# Configuration
# ==========================================

PROJECT_ROOT = Path(__file__).resolve().parents[1]

KNOWLEDGE_BASE_DIR = (
    PROJECT_ROOT / "data" / "knowledge_base"
)

SOURCE_FILE = (
    KNOWLEDGE_BASE_DIR / "raw" / "course_bank.xlsx"
)

OUTPUT_DIR = KNOWLEDGE_BASE_DIR / "courses"

SHEET_NAME = "Overview"

START_NUMBER = 1

DRY_RUN = False


# ==========================================
# Normalize Course Name
# ==========================================

def normalize_name(value):

    if value is None:
        return ""

    text = unicodedata.normalize(
        "NFKC",
        str(value)
    )

    return re.sub(
        r"\s+",
        "",
        text
    ).casefold()


# ==========================================
# Parse Course Aliases
# ==========================================

def parse_aliases(course_name, name_list):

    if name_list is None:
        return []

    aliases = []

    seen = {
        normalize_name(course_name)
    }

    for name in str(name_list).split("|"):

        name = name.strip()

        normalized = normalize_name(name)

        if not normalized:
            continue

        if normalized in seen:
            continue

        aliases.append(name)

        seen.add(normalized)

    return aliases


# ==========================================
# Create Standard Course Object
# ==========================================

def create_course(
    course_id,
    course_name,
    aliases,
    major,
    category
):

    return {
        "schema_version": "1.0",

        "course_id": course_id,

        "course_name": course_name,

        "course_name_en": None,

        "aliases": aliases,

        "verified_aliases": [],

        "course_category": {
            "primary": None,
            "secondary": None
        },

        "course_tags": [],

        "knowledge_domains": [],

        "course_introduction": None,

        "mind_map": [],

        "data_status": "pending",

        "legacy_reference": {
            "major": major,
            "category": category
        }
    }


# ==========================================
# Read Original Excel
# ==========================================

def read_course_bank():

    if not SOURCE_FILE.is_file():

        raise FileNotFoundError(
            f"Source file not found: {SOURCE_FILE}"
        )

    workbook = load_workbook(
        SOURCE_FILE,
        read_only=True,
        data_only=True
    )

    try:

        if SHEET_NAME not in workbook.sheetnames:

            raise ValueError(
                f"Worksheet not found: {SHEET_NAME}"
            )

        worksheet = workbook[SHEET_NAME]

        rows = worksheet.iter_rows(
            values_only=True
        )

        headers = next(rows, None)

        if headers is None:
            raise ValueError("Empty worksheet.")

        column_index = {
            str(name).strip(): index
            for index, name in enumerate(headers)
            if name is not None
        }

        required_columns = [
            "Course",
            "Name_List",
            "Major",
            "Class"
        ]

        missing_columns = [
            name
            for name in required_columns
            if name not in column_index
        ]

        if missing_columns:

            raise ValueError(
                "Missing columns: "
                + ", ".join(missing_columns)
            )

        records = []

        for row_number, row in enumerate(
            rows,
            start=2
        ):

            course_name = row[
                column_index["Course"]
            ]

            if course_name is None:

                continue

            course_name = str(
                course_name
            ).strip()

            if not course_name:

                continue

            records.append({
                "excel_row": row_number,

                "course_name": course_name,

                "aliases": parse_aliases(
                    course_name,
                    row[column_index["Name_List"]]
                ),

                "major": row[
                    column_index["Major"]
                ],

                "category": row[
                    column_index["Class"]
                ]
            })

        return records

    finally:

        workbook.close()


# ==========================================
# Detect Course Name Conflicts
# ==========================================

def detect_conflicts(records):

    name_index = defaultdict(list)

    for record in records:

        names = [
            record["course_name"],
            *record["aliases"]
        ]

        for name in names:

            normalized = normalize_name(name)

            name_index[normalized].append({
                "excel_row": record["excel_row"],
                "course_name": record["course_name"],
                "matched_name": name
            })

    conflicts = {
        name: entries
        for name, entries in name_index.items()
        if len({
            entry["excel_row"]
            for entry in entries
        }) > 1
    }

    return conflicts


# ==========================================
# Save Course JSON
# ==========================================

def save_course_json(course):

    output_file = (
        OUTPUT_DIR
        / f"{course['course_id']}.json"
    )

    # Exclusive creation prevents overwriting
    with output_file.open(
        "x",
        encoding="utf-8"
    ) as file:

        json.dump(
            course,
            file,
            ensure_ascii=False,
            indent=4,
            allow_nan=False
        )


# ==========================================
# Main Process
# ==========================================

def main():

    print("=" * 60)
    print("COURSE BANK MIGRATION")
    print("=" * 60)

    print(f"Source: {SOURCE_FILE}")
    print(f"Output: {OUTPUT_DIR}")
    print(f"Dry Run: {DRY_RUN}")

    # Prevent accidental repeated migration
    if OUTPUT_DIR.exists():

        existing_files = list(
            OUTPUT_DIR.glob("*.json")
        )

        if existing_files:

            raise RuntimeError(
                "The output directory already "
                "contains JSON files. "
                "Migration stopped to prevent "
                "duplicate courses."
            )

    records = read_course_bank()

    if not records:
        raise ValueError("No courses found.")

    conflicts = detect_conflicts(records)

    courses = []

    # Generate permanent course IDs
    for index, record in enumerate(
        records,
        start=START_NUMBER
    ):

        course_id = f"C{index:06d}"

        course = create_course(
            course_id=course_id,
            course_name=record["course_name"],
            aliases=record["aliases"],
            major=record["major"],
            category=record["category"]
        )

        courses.append(course)

        print(
            f"[PREVIEW] {course_id} | "
            f"{course['course_name']} | "
            f"Aliases: {len(course['aliases'])}"
        )

    # Display name conflicts
    print("\n" + "=" * 60)
    print("COURSE NAME CONFLICTS")
    print("=" * 60)

    if conflicts:

        for name, entries in conflicts.items():

            print(f"\n[WARNING] {name}")

            for entry in entries:

                print(
                    f"  Excel Row: "
                    f"{entry['excel_row']} | "
                    f"Course: "
                    f"{entry['course_name']} | "
                    f"Name: "
                    f"{entry['matched_name']}"
                )

    else:

        print("No conflicts detected.")

    # Validate JSON serialization before writing
    for course in courses:

        json.dumps(
            course,
            ensure_ascii=False,
            allow_nan=False
        )

    # Generate JSON files
    if not DRY_RUN:

        OUTPUT_DIR.mkdir(
            parents=True,
            exist_ok=True
        )

        for course in courses:

            save_course_json(course)

            print(
                f"[SAVED] "
                f"{course['course_id']}.json"
            )

    # Migration summary
    total_aliases = sum(
        len(course["aliases"])
        for course in courses
    )

    print("\n" + "=" * 60)
    print("MIGRATION SUMMARY")
    print("=" * 60)

    print(f"Total courses: {len(courses)}")
    print(f"Total aliases: {total_aliases}")
    print(f"Name conflicts: {len(conflicts)}")

    print(
        f"JSON files created: "
        f"{0 if DRY_RUN else len(courses)}"
    )

    if DRY_RUN:

        print(
            "\nDry run completed. "
            "No files were created."
        )

    else:

        print(
            "\nMigration completed successfully."
        )


if __name__ == "__main__":

    main()
