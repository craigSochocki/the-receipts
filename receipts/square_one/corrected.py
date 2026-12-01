"""Corrected figures (Variant A) from the square-one derivation, for the pipeline.

Loads data/intermediate/square_one/derived.json (written by
`python3 -m receipts.square_one.derive`, which runs as a rebuild step)
and exposes the corrected per-person per-cycle AIPAC and pro-Israel
direct figures for cycles 2022-2026. Variant A is the headline
(methodology §8 item 24): JFC shares count as direct. Earlier cycles
keep the bulk figures; the accessors return None for them so callers
fall through to the store. The corrected transfers reach the dbt
self-funding models through gold.corrected_money instead.

The figures are exact integer cents.
"""

from receipts.common.files import read_json
from receipts.common.settings import settings

API_CYCLES = (2022, 2024, 2026)


def derived_path():
    return settings().paths.intermediate / 'square_one' / 'derived.json'


class Corrected:
    """The derivation's corrected figures, in cents, under Variant A."""

    def __init__(self, output):
        self.snapshot = output['snapshot']
        self.aipac = {
            (key.split('|')[0], int(key.split('|')[1])): entry['aipac_a_cents']
            for key, entry in output['corrected_per_cycle'].items()
        }
        self.pro_israel = {
            (key.split('|')[0], int(key.split('|')[1])): entry['pro_israel_a_cents']
            for key, entry in output['corrected_per_cycle'].items()
        }
        self.counts = output['counts']['A']

    def aipac_cents(self, person_key, cycle):
        """Corrected AIPAC direct for a cycle, in cents; None before 2022.

        Absent from the merge means the API shows $0 for that cycle, so
        an API cycle with no entry corrects to zero, not to the pas2
        figure — that is the derivation's rule (a lower bound for 2022,
        where only AIPAC and the main conduits were pulled).
        """
        if cycle not in API_CYCLES:
            return None
        return self.aipac.get((person_key, cycle), 0)

    def pro_israel_cents(self, person_key, cycle):
        """Corrected pro-Israel direct for a cycle, in cents; None before 2022."""
        if cycle not in API_CYCLES:
            return None
        return self.pro_israel.get((person_key, cycle), 0)


def load():
    """The corrected figures, guarded on the staged snapshot."""
    output = read_json(derived_path())
    if output.get('snapshot') != settings().data_as_of:
        raise SystemExit(
            f'derived.json is from snapshot {output.get("snapshot")}, '
            f'but data_as_of is {settings().data_as_of}; '
            're-run `python3 -m receipts.square_one.derive`'
        )
    return Corrected(output)
