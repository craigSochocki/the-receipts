"""The derive CLI wires every step together; the smoke run checks it end to end."""

from pathlib import Path

import dataset_fixture

from receipts.common.settings import settings
from receipts.square_one import derive

ROOT = Path(__file__).resolve().parents[1]


def test_smoke_run_writes_its_schema(tmp_path):
    out = tmp_path / 'derived.json'
    people = dataset_fixture.load_roster(ROOT / 'congress-money-tracker.json')
    output = derive.run(ROOT, people, out, [2026], [2026])
    assert out.exists()
    assert output['snapshot'] == settings().data_as_of
    assert output['audits_passed'] is True
    assert set(output['counts']) == {'baseline', 'A', 'B'}
    assert output['counts']['A']['c26_flag'] >= output['counts']['B']['c26_flag']
    assert set(output) >= {
        'counts',
        'audits_passed',
        'audit_results',
        'career',
        'corrected_per_cycle',
        'transfer_dedup',
        'transfers_from_corrected',
        'ryan_election_attributed',
        'merge_report',
        'cm_stats',
        'ie_stats',
    }


def test_corrected_money_rows_carry_variant_a_and_transfers():
    output = {
        'corrected_per_cycle': {
            'A000001|2024': {'aipac_a_cents': 500, 'aipac_b_cents': 400, 'pro_israel_a_cents': 900},
        },
        'transfers_from_corrected': {'A000001|2024': 70, 'A000001|2010': 10},
        'transfers_to_corrected': {'A000001|2024': 5},
    }
    assert derive.corrected_money_rows(output) == [
        {
            'person_key': 'A000001',
            'cycle': 2010,
            'aipac_cents': None,
            'pro_israel_cents': None,
            'transfers_from_cents': 10,
            'transfers_to_cents': None,
        },
        {
            'person_key': 'A000001',
            'cycle': 2024,
            'aipac_cents': 500,
            'pro_israel_cents': 900,
            'transfers_from_cents': 70,
            'transfers_to_cents': 5,
        },
    ]
