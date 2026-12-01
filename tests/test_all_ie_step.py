from receipts.store.all_ie import outside_spending
from receipts.store.ie_rows import Expenditure, Roster


def spent(spender, candidate, cycle, direction, cents, name=None, office='H'):
    return Expenditure(
        spender, name or spender, candidate, 'NAME', cycle, direction, cents,
        office, 'NY', '16', '2024-01-01', f'{spender}-{cents}', None,
    )  # fmt: skip


def person(key, *ids):
    return {'person_key': key, 'full_name': key.title(), 'fec_candidate_ids': list(ids)}


ROSTER = Roster([person('p', 'H1', 'S1'), person('no_id')])


def test_off_roster_money_counts_for_all_candidates_but_not_the_roster():
    spending = outside_spending(
        [spent('C1', 'H1', 2024, 'S', 100_00), spent('C1', 'H8OFF', 2024, 'S', 900_00)], ROSTER
    )
    summary = spending.summaries[2024]
    assert summary['all_candidates']['total'] == 1000.0
    assert summary['roster_targeted']['total'] == 100.0
