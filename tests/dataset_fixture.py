"""The published dataset as a test fixture for the square-one tests.

CI runs the unit tests before the rebuild, so the roster step's output
does not exist yet; these tests read the committed dataset instead. The
rebuild itself never does: `receipts.square_one` takes its roster from
the roster step and its pas2 base from the derived committee money.
"""

import json
from pathlib import Path

ROSTER_FIELDS = (
    'person_key',
    'full_name',
    'chamber_119',
    'chamber_120',
    'state',
    'district_119',
    'district_120',
    'party_119',
    'party_120',
    'in_119th',
    'in_120th',
    'fec_candidate_ids',
    'senate_class',
)


def load_roster(dataset_path: Path) -> list[dict]:
    """One dict per roster person, roster fields only (no money)."""
    with open(dataset_path, encoding='utf-8') as f:
        rows = json.load(f)
    people = []
    for row in rows:
        person = {field: row.get(field) for field in ROSTER_FIELDS}
        person['fec_candidate_ids'] = list(row.get('fec_candidate_ids') or [])
        people.append(person)
    return people


def load_pas2_base(dataset_path: Path) -> tuple[dict, dict]:
    """The tracker's own recorded pas2 figures, per person per cycle and career.

    Returns ({(person_key, cycle): {'aipac', 'pro_israel'}} in cents,
    {person_key: {'aipac', 'pro_israel'}} career in cents). The square-one
    money derivation reproduces these figures to the cent from the bulk
    files (see test_square_one_money.py); they are the base the API
    correction substitutes into for 2022–2026, per recount.py's formula.
    """
    with open(dataset_path) as f:
        rows = json.load(f)
    per_cycle: dict[tuple, dict] = {}
    career: dict[str, dict] = {}
    for row in rows:
        person_key = row['person_key']
        aipac_by_cycle = {c['cycle']: c['aipac_direct'] for c in row['cycles']}
        pro_by_cycle = {
            entry['cycle']: entry['pro_israel_pac'] for entry in row['pro_israel_per_cycle']
        }
        for cycle in set(aipac_by_cycle) | set(pro_by_cycle):
            per_cycle[(person_key, cycle)] = {
                'aipac': round(aipac_by_cycle.get(cycle, 0.0) * 100),
                'pro_israel': round(pro_by_cycle.get(cycle, 0.0) * 100),
            }
        career[person_key] = {
            # People with no FEC ID read 'unknown' for career money.
            'aipac': round(float(row['aipac_pac_direct_career'] or 0.0) * 100)
            if isinstance(row['aipac_pac_direct_career'], (int, float))
            else 0,
            'pro_israel': round(float(row['pro_israel_pac_career'] or 0.0) * 100)
            if isinstance(row['pro_israel_pac_career'], (int, float))
            else 0,
        }
    return per_cycle, career
