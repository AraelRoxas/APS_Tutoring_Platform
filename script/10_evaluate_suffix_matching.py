"""Read-only A/B evaluation of application suffix matching."""
import sys
from copy import deepcopy
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from repositories.course_repository import load_all_courses
from services.course_matching_rule_management_service import get_matching_rule_config
from services.course_suffix_service import load_suffix_rules
from services.course_matching_analysis_service import (
    load_historical_course_corpus,
    evaluate_historical_course_corpus,
    compare_evaluated_corpora,
)


def main():
    corpus = load_historical_course_corpus()
    courses = load_all_courses()
    keyword_config = get_matching_rule_config()
    enabled = deepcopy(load_suffix_rules())
    enabled['enabled'] = True
    disabled = deepcopy(enabled)
    disabled['enabled'] = False

    before, after = [
        evaluate_historical_course_corpus(
            corpus=corpus,
            knowledge_base_courses=courses,
            config=keyword_config,
            suffix_rules=rules,
        )
        for rules in (disabled, enabled)
    ]
    impact = compare_evaluated_corpora(before, after)
    print('\n=== CORPUS ===')
    for key in ('total_students', 'students_with_transcript', 'total_records', 'unique_course_names'):
        print(f'{key}: {corpus[key]}')
    print(f'Knowledge base: {len(courses)}')
    print(f'Loading errors: {len(corpus["errors"])}')
    print(f'Auto match configured: {enabled["auto_match"]}')
    print(f'Suffixes: {enabled["removable_suffixes"]}')
    print('Evaluation uses default KB categories, not student-specific categories.')
    print('\n=== BEFORE / AFTER / DELTA ===')
    for key, old in impact['before_metrics'].items():
        new = impact['after_metrics'][key]
        if key.endswith('_rate'):
            print(f'{key}: {old:.2%} -> {new:.2%} ({(new-old)*100:+.2f} pp)')
        else:
            print(f'{key}: {old} -> {new} ({new-old:+d})')
    print('\n=== IMPACT SUMMARY (categories may overlap) ===')
    for key, counts in impact['impact_summary'].items():
        print(f'{key}: {counts}')
    print(f'Changed names: {impact["changed_unique"]}; records: {impact["changed_records"]}')
    print('\n=== SUFFIX MATCH DETAILS (manual audit required) ===')
    baseline = {item['course_name']: item for item in before['courses']}
    suffix_rows = [item for item in after['courses'] if item['matching_method'] == 'suffix_cleaned']
    for status in ('matched', 'review_required'):
        rows = [item for item in suffix_rows if item['matching_status'] == status]
        print(f'\n{status}: {len(rows)} names / {sum(i["frequency"] for i in rows)} records')
        for i, item in enumerate(rows, 1):
            print(f'{i}. {item["course_name"]} | frequency={item["frequency"]} | ID={item["course_id"]} | target={item["target_course_name"]} | candidates={item["candidate_names"]} | warnings={item["warnings"]}')
    unexpected = [item for item in impact['changed_courses'] if (
        baseline[item['course_name']]['matching_status'] != 'unmatched'
        or baseline[item['course_name']]['candidate_count'] != 0
        or item['after_method'] != 'suffix_cleaned'
    )]
    print('\n=== REGRESSION CHECK ===')
    print(f'Unexpected changes: {len(unexpected)}')
    for item in unexpected:
        print(item)
    print('PASS' if not unexpected else 'FAIL: inspect unexpected changes')
    print('Coverage is not accuracy. All new automatic matches require manual audit.')
    print('No application data or configuration written.')
    return 1 if unexpected else 0


if __name__ == '__main__':
    raise SystemExit(main())
