import argparse
import re
import shutil
import sys

from datetime import date, datetime, timezone
from pathlib import Path

from openpyxl import load_workbook


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))


from models.tutoring_session import (
    FEEDBACK_SCORE_FIELDS,
    FEEDBACK_SCORE_RANGES,
    create_tutoring_session,
)

from repositories.student_repository import (
    load_all_students,
    validate_student_directory,
    write_student_json,
)

from repositories.tutoring_repository import (
    TUTORING_LOCK,
    load_all_tutoring_sessions,
    get_tutoring_session_path,
    get_session_report_directory,
    initialize_tutoring_directories,
    validate_session_candidate,
    get_next_session_number,
)

from services.tutoring_session_service import (
    generate_session_id,
    validate_tutoring_history,
    determine_next_phase,
)


# ==========================================
# 1. Configuration
# ==========================================

CHECK_MARKS = {"√", "✓", "✔"}


# ==========================================
# 2. Determine Legacy Phase
# ==========================================

def determine_legacy_phase(
    session_number: int,
    total_sessions: int,
    completed_stage=None,
) -> tuple:

    if completed_stage is None:
        completed_stage = min(total_sessions, 2)

    if (
        type(completed_stage) is not int
        or not 0 <= completed_stage <= 4
        or completed_stage > total_sessions
    ):
        raise ValueError(
            f"Invalid completed_stage: {completed_stage}"
        )

    if completed_stage == 4:
        if session_number <= 3:
            return session_number, True

        return 4, session_number == total_sessions

    if session_number <= completed_stage:
        return session_number, True

    return completed_stage + 1, False


# ==========================================
# 3. Read Legacy Feedback
# ==========================================

def read_legacy_feedback(
    excel_path: Path,
    student: dict,
) -> tuple:

    workbook = load_workbook(
        excel_path,
        data_only=True,
    )

    try:
        worksheet = workbook.active

        excel_name = str(
            worksheet["B2"].value or ""
        ).strip()

        if excel_name != student["name"].strip():
            raise ValueError(
                f"Student name mismatch: {excel_name}"
            )

        feedback = {}

        for row, field in enumerate(
            FEEDBACK_SCORE_FIELDS,
            start=6,
        ):

            selected_scores = []

            for column in range(2, 7):

                value = worksheet.cell(
                    row=row,
                    column=column,
                ).value

                if str(value).strip() in CHECK_MARKS:
                    selected_scores.append(column - 1)

            score = (
                selected_scores[0]
                if len(selected_scores) == 1
                else None
            )

            minimum, maximum = FEEDBACK_SCORE_RANGES[field]

            if (
                score is not None
                and not minimum <= score <= maximum
            ):
                print(
                    f"[WARNING] Invalid historical score: "
                    f"{field}={score}"
                )
                score = None

            if score is None:
                print(
                    f"[WARNING] Missing or ambiguous score: "
                    f"{field}"
                )

            feedback[field] = score

        raw_overall = str(
            worksheet["C12"].value or ""
        ).strip()

        match = re.match(
            r"^(\d{1,3})(?!\d)",
            raw_overall,
        )

        overall_score = (
            int(match.group(1))
            if match
            else None
        )

        if (
            overall_score is not None
            and not 0 <= overall_score <= 100
        ):
            overall_score = None

        feedback["overall_score"] = overall_score

        feedback["recommendations"] = str(
            worksheet["C13"].value or ""
        ).strip()

        return feedback, raw_overall

    finally:
        workbook.close()


# ==========================================
# 4. Find Legacy Feedback Files
# ==========================================

