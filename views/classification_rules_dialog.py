import json
import os
import re
import tempfile
from pathlib import Path

import streamlit as st
from models.course import COURSE_CATEGORIES

RULES_FILE = Path(__file__).resolve().parents[1] / 'config' / 'course_classification_rules.json'
MATCH_TYPES = ['exact', 'prefix', 'suffix', 'contains', 'regex']


def parse_keywords(text):
    return list(dict.fromkeys(line.strip() for line in text.splitlines() if line.strip()))


def save_rules(config, original_text):
    # Reject stale edits and replace the configuration atomically.
    if RULES_FILE.read_text(encoding='utf-8') != original_text:
        raise ValueError('Configuration changed. Close and reopen the editor.')
    ids = set()
    for rule in config['rules']:
        rid = rule['rule_id']
        if not rid or rid in ids:
            raise ValueError('Rule IDs must be unique and nonempty.')
        ids.add(rid)
        if not rule['rule_name'].strip() or not rule['keywords']:
            raise ValueError(f'{rid}: rule name and keywords are required.')
        if rule['match_type'] not in MATCH_TYPES:
            raise ValueError(f'{rid}: invalid match type.')
        category = rule['category']
        primary, secondary = category['primary'], category['secondary']
        if primary not in COURSE_CATEGORIES or secondary not in (list(COURSE_CATEGORIES[primary]) or [None]):
            raise ValueError(f'{rid}: invalid category.')
        if rule['match_type'] == 'regex':
            for pattern in rule['keywords']:
                re.compile(pattern)
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=RULES_FILE.parent, delete=False) as handle:
            temp_path = Path(handle.name)
            json.dump(config, handle, ensure_ascii=False, indent=4)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_path, RULES_FILE)
    finally:
        if temp_path is not None and temp_path.exists():
            temp_path.unlink()


@st.dialog('Classification Rules', width='large')
def classification_rules_dialog():
    try:
        original_text = RULES_FILE.read_text(encoding='utf-8')
        config = json.loads(original_text)
        if config['schema_version'] != '1.0' or not isinstance(config['rules'], list):
            raise ValueError('Unsupported rules configuration.')
        rules = config['rules']
        by_id = {r['rule_id']: r for r in rules}
        if len(by_id) != len(rules):
            raise ValueError('Duplicate rule IDs.')
    except (OSError, ValueError, KeyError, TypeError) as error:
        st.error(str(error))
        return
    st.caption('Edit one rule at a time. One keyword per line.')
    st.dataframe([{'ID': r['rule_id'], 'Rule': r['rule_name'], 'Priority': r['priority'], 'Enabled': r['enabled'], 'Keywords': len(r['keywords'])} for r in sorted(rules, key=lambda r: r['priority'])], hide_index=True)
    selected = st.selectbox('Select Rule', [None, *by_id], format_func=lambda x: '+ Add New Rule' if x is None else f"{x} — {by_id[x]['rule_name']}", key='classification_rule_selection')
    new_id = next(f'R{i:03d}' for i in range(1, len(rules)+2) if f'R{i:03d}' not in by_id)
    rule = by_id[selected] if selected is not None else {'rule_id': new_id, 'rule_name': '', 'priority': 100, 'enabled': True, 'match_type': 'exact', 'keywords': [], 'exclude_keywords': [], 'category': {'primary': next(iter(COURSE_CATEGORIES)), 'secondary': None}}
    key = 'classification_editor_' + (selected or 'new') + '_' + str(st.session_state.get('classification_editor_version', 0))
    primary_options = list(COURSE_CATEGORIES)
    primary = st.selectbox('Primary Category', primary_options, index=primary_options.index(rule['category']['primary']), key=key+'_primary')
    secondary_options = list(COURSE_CATEGORIES[primary]) or [None]
    old_secondary = rule['category']['secondary']
    with st.form(key):
        secondary = st.selectbox('Secondary Category', secondary_options, index=secondary_options.index(old_secondary) if old_secondary in secondary_options else 0, format_func=lambda x: x or 'None', key=key+'_secondary_'+primary)
        name = st.text_input('Rule Name', value=rule['rule_name'])
        a, b = st.columns(2)
        priority = a.number_input('Priority', min_value=0, step=1, value=int(rule['priority']))
        match_type = b.selectbox('Match Type', MATCH_TYPES, index=MATCH_TYPES.index(rule['match_type']))
        enabled = st.checkbox('Enabled', value=rule['enabled'])
        keywords = st.text_area('Keywords (one per line)', value='\n'.join(rule['keywords']), height=180)
        excludes = st.text_area('Exclude Keywords (one per line)', value='\n'.join(rule['exclude_keywords']))
        submitted = st.form_submit_button('Save Rule', type='primary')
    if submitted:
        updated = {**rule, 'rule_name': name.strip(), 'priority': int(priority), 'enabled': enabled, 'match_type': match_type, 'keywords': parse_keywords(keywords), 'exclude_keywords': parse_keywords(excludes), 'category': {'primary': primary, 'secondary': secondary}}
        config['rules'] = [updated if r['rule_id'] == selected else r for r in rules] if selected is not None else [*rules, updated]
        try:
            save_rules(config, original_text)
        except (OSError, ValueError, re.error) as error:
            st.error(str(error))
        else:
            st.session_state['classification_editor_version'] = st.session_state.get('classification_editor_version', 0) + 1
            st.session_state['knowledge_base_message'] = 'Classification rule saved.'
            st.rerun()
