import sys

from pathlib import Path
from collections import Counter

PROJECT_ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(PROJECT_ROOT))

from repositories.student_repository import (
    load_all_students
)

from repositories.transcript_repository import (
    load_transcript_analysis
)

from repositories.course_repository import (
    load_all_courses
)

from services.transcript_service import (
    synchronize_transcript_context,
    get_transcript_statistical_eligibility
)


def main():

    students = load_all_students()

    courses = load_all_courses()

    reasons = Counter()

    transcript_statuses = Counter()

    matching_statuses = Counter()

    valid_students = 0

    excluded_students = 0

    students_with_transcript = 0

    print("\n" + "=" * 60)

    print("COURSE COMMONALITY DIAGNOSTICS")

    print("=" * 60)

    print(f"Total Students: {len(students)}")

    print(f"Knowledge Base Courses: {len(courses)}")

    for student in students:

        try:

            transcript = load_transcript_analysis(
                student
            )

            if transcript is None:

                reasons["missing_transcript"] += 1

                excluded_students += 1

                continue

            students_with_transcript += 1

            transcript = synchronize_transcript_context(
                transcript=transcript,
                student=student
            )

            transcript_statuses[
                transcript.get(
                    "transcript_status",
                    "unknown"
                )
            ] += 1

            for course in transcript.get("courses", []):

                status = course.get(
                    "matching", {}
                ).get("status", "unknown")

                matching_statuses[status] += 1

            result = get_transcript_statistical_eligibility(
                transcript=transcript,
                knowledge_base_courses=courses
            )

            if result["eligible"]:

                valid_students += 1

            else:

                excluded_students += 1

                for reason in result["reasons"]:

                    reasons[reason] += 1

        except (ValueError, OSError, TypeError, KeyError) as error:

            reasons["loading_error"] += 1

            excluded_students += 1

            print(
                f"Error: "
                f"{student.get('student_id')} | "
                f"{error}"
            )

    print("\n--- Student Summary ---")

    print(f"Total Students: {len(students)}")

    print(
        f"Students with Transcript: "
        f"{students_with_transcript}"
    )

    print(f"Valid Students: {valid_students}")

    print(f"Excluded Students: {excluded_students}")

    print("\n--- Exclusion Reasons ---")

    for reason, count in reasons.most_common():

        print(f"{reason:<35} {count}")

    print("\n--- Transcript Status ---")

    for status, count in transcript_statuses.most_common():

        print(f"{status:<35} {count}")

    print("\n--- Course Matching Status ---")

    for status, count in matching_statuses.most_common():

        print(f"{status:<35} {count}")

    print("=" * 60)


if __name__ == "__main__":

    main()