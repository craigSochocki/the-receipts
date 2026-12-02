#!/usr/bin/env python3
"""Archive one run: every store table and model as Parquet, with a manifest.

Writes data/archive/run=<tag>/<schema>.<table>.parquet and MANIFEST.tsv
(table, rows, sha256 per file, and the run's commit and snapshots).
Unpacking several runs' archives side by side lets one query read a table
across runs, with the run as a partition:
read_parquet('data/archive/*/main.person_money.parquet', hive_partitioning = true).

Usage: python3 -m receipts.store.archive <tag> [commit]
"""

import hashlib
import shutil
import sys

from receipts.common.baseline import candidates_snapshot, snapshot
from receipts.common.log import log, run
from receipts.common.settings import settings
from receipts.store.read import connect

TABLES = 'SELECT table_schema, table_name FROM information_schema.tables ORDER BY 1, 2'


def run_dir(tag):
    return settings().paths.archive / f'run={tag}'


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def export(db, schema, table, folder):
    path = folder / f'{schema}.{table}.parquet'
    db.execute(
        f'COPY (SELECT * FROM "{schema}"."{table}") TO \'{path}\' '
        '(FORMAT parquet, COMPRESSION zstd)'
    )
    (rows,) = db.execute(f'SELECT count(*) FROM "{schema}"."{table}"').fetchone()
    return path, rows


def manifest(tag, commit, exported):
    header = [
        f'# run\t{tag}',
        f'# commit\t{commit}',
        f'# snapshot\t{snapshot()}',
        f'# candidates_snapshot\t{candidates_snapshot()}',
        f'# data_as_of\t{settings().data_as_of}',
        'file\trows\tsha256',
    ]
    lines = [f'{path.name}\t{rows}\t{sha256(path)}' for path, rows in exported]
    return '\n'.join(header + lines) + '\n'


def archive(tag, commit):
    folder = run_dir(tag)
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    with connect() as db:
        exported = [
            export(db, schema, table, folder) for schema, table in db.execute(TABLES).fetchall()
        ]
    (folder / 'MANIFEST.tsv').write_text(manifest(tag, commit, exported))
    return folder, exported


def main():
    tag = sys.argv[1]
    commit = sys.argv[2] if len(sys.argv) > 2 else 'uncommitted'
    folder, exported = archive(tag, commit)
    log.info(f'archived {len(exported)} tables to {folder}')


if __name__ == '__main__':
    run(main)