def get_legacy_feedback_files(
    student: dict,
) -> dict:

    student_dir = validate_student_directory(student)

    references = student.get(
        "documents", {}
    ).get(
        "tutoring_feedback", []
    )

    result = {}

    for reference in references:

        if not isinstance(reference, str):
            raise ValueError(
                "Invalid legacy feedback reference."
            )

        path = student_dir / reference

        if (
            not path.resolve().is_relative_to(student_dir)
            or path.is_symlink()
        ):
            raise ValueError(
                f"Invalid feedback path: {reference}"
            )

        if path.suffix.lower() != ".xlsx":
            raise ValueError(
                f"Unsupported feedback file: {reference}"
            )

        match = re.search(
            r"(\d+)\.xlsx$",
            path.name,
            re.IGNORECASE,
        )

        if not match:
            raise ValueError(
                f"Cannot determine session number: "
                f"{path.name}"
            )

        session_number = int(match.group(1))

        if session_number < 1:
            raise ValueError(
                "Invalid historical session number."
            )

        if session_number in result:
            raise ValueError(
                f"Duplicate feedback number: "
                f"{session_number}"
            )

        if not path.is_file():
            raise FileNotFoundError(
                f"Feedback file not found: {path}"
            )

        result[session_number] = path

    return result


# ==========================================
# 5. Build Legacy Session
# ==========================================

def build_legacy_session(
    student: dict,
    session_number: int,
    record: dict,
    total_sessions: int,
    feedback_path: Path,
) -> dict:

    phase, phase_completed = determine_legacy_phase(
        session_number=session_number,
        total_sessions=total_sessions,
        completed_stage=student.get("completed_stage"),
    )

    session_date = date.fromisoformat(
        record["date"]
    )

    timestamp = datetime(
        session_date.year,
        session_date.month,
        session_date.day,
        tzinfo=timezone.utc,
    ).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )

    session = create_tutoring_session(
        session_id=generate_session_id(),
        student_id=student["student_id"],
        session_number=session_number,
        phase=phase,
        language="zh",
    )

    feedback, raw_overall = read_legacy_feedback(
        feedback_path,
        student,
    )

    session["session_info"].update({
        "status": "completed",
        "phase_completed": phase_completed,
        "started_at": timestamp,
        "ended_at": timestamp,
        "duration_minutes": 0,
        "phase_comment": (
            "由 Script 11 迁移历史辅导记录。"
            "辅导阶段、阶段完成情况及语言为迁移设定，"
            "实际辅导时间和时长未记录。"
            f"原始综合评分：{raw_overall}"
        ),
    })

    session["feedback"].update(feedback)

    student_dir = validate_student_directory(student)

    report_dir = get_session_report_directory(
        student,
        session_number,
    )

    report_path = report_dir / feedback_path.name

    session["outputs"]["feedback_excel"] = (
        report_path.relative_to(
            student_dir
        ).as_posix()
    )

    validate_session_candidate(
        student,
        session,
    )

    return session


# ==========================================
# 6. Migrate Single Student
# ==========================================

