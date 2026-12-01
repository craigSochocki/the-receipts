"""The FEC readers against the snapshot staged in data/raw: every row read, in its layout."""

import re
from pathlib import Path

import staged_snapshot

from receipts.fec.candidates import candidates
from receipts.fec.committee_contributions import committee_contributions
from receipts.fec.committees import committees
from receipts.fec.independent_expenditures import independent_expenditures
from receipts.fec.weball import candidate_summaries

ROOT = Path(__file__).resolve().parents[1]
BULK = ROOT / 'data' / 'raw'

# A column read from the wrong position breaks these shapes on nearly
# every row, whatever the snapshot.
COMMITTEE_ID = re.compile(r'C\d{8}')
CANDIDATE_ID = re.compile(r'[HSP][0-9A-Z]{8}')
FILED_DATE = re.compile(r'\d{8}|')
COVERAGE_END = re.compile(r'\d{2}/\d{2}/\d{4}|')


def test_pas2_reads_every_row_in_its_layout():
    rows = list(committee_contributions(BULK, 2026))
    assert len(rows) == staged_snapshot.rows_read('pas2', 2026)
    for row in rows:
        assert COMMITTEE_ID.fullmatch(row.committee_id), row
        assert not row.candidate_id.strip() or CANDIDATE_ID.fullmatch(row.candidate_id), row
        assert FILED_DATE.fullmatch(row.date), row
        assert isinstance(row.amount.cents, int), row


def test_weball_reads_every_row_in_its_layout():
    rows = list(candidate_summaries(BULK, 2026))
    assert len(rows) == staged_snapshot.rows_read('weball', 2026)
    for row in rows:
        assert CANDIDATE_ID.fullmatch(row.candidate_id), row
        assert COVERAGE_END.fullmatch(row.coverage_end), row
        assert isinstance(row.amount('total_receipts').cents, int), row
        assert isinstance(row.amount('individual_contributions').cents, int), row


def test_cm_layout_and_aipac_row():
    rows = list(committees(BULK, 2026))
    aipac = [r for r in rows if r.committee_id == 'C00797670']
    assert len(aipac) == 1
    assert aipac[0].committee_type == 'Q'
    assert aipac[0].organization_type == 'M'


def test_ie_header_and_row_counts():
    for cycle in (2024, 2026):
        rows = list(independent_expenditures(BULK / 'ie', cycle))
        assert len(rows) == staged_snapshot.rows_read('ie', cycle)


def test_cn_layout():
    rows = list(candidates(BULK, 2026))
    assert len(rows) > 4000
    ryan = [r for r in rows if r.candidate_id == 'H8NY19223']
    assert ryan and ryan[0].election_year == '2026'
