
import sys

from pathlib import Path
from collections import Counter, defaultdict


# ==========================================
# Project Root
# ==========================================

PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


# ==========================================
# Imports
# ==========================================

from repositories.student_repository import (
    load_all_students
)

from repositories.transcript_repository import (
    load_transcript_analysis
)

from repositories.course_repository import (
    load_all_courses
)

from services.course_alias_service import (
    build_alias_index
)

from services.special_course_service import (
    get_excluded_course_ids
)

from services.course_matching_rule_service import (
    get_enabled_matching_rules,
    build_rule_target_index
)

from services.transcript_matching_service import (
    resolve_course_match,
    resolve_course_match_with_rules
)


# ==========================================
# Constants
# ==========================================

TOP_N = 30

MATCHING_METHODS = [
    "canonical",
    "verified_alias",
    "sequence_cleaned",
    "alias",
    "keyword_rule",
    "ambiguous",
    "unmatched"
]


# ==========================================
# Utility Functions
# ==========================================

def percentage(count, total):

    if total == 0:
        return "0.00%"

    return f"{count / total:.2%}"


def print_section(title):

    print()
    print("=" * 80)
    print(title)
    print("=" * 80)


def get_matching_method(result):

    method = result.get("method")

    if method:
        return method

    if result["status"] == "review_required":
        return "ambiguous"

    return "unmatched"


# ==========================================
# Load Historical Course Corpus
# ==========================================

def load_course_corpus(students):

    course_frequency = Counter()

    existing_status = Counter()

    existing_methods = Counter()

    transcript_errors = []

    students_with_transcript = 0

    for student in students:

        try:

            transcript = load_transcript_analysis(
                student
            )

            if transcript is None:
                continue

            students_with_transcript += 1

            for course in transcript.get("courses", []):

                course_name = course.get(
                    "course_name", ""
                ).strip()

                if not course_name:
                    continue

                course_frequency[course_name] += 1

                matching = course.get(
                    "matching", {}
                )

                existing_status[
                    matching.get("status", "pending")
                ] += 1

                existing_methods[
                    matching.get("method") or "none"
                ] += 1

        except (ValueError, OSError) as error:

            transcript_errors.append({
                "student_id": student.get("student_id"),
                "error": str(error)
            })

    return {
        "course_frequency": course_frequency,
        "existing_status": existing_status,
        "existing_methods": existing_methods,
        "students_with_transcript":
            students_with_transcript,
        "transcript_errors": transcript_errors
    }


# ==========================================
# Evaluate Matching Coverage
# ==========================================