def migrate_student(
    student: dict,
    dry_run: bool = True,
) -> int:

    records = student.get(
        "tutoring_records", []
    )

    if not records:
        return 0

    total_sessions = len(records)

    with TUTORING_LOCK:

        existing_sessions = load_all_tutoring_sessions(
            student
        )

        # Protect existing sessions.
        # Allow rerunning previously migrated records.

        existing_index = {}

        for session in existing_sessions:

            info = session["session_info"]

            number = info["session_number"]

            if number <= total_sessions:

                if not info.get(
                    "phase_comment", ""
                ).startswith(
                    "由 Script 11 迁移历史辅导记录。"
                ):
                    raise ValueError(
                        f"Session conflict: {number}"
                    )

            existing_index[number] = session

        feedback_files = get_legacy_feedback_files(
            student
        )

        expected_numbers = set(
            range(1, total_sessions + 1)
        )

        if set(feedback_files) != expected_numbers:
            raise ValueError(
                "Historical records and feedback "
                "file numbers do not match."
            )

        pending = []

        for number, record in enumerate(
            records,
            start=1,
        ):

            if number in existing_index:
                continue

            session = build_legacy_session(
                student=student,
                session_number=number,
                record=record,
                total_sessions=total_sessions,
                feedback_path=feedback_files[number],
            )

            pending.append((
                session,
                feedback_files[number],
            ))

        # Validate the complete history before writing.

        candidate_history = existing_sessions + [
            session
            for session, _ in pending
        ]

        candidate_history.sort(
            key=lambda session: session[
                "session_info"
            ]["session_number"]
        )

        validate_tutoring_history(
            candidate_history
        )

        if not pending:
            return 0

        print(
            f"\n[STUDENT] {student['name']}"
            f" | Historical sessions: {total_sessions}"
        )

        # Check all destination paths before writing.

        write_plan = []

        student_dir = validate_student_directory(
            student
        )

        for session, source_path in pending:

            number = session[
                "session_info"
            ]["session_number"]

            session_path = get_tutoring_session_path(
                student,
                number,
            )

            report_path = student_dir / session[
                "outputs"
            ]["feedback_excel"]

            if session_path.exists():
                raise FileExistsError(session_path)

            if report_path.exists():
                raise FileExistsError(report_path)

            write_plan.append((
                session,
                source_path,
                session_path,
                report_path,
            ))

        created_files = []

        try:

            for (
                session,
                source_path,
                session_path,
                report_path,
            ) in write_plan:

                info = session["session_info"]

                print(
                    f"  [SESSION] "
                    f"{info['session_number']:03d}"
                    f" | {info['started_at'][:10]}"
                    f" | Phase {info['phase']}"
                    f" | Score "
                    f"{session['feedback']['overall_score']}"
                )

                if dry_run:
                    continue

                initialize_tutoring_directories(
                    student
                )

                report_path.parent.mkdir(
                    parents=True,
                    exist_ok=True,
                )

                # Exclusive creation prevents overwriting
                # an existing report.

                with report_path.open("xb") as target:

                    created_files.append(report_path)

                    with source_path.open("rb") as source:
                        shutil.copyfileobj(source, target)

                shutil.copystat(
                    source_path,
                    report_path,
                )

                if session_path.exists():
                    raise FileExistsError(session_path)

                write_student_json(
                    session_path,
                    session,
                )

                created_files.append(session_path)

            if not dry_run:

                saved_sessions = load_all_tutoring_sessions(
                    student
                )

                validate_tutoring_history(
                    saved_sessions
                )

                if saved_sessions != candidate_history:
                    raise RuntimeError(
                        "Migration verification failed."
                    )

        except Exception:

            # Roll back only files created by this run.

            for path in reversed(created_files):
                path.unlink(missing_ok=True)

            raise

        next_phase = determine_next_phase(
            candidate_history
        )

        if next_phase is None:

            print("  [NEXT] All phases completed.")

        else:

            next_number = (
                len(candidate_history) + 1
                if dry_run
                else get_next_session_number(student)
            )

            print(
                f"  [NEXT] Session {next_number}"
                f" | Phase {next_phase}"
            )

        return len(pending)


# ==========================================
# 7. Main
# ==========================================

def main():

    parser = argparse.ArgumentParser(
        description="Migrate legacy tutoring sessions."
    )

    parser.add_argument(
        "--apply",
        action="store_true",
        help="Write migrated sessions to disk.",
    )

    args = parser.parse_args()

    dry_run = not args.apply

    print("=" * 60)
    print("Script 11 - Legacy Tutoring Migration")
    print(
        "Mode:",
        "DRY RUN" if dry_run else "APPLY"
    )
    print("=" * 60)

    students = load_all_students()

    migrated_students = 0
    migrated_sessions = 0
    skipped_students = 0
    failed_students = 0

    for student in students:

        try:

            count = migrate_student(
                student,
                dry_run=dry_run,
            )

            if count:

                migrated_students += 1
                migrated_sessions += count

            else:

                skipped_students += 1

        except Exception as error:

            failed_students += 1

            print(
                f"[ERROR] {student['name']}: {error}"
            )

    print("\n" + "=" * 60)
    print("Migration Summary")
    print("=" * 60)

    print(f"Mode: { 'DRY RUN' if dry_run else 'APPLY' }")
    print(f"Students processed: {len(students)}")
    print(f"Students to migrate/migrated: {migrated_students}")
    print(f"Sessions to migrate/migrated: {migrated_sessions}")
    print(f"Skipped students: {skipped_students}")
    print(f"Failed students: {failed_students}")

    if dry_run:
        print("\nRun with --apply to save changes.")

    return 1 if failed_students else 0


if __name__ == "__main__":
    sys.exit(main())