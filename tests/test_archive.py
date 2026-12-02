import duckdb

from receipts.common.baseline import snapshot
from receipts.store.archive import export, manifest


def test_each_table_is_exported_with_its_row_count_and_checksum(tmp_path):
    db = duckdb.connect()
    db.execute('CREATE TABLE people AS SELECT * FROM range(3) AS t(n)')
    path, rows = export(db, 'main', 'people', tmp_path)
    assert (path.name, rows) == ('main.people.parquet', 3)
    assert duckdb.sql(f"SELECT sum(n) FROM '{path}'").fetchall() == [(3,)]

    lines = manifest('run-x', 'abc1234', [(path, rows)]).splitlines()
    assert lines[:2] == ['# run\trun-x', '# commit\tabc1234']
    assert f'# snapshot\t{snapshot()}' in lines
    name, count, digest = lines[-1].split('\t')
    assert (name, count, len(digest)) == ('main.people.parquet', '3', 64)