def evaluate_matching_coverage(
    course_frequency,
    knowledge_base_courses
):

    excluded_course_ids = get_excluded_course_ids(
        purpose="semantic_matching"
    )

    matching_courses = [
        course
        for course in knowledge_base_courses
        if course["course_id"] not in excluded_course_ids
    ]

    alias_index = build_alias_index(
        matching_courses
    )

    keyword_rules = get_enabled_matching_rules()

    target_index = build_rule_target_index(
        matching_courses
    )

    record_methods = Counter()
    unique_methods = Counter()

    record_status = Counter()
    unique_status = Counter()

    baseline_record_status = Counter()
    baseline_unique_status = Counter()

    rule_record_hits = Counter()
    rule_unique_hits = Counter()

    keyword_courses = defaultdict(list)

    unmatched_courses = Counter()
    ambiguous_courses = Counter()

    warning_counts = Counter()
    warning_courses = []

    keyword_new_records = 0
    keyword_new_unique = 0

    keyword_candidate_records = 0
    keyword_candidate_unique = 0

    keyword_auto_records = 0
    keyword_auto_unique = 0

    total_unique = len(course_frequency)

    for index, (course_name, frequency) in enumerate(
        course_frequency.items(),
        start=1
    ):

        # ----------------------------------
        # Baseline: Without Keyword Rules
        # ----------------------------------

        baseline_result = resolve_course_match(
            course_name=course_name,
            alias_index=alias_index
        )

        baseline_status = baseline_result["status"]

        baseline_record_status[
            baseline_status
        ] += frequency

        baseline_unique_status[
            baseline_status
        ] += 1

        # ----------------------------------
        # Current Matching System
        # ----------------------------------

        result = resolve_course_match_with_rules(
            course_name=course_name,
            alias_index=alias_index,
            knowledge_base_courses=matching_courses,
            keyword_rules=keyword_rules,
            rule_target_index=target_index
        )

        status = result["status"]

        method = get_matching_method(result)

        record_status[status] += frequency
        unique_status[status] += 1

        record_methods[method] += frequency
        unique_methods[method] += 1

        # ----------------------------------
        # Keyword Rule Contribution
        # ----------------------------------

        if method == "keyword_rule":

            if baseline_status == "unmatched":

                keyword_new_records += frequency
                keyword_new_unique += 1

                if result.get("candidates"):

                    keyword_candidate_records += frequency
                    keyword_candidate_unique += 1

                if status == "matched":

                    keyword_auto_records += frequency
                    keyword_auto_unique += 1

            for rule in result.get("matched_rules", []):

                rule_id = rule["rule_id"]

                rule_record_hits[rule_id] += frequency

                rule_unique_hits[rule_id] += 1

                keyword_courses[rule_id].append({
                    "course_name": course_name,
                    "frequency": frequency,
                    "target_course_name":
                        rule["target_course_name"],
                    "status": status
                })

        # ----------------------------------
        # Unmatched Courses
        # ----------------------------------

        if status == "unmatched":

            unmatched_courses[
                course_name
            ] += frequency

        # ----------------------------------
        # Ambiguous Candidates
        # ----------------------------------

        if (
            status == "review_required"
            and len(result.get("candidates", [])) > 1
        ):

            ambiguous_courses[
                course_name
            ] += frequency

        # ----------------------------------
        # Matching Warnings
        # ----------------------------------

        warnings = result.get("warnings", [])

        if warnings:

            for warning in warnings:

                warning_counts[warning] += frequency

            warning_courses.append({
                "course_name": course_name,
                "frequency": frequency,
                "warnings": warnings
            })

        # ----------------------------------
        # Progress
        # ----------------------------------

        if index % 500 == 0 or index == total_unique:

            print(
                f"Evaluated {index:,} / "
                f"{total_unique:,} unique course names"
            )

    return {
        "matching_course_count": len(matching_courses),

        "record_methods": record_methods,
        "unique_methods": unique_methods,

        "record_status": record_status,
        "unique_status": unique_status,

        "baseline_record_status":
            baseline_record_status,

        "baseline_unique_status":
            baseline_unique_status,

        "rule_record_hits": rule_record_hits,
        "rule_unique_hits": rule_unique_hits,

        "keyword_courses": keyword_courses,

        "keyword_new_records": keyword_new_records,
        "keyword_new_unique": keyword_new_unique,

        "keyword_candidate_records":
            keyword_candidate_records,

        "keyword_candidate_unique":
            keyword_candidate_unique,

        "keyword_auto_records": keyword_auto_records,
        "keyword_auto_unique": keyword_auto_unique,

        "unmatched_courses": unmatched_courses,
        "ambiguous_courses": ambiguous_courses,

        "warning_counts": warning_counts,
        "warning_courses": warning_courses
    }


# ==========================================
# Print Distribution
# ==========================================

def print_distribution(
    record_counter,
    unique_counter,
    total_records,
    total_unique,
    keys
):

    print(
        f"{'Method / Status':<24}"
        f"{'Records':>12}"
        f"{'Record %':>12}"
        f"{'Unique':>12}"
        f"{'Unique %':>12}"
    )

    print("-" * 72)

    for key in keys:

        records = record_counter.get(key, 0)

        unique = unique_counter.get(key, 0)

        print(
            f"{key:<24}"
            f"{records:>12,}"
            f"{percentage(records, total_records):>12}"
            f"{unique:>12,}"
            f"{percentage(unique, total_unique):>12}"
        )


# ==========================================
# Print Baseline Comparison
# ==========================================

def print_baseline_comparison(
    results,
    total_records,
    total_unique
):

    print_section("BASELINE COMPARISON")

    for label, baseline, current, total in [

        (
            "Record-level",
            results["baseline_record_status"],
            results["record_status"],
            total_records
        ),

        (
            "Unique-name",
            results["baseline_unique_status"],
            results["unique_status"],
            total_unique
        )
    ]:

        print()
        print(label)
        print("-" * 60)

        for status in [
            "matched",
            "review_required",
            "unmatched"
        ]:

            before = baseline.get(status, 0)

            after = current.get(status, 0)

            print(
                f"{status:<20}"
                f"{before:>8,} -> {after:>8,}"
                f" ({after - before:+,})"
            )

        before_rate = (
            baseline["matched"] / total
            if total else 0
        )

        after_rate = (
            current["matched"] / total
            if total else 0
        )

        print()

        print(
            "Automatic Matching Rate: "
            f"{before_rate:.2%} -> {after_rate:.2%}"
        )

        print(
            "Improvement: "
            f"{(after_rate - before_rate) * 100:+.2f} pp"
        )


# ==========================================
# Print Keyword Rule Statistics
# ==========================================

