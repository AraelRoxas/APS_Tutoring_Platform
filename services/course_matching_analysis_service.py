
from collections import Counter
import re

from repositories.student_repository import (
    load_all_students
)

from repositories.transcript_repository import (
    load_transcript_analysis
)

from repositories.course_repository import (
    load_all_courses
)

from services.course_normalization_service import (
    generate_matching_key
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

from services.course_suffix_service import (
    load_suffix_rules,
    validate_suffix_rules
)

from services.transcript_matching_service import (
    resolve_course_match_with_rules
)


# ==========================================
# Constants
# ==========================================

SEARCH_STATUSES = [
    "all",
    "matched",
    "review_required",
    "unmatched"
]

SEARCH_METHODS = [
    "all",
    "canonical",
    "alias",
    "sequence_cleaned",
    "keyword_rule",
    "suffix_cleaned",
    "ambiguous",
    "unmatched"
]


# ==========================================
# Load Historical Course Corpus
# ==========================================

def load_historical_course_corpus() -> dict:

    students = load_all_students()

    corpus_index = {}

    errors = []

    students_with_transcript = 0

    total_records = 0

    for student in students:

        student_id = student["student_id"]

        try:

            transcript = load_transcript_analysis(
                student
            )

        except (ValueError, OSError) as error:

            errors.append({
                "student_id": student_id,
                "error": str(error)
            })

            continue

        if transcript is None:
            continue

        students_with_transcript += 1

        for course in transcript.get("courses", []):

            course_name = course.get(
                "course_name", ""
            ).strip()

            if not course_name:
                continue

            total_records += 1

            if course_name not in corpus_index:

                corpus_index[course_name] = {
                    "course_name": course_name,

                    "matching_key":
                        generate_matching_key(
                            course_name
                        ),

                    "frequency": 0,

                    "student_ids": set(),

                    "stored_status_counts":
                        Counter()
                }

            item = corpus_index[course_name]

            item["frequency"] += 1

            item["student_ids"].add(
                student_id
            )

            stored_status = course.get(
                "matching", {}
            ).get(
                "status", "pending"
            )

            item["stored_status_counts"][
                stored_status
            ] += 1

    courses = []

    for item in corpus_index.values():

        courses.append({
            "course_name":
                item["course_name"],

            "matching_key":
                item["matching_key"],

            "frequency":
                item["frequency"],

            "student_count":
                len(item["student_ids"]),

            "stored_status_counts":
                dict(item["stored_status_counts"])
        })

    courses.sort(
        key=lambda item: (
            -item["frequency"],
            item["course_name"]
        )
    )

    return {
        "total_students": len(students),

        "students_with_transcript":
            students_with_transcript,

        "total_records": total_records,

        "unique_course_names": len(courses),

        "courses": courses,

        "errors": errors
    }


# ==========================================
# Resolve Matching Method
# ==========================================

def get_evaluated_matching_method(
    result: dict
) -> str:

    method = result.get("method")

    if method:
        return method

    if result["status"] == "review_required":

        return "ambiguous"

    return "unmatched"


# ==========================================
# Evaluate Historical Corpus
# ==========================================

def evaluate_historical_course_corpus(
    corpus: dict,
    knowledge_base_courses: list[dict] | None = None,
    config: dict | None = None,
    suffix_rules: dict | None = None
) -> dict:

    if suffix_rules is None:
        suffix_rules = load_suffix_rules()
    else:
        validate_suffix_rules(suffix_rules)

    if knowledge_base_courses is None:

        knowledge_base_courses = (
            load_all_courses()
        )

    excluded_ids = get_excluded_course_ids(
        purpose="semantic_matching"
    )

    matching_courses = [
        course

        for course in knowledge_base_courses

        if course["course_id"]
        not in excluded_ids
    ]

    alias_index = build_alias_index(
        matching_courses
    )

    keyword_rules = get_enabled_matching_rules(
        config
    )

    target_index = build_rule_target_index(
        matching_courses
    )

    course_index = {
        course["course_id"]: course

        for course in matching_courses
    }

    evaluated_courses = []

    record_status_counts = Counter()

    unique_status_counts = Counter()

    record_method_counts = Counter()

    unique_method_counts = Counter()

    for item in corpus["courses"]:

        result = resolve_course_match_with_rules(
            course_name=item["course_name"],

            alias_index=alias_index,

            knowledge_base_courses=
                matching_courses,

            keyword_rules=keyword_rules,

            rule_target_index=target_index,
            suffix_rules=suffix_rules,
            course_index=course_index
        )

        status = result["status"]

        method = get_evaluated_matching_method(
            result
        )

        course_id = result.get("course_id")

        matched_course = course_index.get(
            course_id
        )

        candidates = result.get(
            "candidates", []
        )

        candidate_names = list(dict.fromkeys(
            candidate["course_name"]

            for candidate in candidates

            if candidate.get("course_name")
        ))

        target_course_name = (
            matched_course["course_name"]
            if matched_course is not None
            else None
        )

        evaluated_item = {
            **item,

            "matching_status": status,

            "matching_method": method,

            "course_id": course_id,

            "target_course_name":
                target_course_name,

            "candidate_count":
                len(candidates),

            "candidate_names":
                candidate_names,

            "matched_rules":
                result.get("matched_rules", []),

            "warnings":
                result.get("warnings", [])
        }

        evaluated_courses.append(
            evaluated_item
        )

        frequency = item["frequency"]

        record_status_counts[
            status
        ] += frequency

        unique_status_counts[
            status
        ] += 1

        record_method_counts[
            method
        ] += frequency

        unique_method_counts[
            method
        ] += 1

    return {
        "total_students":
            corpus["total_students"],

        "students_with_transcript":
            corpus["students_with_transcript"],

        "total_records":
            corpus["total_records"],

        "unique_course_names":
            corpus["unique_course_names"],

        "knowledge_base_course_count":
            len(knowledge_base_courses),

        "eligible_target_count":
            len(matching_courses),

        "record_status_counts":
            dict(record_status_counts),

        "unique_status_counts":
            dict(unique_status_counts),

        "record_method_counts":
            dict(record_method_counts),

        "unique_method_counts":
            dict(unique_method_counts),

        "courses":
            evaluated_courses,

        "errors":
            corpus["errors"]
    }


# ==========================================
# Normalize Search Keywords
# ==========================================

def normalize_search_keywords(
    query: str
) -> list[str]:

    if not isinstance(query, str):

        raise ValueError(
            "Search query must be a string."
        )

    keywords = re.split(
        r"[,，;；\n\r]+",
        query
    )

    result = []

    seen = set()

    for keyword in keywords:

        key = generate_matching_key(
            keyword.strip()
        )

        if not key:
            continue

        if key in seen:
            continue

        seen.add(key)

        result.append(key)

    return result


# ==========================================
# Search Historical Courses
# ==========================================

def search_historical_courses(
    evaluated_corpus: dict,
    query: str = "",
    matching_status: str = "all",
    matching_method: str = "all",
    target_course_name: str | None = None,
    min_frequency: int = 1,
    search_mode: str = "any",
    limit: int | None = 200
) -> dict:

    if matching_status not in SEARCH_STATUSES:

        raise ValueError(
            f"Invalid matching status: "
            f"{matching_status}"
        )

    if matching_method not in SEARCH_METHODS:

        raise ValueError(
            f"Invalid matching method: "
            f"{matching_method}"
        )

    if search_mode not in ("any", "all"):

        raise ValueError(
            "Search mode must be any or all."
        )

    if (
        type(min_frequency) is not int
        or min_frequency < 1
    ):

        raise ValueError(
            "Minimum frequency must be "
            "a positive integer."
        )

    if limit is not None and (
        type(limit) is not int
        or limit < 1
    ):

        raise ValueError(
            "Limit must be a positive integer "
            "or None."
        )

    search_keywords = normalize_search_keywords(
        query
    )

    target_key = (
        generate_matching_key(target_course_name)

        if target_course_name

        else None
    )

    results = []

    for course in evaluated_corpus["courses"]:

        # ----------------------------------
        # Frequency Filter
        # ----------------------------------

        if course["frequency"] < min_frequency:
            continue

        # ----------------------------------
        # Status Filter
        # ----------------------------------

        if (
            matching_status != "all"

            and course["matching_status"]
            != matching_status
        ):

            continue

        # ----------------------------------
        # Method Filter
        # ----------------------------------

        if (
            matching_method != "all"

            and course["matching_method"]
            != matching_method
        ):

            continue

        # ----------------------------------
        # Target Course Filter
        # ----------------------------------

        if target_key is not None:

            target_names = list(
                course["candidate_names"]
            )

            if course["target_course_name"]:

                target_names.append(
                    course["target_course_name"]
                )

            target_keys = {
                generate_matching_key(name)

                for name in target_names
            }

            if target_key not in target_keys:
                continue

        # ----------------------------------
        # Keyword Search
        # ----------------------------------

        if search_keywords:

            course_key = course["matching_key"]

            keyword_hits = [
                keyword in course_key

                for keyword in search_keywords
            ]

            if (
                search_mode == "any"
                and not any(keyword_hits)
            ):

                continue

            if (
                search_mode == "all"
                and not all(keyword_hits)
            ):

                continue

        results.append(course)

    results.sort(
        key=lambda item: (
            -item["frequency"],
            item["course_name"]
        )
    )

    total_unique = len(results)

    total_records = sum(
        item["frequency"]

        for item in results
    )

    displayed_results = (
        results[:limit]

        if limit is not None

        else results
    )

    return {
        "total_unique": total_unique,

        "total_records": total_records,

        "displayed_count":
            len(displayed_results),

        "is_truncated":
            len(displayed_results) < total_unique,

        "courses": displayed_results
    }


# ==========================================
# Build Search Result Table
# ==========================================

def get_historical_course_table(
    search_result: dict
) -> list[dict]:

    rows = []

    for course in search_result["courses"]:

        target = (
            course["target_course_name"]

            or " / ".join(
                course["candidate_names"]
            )

            or "-"
        )

        rule_ids = list(dict.fromkeys(
            rule["rule_id"]

            for rule in course["matched_rules"]
        ))

        rows.append({
            "Course Name":
                course["course_name"],

            "Frequency":
                course["frequency"],

            "Students":
                course["student_count"],

            "Matching Status":
                course["matching_status"],

            "Matching Method":
                course["matching_method"],

            "Target Course":
                target,

            "Candidates":
                course["candidate_count"],

            "Rule IDs":
                ", ".join(rule_ids) or "-",

            "Warnings":
                "; ".join(course["warnings"])
                or "-"
        })

    return rows


# ==========================================
# Build Complete Search Corpus
# ==========================================

def build_historical_course_search_corpus(
    config: dict | None = None
) -> dict:

    corpus = load_historical_course_corpus()

    return evaluate_historical_course_corpus(
        corpus=corpus,
        config=config
    )


# ==========================================
# Keyword Impact Analysis
# ==========================================

IMPACT_CATEGORIES = [
    "newly_covered",
    "lost_coverage",
    "new_automatic_matches",
    "lost_automatic_matches",
    "new_conflicts",
    "resolved_conflicts",
    "target_changed",
    "rule_hits_changed"
]


# ==========================================
# Coverage Helpers
# ==========================================

def has_matching_coverage(course: dict) -> bool:

    return (
        course["matching_status"] == "matched"
        or course["candidate_count"] > 0
    )


def has_matching_conflict(course: dict) -> bool:

    return (
        course["matching_status"]
        == "review_required"

        and course["candidate_count"] > 1
    )


def get_matching_target_keys(
    course: dict
) -> set[str]:

    names = list(
        course["candidate_names"]
    )

    target_name = course.get(
        "target_course_name"
    )

    if target_name:
        names.append(target_name)

    return {
        generate_matching_key(name)

        for name in names

        if name
    }


def get_matched_rule_ids(
    course: dict
) -> set[str]:

    return {
        rule["rule_id"]

        for rule in course.get(
            "matched_rules", []
        )
    }


def get_rule_hit_signature(
    course: dict
) -> tuple:

    return tuple(sorted(
        (
            rule["rule_id"],

            tuple(sorted(
                rule.get(
                    "matched_keywords", []
                )
            ))
        )

        for rule in course.get(
            "matched_rules", []
        )
    ))


# ==========================================
# Coverage Metrics
# ==========================================

def calculate_coverage_metrics(
    evaluated_corpus: dict
) -> dict:

    total_records = (
        evaluated_corpus["total_records"]
    )

    total_unique = (
        evaluated_corpus["unique_course_names"]
    )

    covered_records = 0

    covered_unique = 0

    conflict_records = 0

    conflict_unique = 0

    for course in evaluated_corpus["courses"]:

        frequency = course["frequency"]

        if has_matching_coverage(course):

            covered_records += frequency

            covered_unique += 1

        if has_matching_conflict(course):

            conflict_records += frequency

            conflict_unique += 1

    record_status = evaluated_corpus[
        "record_status_counts"
    ]

    unique_status = evaluated_corpus[
        "unique_status_counts"
    ]

    matched_records = record_status.get(
        "matched", 0
    )

    matched_unique = unique_status.get(
        "matched", 0
    )

    return {
        "total_records": total_records,

        "total_unique": total_unique,

        "matched_records": matched_records,

        "matched_unique": matched_unique,

        "review_required_records":
            record_status.get(
                "review_required", 0
            ),

        "review_required_unique":
            unique_status.get(
                "review_required", 0
            ),

        "unmatched_records":
            record_status.get(
                "unmatched", 0
            ),

        "unmatched_unique":
            unique_status.get(
                "unmatched", 0
            ),

        "covered_records": covered_records,

        "covered_unique": covered_unique,

        "conflict_records": conflict_records,

        "conflict_unique": conflict_unique,

        "automatic_matching_rate":
            matched_records / total_records
            if total_records else 0.0,

        "unique_automatic_matching_rate":
            matched_unique / total_unique
            if total_unique else 0.0,

        "coverage_rate":
            covered_records / total_records
            if total_records else 0.0,

        "unique_coverage_rate":
            covered_unique / total_unique
            if total_unique else 0.0
    }


# ==========================================
# Build Impact Record
# ==========================================

def build_impact_record(
    before: dict,
    after: dict,
    categories: list[str]
) -> dict:

    return {
        "course_name":
            before["course_name"],

        "frequency":
            before["frequency"],

        "student_count":
            before["student_count"],

        "before_status":
            before["matching_status"],

        "after_status":
            after["matching_status"],

        "before_method":
            before["matching_method"],

        "after_method":
            after["matching_method"],

        "before_course_id":
            before["course_id"],

        "after_course_id":
            after["course_id"],

        "before_target":
            before["target_course_name"],

        "after_target":
            after["target_course_name"],

        "before_candidates":
            before["candidate_names"],

        "after_candidates":
            after["candidate_names"],

        "before_rule_ids":
            sorted(
                get_matched_rule_ids(before)
            ),

        "after_rule_ids":
            sorted(
                get_matched_rule_ids(after)
            ),

        "before_warnings":
            before["warnings"],

        "after_warnings":
            after["warnings"],

        "impact_categories":
            categories
    }


# ==========================================
# Compare Evaluated Corpora
# ==========================================

def compare_evaluated_corpora(
    before_corpus: dict,
    after_corpus: dict
) -> dict:

    before_index = {
        course["course_name"]: course

        for course in before_corpus["courses"]
    }

    after_index = {
        course["course_name"]: course

        for course in after_corpus["courses"]
    }

    if set(before_index) != set(after_index):

        raise ValueError(
            "Cannot compare different "
            "historical course corpora."
        )

    for field in [
        "total_records",
        "unique_course_names",
        "total_students",
        "students_with_transcript"
    ]:

        if before_corpus[field] != after_corpus[field]:

            raise ValueError(
                f"Corpus mismatch: {field}"
            )

    impact_summary = {
        category: {
            "records": 0,
            "unique": 0
        }

        for category in IMPACT_CATEGORIES
    }

    changed_courses = []

    for course_name, before in (
        before_index.items()
    ):

        after = after_index[course_name]

        if (
            before["frequency"]
            != after["frequency"]

            or before["student_count"]
            != after["student_count"]
        ):

            raise ValueError(
                "Corpus frequency or student "
                f"count changed: {course_name}"
            )

        categories = []

        before_covered = (
            has_matching_coverage(before)
        )

        after_covered = (
            has_matching_coverage(after)
        )

        before_matched = (
            before["matching_status"]
            == "matched"
        )

        after_matched = (
            after["matching_status"]
            == "matched"
        )

        before_conflict = (
            has_matching_conflict(before)
        )

        after_conflict = (
            has_matching_conflict(after)
        )

        # ----------------------------------
        # Coverage Changes
        # ----------------------------------

        if not before_covered and after_covered:

            categories.append(
                "newly_covered"
            )

        if before_covered and not after_covered:

            categories.append(
                "lost_coverage"
            )

        # ----------------------------------
        # Automatic Matching Changes
        # ----------------------------------

        if not before_matched and after_matched:

            categories.append(
                "new_automatic_matches"
            )

        if before_matched and not after_matched:

            categories.append(
                "lost_automatic_matches"
            )

        # ----------------------------------
        # Conflict Changes
        # ----------------------------------

        if not before_conflict and after_conflict:

            categories.append(
                "new_conflicts"
            )

        if before_conflict and not after_conflict:

            categories.append(
                "resolved_conflicts"
            )

        # ----------------------------------
        # Target Changes
        # ----------------------------------

        if (
            get_matching_target_keys(before)
            != get_matching_target_keys(after)

            or before["course_id"]
            != after["course_id"]
        ):

            categories.append(
                "target_changed"
            )

        # ----------------------------------
        # Rule Hit Changes
        # ----------------------------------

        if (
            get_rule_hit_signature(before)
            != get_rule_hit_signature(after)
        ):

            categories.append(
                "rule_hits_changed"
            )

        # ----------------------------------
        # Detect Other Matching Changes
        # ----------------------------------

        has_other_changes = any(
            before.get(field) != after.get(field)

            for field in [
                "matching_status",
                "matching_method",
                "candidate_count",
                "warnings"
            ]
        )

        if not categories and not has_other_changes:
            continue

        # ----------------------------------
        # Collect Impact
        # ----------------------------------

        frequency = before["frequency"]

        for category in categories:

            impact_summary[category][
                "records"
            ] += frequency

            impact_summary[category][
                "unique"
            ] += 1

        changed_courses.append(
            build_impact_record(
                before=before,
                after=after,
                categories=categories
            )
        )

    changed_courses.sort(
        key=lambda item: (
            -item["frequency"],
            item["course_name"]
        )
    )

    before_metrics = calculate_coverage_metrics(
        before_corpus
    )

    after_metrics = calculate_coverage_metrics(
        after_corpus
    )

    metric_changes = {
        key: after_metrics[key] - value

        for key, value in before_metrics.items()
    }

    return {
        "before_metrics": before_metrics,

        "after_metrics": after_metrics,

        "metric_changes": metric_changes,

        "impact_summary": impact_summary,

        "changed_unique":
            len(changed_courses),

        "changed_records":
            sum(
                course["frequency"]

                for course in changed_courses
            ),

        "changed_courses":
            changed_courses,

        "corpus_errors":
            before_corpus.get("errors", [])
    }


# ==========================================
# Evaluate Configuration Impact
# ==========================================

def evaluate_matching_rule_impact(
    corpus: dict,
    before_config: dict,
    after_config: dict,
    knowledge_base_courses: list[dict] | None = None
) -> dict:

    if knowledge_base_courses is None:

        knowledge_base_courses = (
            load_all_courses()
        )

    suffix_rules = load_suffix_rules()

    before_corpus = (
        evaluate_historical_course_corpus(
            corpus=corpus,

            knowledge_base_courses=
                knowledge_base_courses,

            config=before_config,
            suffix_rules=suffix_rules
        )
    )

    after_corpus = (
        evaluate_historical_course_corpus(
            corpus=corpus,

            knowledge_base_courses=
                knowledge_base_courses,

            config=after_config,
            suffix_rules=suffix_rules
        )
    )

    return compare_evaluated_corpora(
        before_corpus=before_corpus,
        after_corpus=after_corpus
    )


# ==========================================
# Preview Adding Keywords
# ==========================================

def preview_add_rule_keywords(
    corpus: dict,
    config: dict,
    rule_id: str,
    keywords: str | list[str],
    knowledge_base_courses: list[dict] | None = None,
    exclusion: bool = False
) -> dict:

    from services.course_matching_rule_management_service import (
        add_rule_keywords,
        get_matching_rule_by_id
    )

    before_rule = get_matching_rule_by_id(
        config,
        rule_id
    )

    candidate_config = add_rule_keywords(
        config=config,

        rule_id=rule_id,

        keywords=keywords,

        exclusion=exclusion
    )

    after_rule = get_matching_rule_by_id(
        candidate_config,
        rule_id
    )

    field = (
        "exclude_keywords"
        if exclusion
        else "keywords"
    )

    existing_keys = {
        generate_matching_key(keyword)

        for keyword in before_rule[field]
    }

    added_keywords = [
        keyword

        for keyword in after_rule[field]

        if generate_matching_key(keyword)
        not in existing_keys
    ]

    impact = evaluate_matching_rule_impact(
        corpus=corpus,

        before_config=config,

        after_config=candidate_config,

        knowledge_base_courses=
            knowledge_base_courses
    )

    return {
        "rule_id": rule_id,

        "target_course_name":
            before_rule["target_course_name"],

        "added_keywords": added_keywords,

        "exclusion": exclusion,

        "candidate_config": candidate_config,

        "impact": impact
    }


# ==========================================
# Filter Impact Courses
# ==========================================

def get_impact_courses(
    impact: dict,
    category: str = "all",
    limit: int | None = 200
) -> dict:

    if (
        category != "all"
        and category not in IMPACT_CATEGORIES
    ):

        raise ValueError(
            f"Invalid impact category: {category}"
        )

    if limit is not None and (
        type(limit) is not int
        or limit < 1
    ):

        raise ValueError(
            "Limit must be a positive "
            "integer or None."
        )

    courses = [
        course

        for course in impact["changed_courses"]

        if (
            category == "all"

            or category
            in course["impact_categories"]
        )
    ]

    total_unique = len(courses)

    total_records = sum(
        course["frequency"]

        for course in courses
    )

    displayed_courses = (
        courses[:limit]

        if limit is not None

        else courses
    )

    return {
        "total_unique": total_unique,

        "total_records": total_records,

        "displayed_count":
            len(displayed_courses),

        "is_truncated":
            len(displayed_courses) < total_unique,

        "courses": displayed_courses
    }


# ==========================================
# Build Impact Result Table
# ==========================================

def get_impact_course_table(
    impact_result: dict
) -> list[dict]:

    rows = []

    for course in impact_result["courses"]:

        before_target = (
            course["before_target"]

            or " / ".join(
                course["before_candidates"]
            )

            or "-"
        )

        after_target = (
            course["after_target"]

            or " / ".join(
                course["after_candidates"]
            )

            or "-"
        )

        rows.append({
            "Course Name":
                course["course_name"],

            "Frequency":
                course["frequency"],

            "Students":
                course["student_count"],

            "Before Status":
                course["before_status"],

            "After Status":
                course["after_status"],

            "Before Target":
                before_target,

            "After Target":
                after_target,

            "Before Method":
                course["before_method"],

            "After Method":
                course["after_method"],

            "Impact":
                ", ".join(
                    course["impact_categories"]
                ) or "other_change",

            "Warnings":
                "; ".join(
                    course["after_warnings"]
                ) or "-"
        })

    return rows
