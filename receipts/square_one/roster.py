"""Roster input for the square-one re-derivation.

The roster — who is in the tracker, and which FEC candidate IDs belong to
each person — comes from the roster step's output, one row per person as
the tracker counts them. No figure is ever read from the published
dataset. The §8 item 15 double-count record is likewise an input: the
derivation re-derives the double-count decisions from the weball files
and checks them against this record, never the other way round.
"""

import json
import re
from pathlib import Path

from receipts.common.settings import load_roster
from receipts.transform.assemble import tracked_people

ROSTER_FIELDS = (
    'person_key',
    'full_name',
    'chamber_119',
    'chamber_120',
    'state',
    'district_119',
    'district_120',
    'party_119',
    'party_120',
    'in_119th',
    'in_120th',
    'fec_candidate_ids',
    'senate_class',
)
# A person entered twice (two keys, one FEC ID) is kept under the
# Bioguide-style key, as dbt/models/marts/tracked_people.sql decides.
BIOGUIDE_KEY = re.compile(r'[A-Za-z][0-9]{6}')


def _preference(person_key: str) -> str:
    return ('0' if BIOGUIDE_KEY.fullmatch(person_key) else '1') + person_key


def second_entries(rows: list[dict]) -> set[str]:
    """Keys that share an FEC ID with a preferred key: the person's second entry."""
    preferred: dict[str, str] = {}
    for row in rows:
        for candidate_id in row.get('fec_candidate_ids') or []:
            kept = preferred.get(candidate_id)
            if kept is None or _preference(row['person_key']) < _preference(kept):
                preferred[candidate_id] = row['person_key']
    return {
        row['person_key']
        for row in rows
        for candidate_id in row.get('fec_candidate_ids') or []
        if preferred[candidate_id] != row['person_key']
    }


def people_from(rows: list[dict]) -> list[dict]:
    """One dict per tracked person, roster fields only, second entries folded in."""
    skipped = second_entries(rows)
    tracked = [row['person_key'] for row in rows if row['person_key'] not in skipped]
    return [
        {field: person.get(field) for field in ROSTER_FIELDS}
        | {'fec_candidate_ids': list(person['fec_candidate_ids'])}
        for person in tracked_people(tracked, rows)
    ]


def tracked_roster() -> list[dict]:
    """The tracked people, from the roster step's output."""
    return people_from(load_roster())


def person_of(people: list[dict]) -> dict[str, str]:
    """FEC candidate ID -> person_key (first person wins on a shared ID)."""
    found: dict[str, str] = {}
    for person in people:
        for candidate_id in person['fec_candidate_ids']:
            found.setdefault(candidate_id, person['person_key'])
    return found


def load_dedup_applied(path: Path) -> list[dict]:
    """The recorded §8 item 15 double-count decisions, as data."""
    with open(path, encoding='utf-8') as f:
        return json.load(f)
