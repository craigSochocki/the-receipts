"""The corrected-figures reader.

Fixtures are inline: the derivation's output is a build input, so these
tests must run before any rebuild produces derived.json.
"""

import pytest

from receipts.square_one.corrected import API_CYCLES, Corrected, load


def fake_output():
    return {
        'snapshot': '2026-11-22',
        'counts': {'A': {'term_flag': 299}},
        'corrected_per_cycle': {
            'B001282|2022': {
                'aipac_a_cents': 1910000,
                'aipac_b_cents': 1910000,
                'pro_israel_a_cents': 1910000,
                'pro_israel_b_cents': 1910000,
                'jfc_aipac_cents': 0,
                'jfc_other_cents': 0,
            },
            'B001282|2026': {
                'aipac_a_cents': 5235943,
                'aipac_b_cents': 5235943,
                'pro_israel_a_cents': 9624746,
                'pro_israel_b_cents': 9124746,
                'jfc_aipac_cents': 0,
                'jfc_other_cents': 500000,
            },
            'H001082|2026': {
                'aipac_a_cents': 1000000,
                'aipac_b_cents': 1000000,
                'pro_israel_a_cents': 1000000,
                'pro_israel_b_cents': 1000000,
                'jfc_aipac_cents': 0,
                'jfc_other_cents': 0,
            },
            'M001212|2022': {
                'aipac_a_cents': 2215000,
                'aipac_b_cents': 2215000,
                'pro_israel_a_cents': 2215000,
                'pro_israel_b_cents': 2215000,
                'jfc_aipac_cents': 0,
                'jfc_other_cents': 0,
            },
        },
    }


def test_accessors_cover_api_cycles_and_return_none_before():
    corrected = Corrected(fake_output())
    assert corrected.aipac_cents('B001282', 2026) == 5235943
    assert corrected.pro_israel_cents('B001282', 2026) == 9624746
    assert corrected.aipac_cents('B001282', 2020) is None
    assert corrected.pro_israel_cents('B001282', 2020) is None
    # Absent from the merge means the API shows $0 for that cycle.
    assert corrected.aipac_cents('NOBODY', 2026) == 0
    assert corrected.pro_israel_cents('NOBODY', 2026) == 0


def test_load_refuses_a_stale_derivation(tmp_path, monkeypatch):
    stale = fake_output()
    stale['snapshot'] = '2026-11-12'
    path = tmp_path / 'derived.json'
    import json

    path.write_text(json.dumps(stale))
    monkeypatch.setattr('receipts.square_one.corrected.derived_path', lambda: path)
    with pytest.raises(SystemExit, match='re-run'):
        load()


def test_api_cycles_are_2022_2024_2026():
    assert API_CYCLES == (2022, 2024, 2026)
