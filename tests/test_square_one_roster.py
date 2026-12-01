"""The square-one roster: one row per person, from the roster step's output."""

from receipts.square_one import roster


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
