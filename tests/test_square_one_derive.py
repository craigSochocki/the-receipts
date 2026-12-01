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
