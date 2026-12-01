"""Shared-committee transfer dedup and election-attributed refunds."""

import json
from pathlib import Path

import dataset_fixture

from receipts.fec.committee_contributions import CommitteeContribution, committee_contributions
from receipts.square_one import money, roster, transfers

ROOT = Path(__file__).resolve().parents[1]
BULK = ROOT / 'data' / 'raw'


def _load_json(path):
    with open(path) as f:
        return json.load(f)


def test_shared_committee_groups():
    people = dataset_fixture.load_roster(ROOT / 'congress-money-tracker.json')
    principal = transfers.principal_committees(BULK, [2022, 2024, 2026])
    offices = transfers.candidate_offices(BULK, [2022, 2024, 2026])
    groups = transfers.shared_committee_groups(people, principal, offices)
    by_person = {g['person_key']: g for g in groups}
    barr = by_person['B001282']
    assert barr['committee'] == 'C00467571'
    assert barr['ids'] == ['H0KY06104', 'S6KY00286']
    assert barr['kept_id'] == 'S6KY00286'
    pappas = by_person['P000614']
    assert pappas['committee'] == 'C00660464'
    assert pappas['kept_id'] == 'S6NH00141'
    hageman = by_person['H001096']
    assert hageman['committee'] == 'C00788943'
    # Collins has one candidate ID and one committee: no group, no double-count.
    assert 'C001035' not in by_person
    # The kept view follows the person's current chamber, not roster
    # order: Bell is House, so his House ID is kept even though the
    # Senate ID sorts last.
    bell = by_person['B001324']
    assert bell['committee'] == 'C00842336'
    assert bell['kept_id'] == 'H4MO01134'
    # Same-office pairs keep the first ID in roster order.
    harris = by_person['H001102']
    assert harris['kept_id'] == 'H6NC09200'
    onder = by_person['O000177']
    assert onder['kept_id'] == 'H8MO09146'


def _view(weball, candidate_id, cycle=2026):
    return {
        field: weball[(candidate_id, cycle)][field]
        for field in ('transfers_from_auth', 'transfers_to_auth')
    }


def _groups(people):
    principal = transfers.principal_committees(BULK, [2022, 2024, 2026])
    offices = transfers.candidate_offices(BULK, [2022, 2024, 2026])
    return transfers.shared_committee_groups(people, principal, offices)


def test_shared_committee_transfers_are_counted_once():
    """Two candidate IDs sharing one committee file the same transfers
    twice in weball. The kept view keeps its own filed amounts, the other
    view is zeroed, and nothing else moves. (Barr: House and Senate IDs;
    Bell: the House view is kept because he sits in the House.)
    """
    people = dataset_fixture.load_roster(ROOT / 'congress-money-tracker.json')
    weball = money.derive_weball(BULK, [2026])
    adjusted, report = transfers.apply_transfer_dedup(weball, _groups(people))
    by_person = {r['person_key']: r for r in report if r['cycle'] == 2026}
    for person_key, kept_id, dropped_id in (
        ('B001282', 'S6KY00286', 'H0KY06104'),
        ('B001324', 'H4MO01134', 'S4MO00250'),
    ):
        entry = by_person[person_key]
        assert entry['kept_id'] == kept_id
        assert entry['kept'] == _view(weball, kept_id)
        assert entry['dropped'] == _view(weball, dropped_id)
        assert _view(adjusted, kept_id) == _view(weball, kept_id)
        assert adjusted[(dropped_id, 2026)]['transfers_from_auth'] == 0
    # Collins has one candidate ID and no group: her row stands as filed.
    assert _view(adjusted, 'S6ME00159') == _view(weball, 'S6ME00159')


def test_transfer_dedup_defers_to_section8_kept_choice():
    """Where §8 and the transfer rule pick different views, §8 wins.

    Without the deferral the two passes zero each other's kept view and
    real money is deleted: Carter, Marshall and Moulton each have
    identical views whose §8 kept ID differs from the current-chamber
    pick. The §8-adjusted weball plus the deferral keeps one copy.
    """
    people = dataset_fixture.load_roster(ROOT / 'congress-money-tracker.json')
    weball = money.derive_weball(BULK, [2022, 2024, 2026])
    records = roster.load_dedup_applied(ROOT / 'data' / 'source' / 'dedup-applied.json')
    adjusted, _differing = money.apply_dedup(weball, records)
    transferred, report = transfers.apply_transfer_dedup(adjusted, _groups(people), records)
    by_key = {(r['person_key'], r['cycle']): r for r in report}
    for person_key, kept_id in (
        ('C001103', 'S6GA00374'),
        ('M001198', 'S0KS00315'),
        ('M001196', 'S6MA00296'),
    ):
        entry = by_key[(person_key, 2026)]
        assert entry['kept_id'] == kept_id
        kept = adjusted[(kept_id, 2026)]['transfers_from_auth']
        assert entry['kept']['transfers_from_auth'] == kept
        assert transferred[(kept_id, 2026)]['transfers_from_auth'] == kept


def pas2_row(cents, election, transaction_id):
    blank = dict.fromkeys(CommitteeContribution._fields, '')
    return CommitteeContribution(
        **{
            **blank,
            'committee_id': 'C00797670',
            'candidate_id': 'H8NY19223',
            'transaction_type': '24K',
            'amount_text': f'{cents // 100}.{cents % 100:02d}'
            if cents >= 0
            else f'-{-cents // 100}.{-cents % 100:02d}',
            'election': election,
            'transaction_id': transaction_id,
        }
    )


def test_refunds_move_to_the_election_their_pgi_names():
    """A refund counts in the election its TRANSACTION_PGI names, not the
    cycle it was filed in; other rows stay in the filing cycle. Shaped on
    Ryan's 2026 AIPAC rows: two 2026 contributions and five refunds, two
    of them for 2026 elections, so his 2026 net is zero, not the
    pilot report's positive figure.
    """
    rows = [
        pas2_row(500000, 'P2026', 't1'),
        pas2_row(500000, 'G2026', 't2'),
        pas2_row(-500000, 'P2026', 'r1'),
        pas2_row(-500000, 'G2026', 'r2'),
        pas2_row(-500000, 'G2022', 'r3'),
        pas2_row(-500000, 'P2024', 'r4'),
        pas2_row(-500000, 'G2024', 'r5'),
    ]
    attributed = transfers.attribute_refunds_by_election(rows, 2026)
    assert attributed[('H8NY19223', 2026)] == 0
    assert attributed[('H8NY19223', 2024)] == -1000000
    assert attributed[('H8NY19223', 2022)] == -500000
    # A refund whose PGI names no year stays in the filing cycle.
    assert transfers.attribute_refunds_by_election([pas2_row(-100, '', 'r6')], 2026) == {
        ('H8NY19223', 2026): -100
    }


def test_ryan_refund_evidence_matches_the_filed_pgi():
    """The Schedule A line 16 evidence names the same election as the
    pas2 PGI for every refund still in the staged file."""
    evidence = _load_json(ROOT / 'data' / 'evidence' / 'square-one' / 'ryan_sa16_refunds.json')
    pgi_by_transaction = {
        row.transaction_id: row.election
        for row in committee_contributions(BULK, 2026)
        if row.candidate_id == 'H8NY19223' and row.committee_id == 'C00797670'
    }
    for refund in evidence['refunds']:
        assert (
            pgi_by_transaction.get(refund['transaction_id'], refund['election_type'])
            == (refund['election_type'])
        )
