"""UDP rows from the store: blank candidate IDs resolved by name. The sums and notes are dbt
unit tests in dbt/models/money/money.yml."""

from receipts.store.udp_rows import UdpRow, UdpRows

DAVIS = {
    'person_key': 'D000001',
    'full_name': 'Donald Davis',
    'last_name': 'Davis',
    'first_name': 'Donald',
    'state': 'NC',
    'district_119': 1,
    'fec_candidate_ids': ['H2NC01131'],
}


def row(candidate_id, cycle, direction, cents, name='', state='', district='', office='H'):
    return UdpRow(candidate_id, name, cycle, direction, cents, office, state, district, 'P', 't')


def test_a_blank_id_support_row_resolves_by_name_and_says_how():
    (resolved,) = UdpRows([row('', 2022, 'S', 20_000, 'DAVIS, DONALD', 'NC', '01')], [DAVIS]).rows
    assert resolved.candidate_id == 'H2NC01131'
    assert resolved.resolved_via == 'roster'


def test_cycle_totals_count_support_and_oppose():
    udp = UdpRows([row('H2NC01131', 2024, 'S', 5_000), row('H2NC01131', 2024, 'O', 3_000)], [DAVIS])
    assert udp.cycle_total(2024) == 8_000
    assert udp.cycle_total(2022) == 0
