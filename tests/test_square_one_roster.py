"""The square-one roster: one row per person, from the roster step's output."""

from pathlib import Path

import dataset_fixture

from receipts.square_one import roster

ROOT = Path(__file__).resolve().parents[1]


def person(key, ids, **served):
    row = {
        'person_key': key,
        'full_name': 'A Member',
        'state': 'MI',
        'senate_class': None,
        'fec_candidate_ids': ids,
        'leadership_119': '',
        'leadership_120': '',
    }
    for congress in ('119', '120'):
        row[f'in_{congress}th'] = 'no'
        for field in ('chamber', 'district', 'party'):
            row[f'{field}_{congress}'] = ''
    return row | served


def test_second_entry_is_the_one_without_a_bioguide_key():
    rows = [person('member-twice', ['H1']), person('M000001', ['H1']), person('S000002', ['S2'])]
    assert roster.second_entries(rows) == {'member-twice'}


def test_second_entry_supplies_the_congress_the_kept_row_lacks():
    kept = person('M000001', ['H1'], in_119th='yes', chamber_119='House', district_119='8')
    twin = person(
        'member-twice',
        ['H1'],
        in_120th='yes',
        chamber_120='House',
        district_120='8',
        party_120='Democrat',
    )
    [folded] = roster.people_from([twin, kept])
    assert folded['person_key'] == 'M000001'
    assert (folded['in_119th'], folded['in_120th']) == ('yes', 'yes')
    assert (folded['chamber_120'], folded['party_120']) == ('House', 'Democrat')


def test_roster_load_is_roster_only():
    people = dataset_fixture.load_roster(ROOT / 'congress-money-tracker.json')
    assert len(people) == 664
    assert set(people[0]) == set(roster.ROSTER_FIELDS)
    assert 'aipac_pac_direct_career' not in people[0]
    latimer = [p for p in people if p['person_key'] == 'L000606'][0]
    assert latimer['fec_candidate_ids'] == ['H4NY16087']
    assert latimer['senate_class'] is None
    by_id = roster.person_of(people)
    assert by_id['H4NY16087'] == 'L000606'
    assert by_id['H4MO01134'] == 'B001324'


def test_dedup_record_loads():
    records = roster.load_dedup_applied(ROOT / 'data' / 'source' / 'dedup-applied.json')
    assert len(records) == 90
    baldwin = [r for r in records if r['person_key'] == 'B001230'][0]
    assert baldwin['kept_id'] == 'S2WI00219'
    assert baldwin['dropped_ids'] == ['H8WI00018']
