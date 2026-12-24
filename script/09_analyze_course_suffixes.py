import sys
from pathlib import Path
from collections import defaultdict, Counter

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from repositories.course_repository import load_all_courses
from services.course_matching_rule_management_service import get_matching_rule_config
from services.course_matching_analysis_service import (
    load_historical_course_corpus, evaluate_historical_course_corpus,
)
from services.course_alias_service import build_alias_index
from services.course_normalization_service import generate_matching_key
from services.special_course_service import get_excluded_course_ids

SUFFIXES = (
    '基础', '基本知识', '基础知识', '原理', '基本原理',
    '应用', '与应用', '及应用', '及其应用', '原理与应用',
    '原理及应用', '原理及其应用', '技术', '技术基础', '技术与应用',
    '导论', '概论', '绪论', '入门', '理论', '基本理论', '理论基础',
    '方法', '原理与方法', '理论与方法',
)
PROTECTED = ('实验', '课程设计', '实习', '实践', '高级', '进阶', '专题')
MIN_BASE_LENGTH = 2
DETAIL_LIMIT = None  # None prints all covered names
TYPE_RANK = {'canonical': 0, 'verified_alias': 1, 'alias': 2}


def variants(key):
    """One removal only; keys are already normalized."""
    if not key or any(key.endswith(generate_matching_key(s)) for s in PROTECTED):
        return []
    result = []
    for suffix in SUFFIXES:
        ending = generate_matching_key(suffix)
        if ending and key.endswith(ending):
            base = key[:-len(ending)]
            if len(base) >= MIN_BASE_LENGTH and not any(
                base.endswith(generate_matching_key(s)) for s in PROTECTED
            ):
                result.append((suffix, base))
    return result


def build_suffix_index(alias_index):
    index = defaultdict(list)
    for key, candidates in alias_index.items():
        for suffix, base in variants(key):
            for candidate in candidates:
                index[base].append((suffix, candidate))
    return index


def analyze_name(key, alias_index, suffix_index):
    hits = []
    def add(direction, source_suffix, target_suffix, base, candidate):
        hits.append({**candidate, 'direction': direction,
                     'source_suffix': source_suffix, 'target_suffix': target_suffix,
                     'base': base})
    if any(key.endswith(generate_matching_key(s)) for s in PROTECTED):
        return hits
    for target_suffix, candidate in suffix_index.get(key, []):
        add('target_only', None, target_suffix, key, candidate)
    for source_suffix, base in variants(key):
        for candidate in alias_index.get(base, []):
            add('source_only', source_suffix, None, base, candidate)
        for target_suffix, candidate in suffix_index.get(base, []):
            add('both_sides', source_suffix, target_suffix, base, candidate)
    return hits


def summarize(rows):
    counts = Counter()
    for item, hits in rows:
        n = len({h['course_id'] for h in hits})
        status = 'unique' if n == 1 else 'conflict' if n > 1 else 'unmatched'
        counts['names'] += 1
        counts['records'] += item['frequency']
        counts[status] += 1
        counts[status + '_records'] += item['frequency']
        if n == 1:
            best = min((h['match_type'] for h in hits), key=TYPE_RANK.__getitem__)
            counts[best] += 1
    return counts


def print_summary(label, rows):
    c = summarize(rows)
    covered = c['unique'] + c['conflict']
    rate = covered / c['names'] if c['names'] else 0
    record_rate = (c['unique_records'] + c['conflict_records']) / c['records'] if c['records'] else 0
    print(f"{label}: records={c['records']:,} | names={c['names']:,} | "
          f"unique={c['unique']:,} | conflicts={c['conflict']:,} | "
          f"unmatched={c['unmatched']:,} | coverage={rate:.2%} | record coverage={record_rate:.2%}")
    print(f"  unique records={c['unique_records']:,} | conflict records={c['conflict_records']:,} | "
          f"canonical={c['canonical']:,} | verified_alias={c['verified_alias']:,} | alias={c['alias']:,}")
    return c


def main():
    print('=' * 80 + '\nCOURSE SUFFIX ANALYSIS\n' + '=' * 80)
    corpus = load_historical_course_corpus()
    courses = load_all_courses()
    config = get_matching_rule_config()
    baseline = evaluate_historical_course_corpus(corpus=corpus, knowledge_base_courses=courses, config=config)
    excluded = get_excluded_course_ids(purpose='semantic_matching')
    alias_index = build_alias_index([c for c in courses if c['course_id'] not in excluded])
    suffix_index = build_suffix_index(alias_index)
    print('Total records:', corpus['total_records'])
    print('Unique names:', corpus['unique_course_names'])
    print('Loading errors:', len(corpus['errors']))
    if corpus['errors']:
        print('WARNING: Corpus evaluation is incomplete.')
    rows = []
    for item in baseline['courses']:
        if item['matching_status'] != 'unmatched' or item['candidate_count'] != 0:
            continue
        key = item['matching_key']
        rows.append((item, analyze_name(key, alias_index, suffix_index)))
    print('\nOVERALL (all baseline unmatched names without candidates)')
    print_summary('All directions', rows)
    print('\nSOURCE SUFFIX FREQUENCY AND COVERAGE (overlapping groups)')
    for suffix in SUFFIXES:
        ending = generate_matching_key(suffix)
        group = [(item, [h for h in hits if h['source_suffix'] == suffix])
                 for item, hits in rows if item['matching_key'].endswith(ending)]
        print_summary(suffix, group)
    print('\nPROTECTED SUFFIX FREQUENCY (no conversion)')
    for suffix in PROTECTED:
        group = [(item, []) for item, _ in rows if item['matching_key'].endswith(generate_matching_key(suffix))]
        print_summary(suffix, group)
    print('\nDIRECTION COMPARISON (same unmatched denominator; overlapping hits)')
    for direction in ('source_only', 'target_only', 'both_sides'):
        print_summary(direction, [(item, [h for h in hits if h['direction'] == direction]) for item, hits in rows])
    print('\nCANDIDATE DETAILS (not confirmed matches)')
    covered = [(item, hits) for item, hits in rows if hits]
    covered.sort(key=lambda pair: (-pair[0]['frequency'], pair[0]['course_name']))
    for item, hits in covered[:DETAIL_LIMIT]:
        ids = {h['course_id'] for h in hits}
        print(f"\n{item['frequency']:>5} | {item['course_name']} | {'UNIQUE' if len(ids)==1 else 'CONFLICT'} | {len(ids)} IDs")
        evidence = sorted({(h['course_id'], h['course_name'], h['matched_name'], h['match_type'], h['direction'], h['source_suffix'] or '-', h['target_suffix'] or '-', h['base']) for h in hits})
        for cid, name, matched, kind, direction, src, tgt, base in evidence:
            print(f'  {cid} | {name} | {matched} ({kind}) | {direction} | {src} / {tgt} | {base}')
    print(f'\nDisplayed covered names: {len(covered[:DETAIL_LIMIT])} / {len(covered)}')
    print('No matching rules, knowledge base courses or transcript records were modified by this script.')


if __name__ == '__main__':
    main()
