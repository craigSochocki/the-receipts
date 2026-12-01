"""Fresh parsers and roster input for the square-one re-derivation."""

import re
from pathlib import Path

import dataset_fixture
import pytest
import staged_snapshot

from receipts.square_one import expenditures, parsers, roster

ROOT = Path(__file__).resolve().parents[1]
BULK = ROOT / 'data' / 'raw'


def test_parse_cents():
    assert parsers.parse_cents('5000') == 500000
    assert parsers.parse_cents('5000.00') == 500000
    assert parsers.parse_cents('-2500.50') == -250050
    assert parsers.parse_cents('0.06') == 6
    assert parsers.parse_cents('.77') == 77
    assert parsers.parse_cents('') == 0
    assert parsers.parse_cents('  12.3 ') == 1230
    with pytest.raises(ValueError):
        parsers.parse_cents('1.234')
    with pytest.raises(ValueError):
        parsers.parse_cents('abc')


# A column read from the wrong position breaks these shapes on nearly
# every row, whatever the snapshot.
COMMITTEE_ID = re.compile(r'C\d{8}')
CANDIDATE_ID = re.compile(r'[HSP][0-9A-Z]{8}')
FILED_DATE = re.compile(r'\d{8}|')
COVERAGE_END = re.compile(r'\d{2}/\d{2}/\d{4}|')


def test_pas2_reads_every_row_in_its_layout():
    rows = list(parsers.pas2_rows(BULK, 2026))
    assert len(rows) == staged_snapshot.rows_read('pas2', 2026)
    for row in rows:
        assert COMMITTEE_ID.fullmatch(row.committee_id), row
        assert not row.candidate_id.strip() or CANDIDATE_ID.fullmatch(row.candidate_id), row
        assert FILED_DATE.fullmatch(row.date), row
        assert isinstance(row.amount_cents, int), row


def test_pas2_wrong_width_raises(tmp_path):
    bad = tmp_path / 'itpas2.txt'
    bad.write_text('a|b|c\n')
    with pytest.raises(parsers.LayoutChanged):
        list(parsers.PipeFile(bad, parsers.Pas2Row))


def test_weball_reads_every_row_in_its_layout():
    rows = list(parsers.weball_rows(BULK, 2026))
    assert len(rows) == staged_snapshot.rows_read('weball', 2026)
    for row in rows:
        assert CANDIDATE_ID.fullmatch(row.candidate_id), row
        assert COVERAGE_END.fullmatch(row.coverage_end), row
        assert isinstance(row.cents('total_receipts'), int), row
        assert isinstance(row.cents('individual_contributions'), int), row


def test_cm_layout_and_aipac_row():
    rows = list(parsers.committee_rows(BULK, 2026))
    aipac = [r for r in rows if r.committee_id == 'C00797670']
    assert len(aipac) == 1
    assert aipac[0].committee_type == 'Q'
    assert aipac[0].organization_type == 'M'


def test_ie_header_and_row_counts():
    for cycle in (2024, 2026):
        rows = list(expenditures.ie_rows(BULK / 'ie', cycle))
        assert len(rows) == staged_snapshot.rows_read('ie', cycle)


def test_ie_missing_column_raises(tmp_path):
    bad = tmp_path / 'independent_expenditure_2026.csv'
    bad.write_text('cand_id,spe_id\nH1, C1\n')
    with pytest.raises(parsers.LayoutChanged):
        list(expenditures.ExpenditureFile(bad))


def test_cn_layout():
    rows = list(parsers.candidate_rows(BULK, 2026))
    assert len(rows) > 4000
    ryan = [r for r in rows if r.candidate_id == 'H8NY19223']
    assert ryan and ryan[0].election_year == '2026'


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
