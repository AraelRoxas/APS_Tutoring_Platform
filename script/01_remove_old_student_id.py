
import re
from pathlib import Path


# ==========================================
# Configuration
# ==========================================

SOURCE_DIR = Path(r"D:\APS_Tutoring_Platform\data\students\temp")

STUDENTS_DIR = Path(
    r"D:\APS_Tutoring_Platform\data\students"
)

START_NUMBER = 1

PREFIX = "BR"

DRY_RUN = False

ID_PATTERN = re.compile(r"_(HQ|BR)([0-9]{6,})$")


# ==========================================
# Get Next Available Student Number
# ==========================================

def get_next_student_number():

    max_number = 0

    scan_dirs = {
        SOURCE_DIR,
        STUDENTS_DIR / "in_progress",
        STUDENTS_DIR / "completed"
    }

    for directory in scan_dirs:

        if not directory.is_dir():
            continue

        for folder in directory.iterdir():

            if not folder.is_dir():
                continue

            match = ID_PATTERN.search(folder.name)

            if match and match.group(1) == PREFIX:

                number = int(match.group(2))

                max_number = max(max_number, number)

    return max(START_NUMBER, max_number + 1)


# ==========================================
# Assign Student IDs
# ==========================================

def assign_student_ids():

    if not SOURCE_DIR.is_dir():
        raise ValueError(f"目录不存在：{SOURCE_DIR}")

    next_number = get_next_student_number()

    success_count = 0
    skipped_count = 0
    failed_count = 0

    print(f"Starting number: {PREFIX}{next_number:06d}")
    print(f"Dry Run: {DRY_RUN}\n")

    for folder in sorted(SOURCE_DIR.iterdir()):

        if not folder.is_dir() or folder.is_symlink():
            continue

        # Skip students with existing IDs
        if ID_PATTERN.search(folder.name):

            print(f"[SKIP] {folder.name}")

            skipped_count += 1
            continue

        # Generate new student ID
        student_code = f"{PREFIX}{next_number:06d}"

        new_name = f"{folder.name}_{student_code}"

        target_path = folder.parent / new_name

        # Prevent overwriting existing folders
        if target_path.exists():

            print(f"[CONFLICT] {new_name}")

            failed_count += 1
            next_number += 1
            continue

        # Preview or rename the folder
        if DRY_RUN:

            print(
                f"[PREVIEW] {folder.name} -> {new_name}"
            )

        else:

            try:

                folder.rename(target_path)

                print(
                    f"[SUCCESS] {folder.name} -> {new_name}"
                )

            except OSError as error:

                print(f"[ERROR] {folder.name}: {error}")

                failed_count += 1
                next_number += 1
                continue

        success_count += 1
        next_number += 1

    # Display processing summary
    print("\n" + "=" * 50)
    print("Processing Summary")
    print("=" * 50)

    print(f"Processed: {success_count}")
    print(f"Skipped: {skipped_count}")
    print(f"Failed: {failed_count}")
    print(f"Next Number: {next_number}")
    print(f"Dry Run: {DRY_RUN}")


# ==========================================
# Main
# ==========================================

if __name__ == "__main__":

    assign_student_ids()