def print_keyword_statistics(
    results,
    total_records,
    total_unique
):

    print_section("KEYWORD RULE CONTRIBUTION")

    print(
        "New rule-hit records: "
        f"{results['keyword_new_records']:,}"
    )

    print(
        "New rule-hit unique names: "
        f"{results['keyword_new_unique']:,}"
    )

    print(
        "New records with candidates: "
        f"{results['keyword_candidate_records']:,}"
    )

    print(
        "New unique names with candidates: "
        f"{results['keyword_candidate_unique']:,}"
    )

    print(
        "New automatic matches: "
        f"{results['keyword_auto_records']:,}"
    )

    print(
        "New automatic unique matches: "
        f"{results['keyword_auto_unique']:,}"
    )

    print()

    print_distribution(
        record_counter=results["rule_record_hits"],
        unique_counter=results["rule_unique_hits"],
        total_records=total_records,
        total_unique=total_unique,
        keys=sorted(results["rule_record_hits"])
    )

    print(
        "\nNote: Rule hits may overlap when "
        "multiple rules match the same course."
    )

    print_section("KEYWORD MATCHING EXAMPLES")

    for rule_id, courses in sorted(
        results["keyword_courses"].items()
    ):

        print()
        print(f"Rule: {rule_id}")
        print("-" * 60)

        sorted_courses = sorted(
            courses,
            key=lambda item: -item["frequency"]
        )

        for course in sorted_courses[:10]:

            print(
                f"{course['frequency']:>5} | "
                f"{course['course_name']} -> "
                f"{course['target_course_name']} "
                f"[{course['status']}]"
            )


# ==========================================
# Print Frequent Courses
# ==========================================

def print_frequent_courses(title, counter):

    print_section(title)

    if not counter:

        print("No courses found.")

        return

    for index, (name, count) in enumerate(
        counter.most_common(TOP_N),
        start=1
    ):

        print(
            f"{index:>3}. "
            f"{count:>6,} | {name}"
        )


# ==========================================
# Main
# ==========================================

def main():

    print_section("COURSE MATCHING COVERAGE EVALUATION")

    print("Loading students...")

    students = load_all_students()

    print("Loading knowledge base...")

    knowledge_base_courses = load_all_courses()

    print("Loading historical transcripts...")

    corpus = load_course_corpus(students)

    course_frequency = corpus["course_frequency"]

    total_records = sum(
        course_frequency.values()
    )

    total_unique = len(course_frequency)

    print_section("DATASET OVERVIEW")

    print(f"Total students: {len(students):,}")

    print(
        "Students with transcript: "
        f"{corpus['students_with_transcript']:,}"
    )

    print(
        "Knowledge base courses: "
        f"{len(knowledge_base_courses):,}"
    )

    print(f"Total course records: {total_records:,}")

    print(f"Unique course names: {total_unique:,}")

    print(
        "Transcript loading errors: "
        f"{len(corpus['transcript_errors']):,}"
    )

    for error in corpus["transcript_errors"]:

        print(
            f"WARNING: {error['student_id']} | "
            f"{error['error']}"
        )

    print_section("EXISTING STORED MATCHING STATUS")

    for status, count in (
        corpus["existing_status"].most_common()
    ):

        print(f"{status:<24} {count:>10,}")

    print_section("START READ-ONLY EVALUATION")

    results = evaluate_matching_coverage(
        course_frequency=course_frequency,
        knowledge_base_courses=knowledge_base_courses
    )

    print(
        "Eligible automatic matching targets: "
        f"{results['matching_course_count']:,}"
    )

    print_section("MATCHING METHOD DISTRIBUTION")

    print_distribution(
        record_counter=results["record_methods"],
        unique_counter=results["unique_methods"],
        total_records=total_records,
        total_unique=total_unique,
        keys=MATCHING_METHODS
    )

    print_section("MATCHING STATUS DISTRIBUTION")

    print_distribution(
        record_counter=results["record_status"],
        unique_counter=results["unique_status"],
        total_records=total_records,
        total_unique=total_unique,
        keys=[
            "matched",
            "review_required",
            "unmatched"
        ]
    )

    print_baseline_comparison(
        results,
        total_records,
        total_unique
    )

    print_keyword_statistics(
        results,
        total_records,
        total_unique
    )

    print_frequent_courses(
        "TOP UNMATCHED COURSES",
        results["unmatched_courses"]
    )

    print_frequent_courses(
        "TOP AMBIGUOUS COURSES",
        results["ambiguous_courses"]
    )

    print_section("MATCHING WARNINGS")

    for warning, count in (
        results["warning_counts"].most_common()
    ):

        print(f"{count:>8,} | {warning}")

    print_section("WARNING EXAMPLES")

    warning_courses = sorted(
        results["warning_courses"],
        key=lambda item: -item["frequency"]
    )

    for course in warning_courses[:TOP_N]:

        print(
            f"{course['frequency']:>6,} | "
            f"{course['course_name']} | "
            f"{'; '.join(course['warnings'])}"
        )

    print_section("EVALUATION COMPLETED")

    print("Read-only evaluation completed.")

    print("No transcript records were modified.")

    print("No knowledge base courses were created.")

    print("No matching results were saved.")


if __name__ == "__main__":

    main()
