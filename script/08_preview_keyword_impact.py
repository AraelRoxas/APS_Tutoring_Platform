
import sys

from pathlib import Path


PROJECT_ROOT = Path(
    __file__
).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:

    sys.path.insert(
        0,
        str(PROJECT_ROOT)
    )


from repositories.course_repository import (
    load_all_courses
)

from services.course_matching_rule_management_service import (
    get_matching_rule_config
)

from services.course_matching_analysis_service import (
    load_historical_course_corpus,
    preview_add_rule_keywords,
    get_impact_courses,
    get_impact_course_table
)


# ==========================================
# Test Configuration
# ==========================================

RULE_ID = "M001"

NEW_KEYWORDS = [
    "中国特色社会主义",
    "国家安全教育",
    "国防教育"
]


# ==========================================
# Main
# ==========================================

def main():

    print("=" * 80)
    print("KEYWORD IMPACT PREVIEW")
    print("=" * 80)

    print("\nLoading historical corpus...")

    corpus = load_historical_course_corpus()

    print(
        "Total records:",
        corpus["total_records"]
    )

    print(
        "Unique names:",
        corpus["unique_course_names"]
    )

    print(
        "Loading errors:",
        len(corpus["errors"])
    )

    if corpus["errors"]:

        print(
            "WARNING: Corpus evaluation "
            "is incomplete."
        )

    config = get_matching_rule_config()

    knowledge_base_courses = (
        load_all_courses()
    )

    print("\nEvaluating keyword impact...")

    result = preview_add_rule_keywords(
        corpus=corpus,

        config=config,

        rule_id=RULE_ID,

        keywords=NEW_KEYWORDS,

        knowledge_base_courses=
            knowledge_base_courses
    )

    impact = result["impact"]

    print("\nTarget Rule:", result["rule_id"])

    print(
        "Target Course:",
        result["target_course_name"]
    )

    print(
        "Added Keywords:",
        result["added_keywords"]
    )

    # --------------------------------------
    # Metric Comparison
    # --------------------------------------

    print("\n" + "=" * 80)
    print("METRIC COMPARISON")
    print("=" * 80)

    before = impact["before_metrics"]

    after = impact["after_metrics"]

    changes = impact["metric_changes"]

    for key in before:

        if key.endswith("_rate"):

            print(
                f"{key:<35}"
                f"{before[key]:>10.2%} -> "
                f"{after[key]:>10.2%} "
                f"({changes[key] * 100:+.2f} pp)"
            )

        else:

            print(
                f"{key:<35}"
                f"{before[key]:>10,} -> "
                f"{after[key]:>10,} "
                f"({changes[key]:+,})"
            )

    # --------------------------------------
    # Impact Summary
    # --------------------------------------

    print("\n" + "=" * 80)
    print("IMPACT SUMMARY")
    print("=" * 80)

    for category, counts in (
        impact["impact_summary"].items()
    ):

        print(
            f"{category:<30}"
            f"Records: {counts['records']:>6,}"
            f" | Unique: {counts['unique']:>6,}"
        )

    # --------------------------------------
    # Newly Covered Courses
    # --------------------------------------

    print("\n" + "=" * 80)
    print("NEWLY COVERED COURSES")
    print("=" * 80)

    courses = get_impact_courses(
        impact=impact,

        category="newly_covered",

        limit=None
    )

    for row in get_impact_course_table(
        courses
    ):

        print(
            f"{row['Frequency']:>5} | "
            f"{row['Course Name']} | "
            f"{row['Before Status']} -> "
            f"{row['After Status']} | "
            f"{row['After Target']}"
        )

    # --------------------------------------
    # New Conflicts
    # --------------------------------------

    print("\n" + "=" * 80)
    print("NEW CONFLICTS")
    print("=" * 80)

    conflicts = get_impact_courses(
        impact=impact,

        category="new_conflicts",

        limit=None
    )

    for row in get_impact_course_table(
        conflicts
    ):

        print(
            f"{row['Frequency']:>5} | "
            f"{row['Course Name']} | "
            f"{row['After Target']} | "
            f"{row['Warnings']}"
        )

    # --------------------------------------
    # Lost Coverage
    # --------------------------------------

    print("\n" + "=" * 80)
    print("LOST COVERAGE")
    print("=" * 80)

    lost = get_impact_courses(
        impact=impact,

        category="lost_coverage",

        limit=None
    )

    for row in get_impact_course_table(lost):

        print(
            f"{row['Frequency']:>5} | "
            f"{row['Course Name']} | "
            f"{row['Before Target']} -> "
            f"{row['After Target']}"
        )

    # --------------------------------------
    # All Changed Courses
    # --------------------------------------

    print("\n" + "=" * 80)
    print("ALL CHANGED COURSES")
    print("=" * 80)

    changed = get_impact_courses(
        impact=impact,
        limit=None
    )

    for row in get_impact_course_table(changed):

        print(
            f"{row['Frequency']:>5} | "
            f"{row['Course Name']} | "
            f"{row['Before Target']} -> "
            f"{row['After Target']} | "
            f"{row['Impact']}"
        )

    print(
        "\nTotal affected records:",
        impact["changed_records"]
    )

    print(
        "Total affected unique names:",
        impact["changed_unique"]
    )

    print("\nPreview completed.")

    print("No matching rules were saved.")

    print("No transcript records were modified.")


if __name__ == "__main__":

    main()
