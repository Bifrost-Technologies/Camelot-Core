"""Restore empty DOL SQLite skill tables from a reviewed db-public JSON snapshot.

Stop the server before installing. Existing nonempty tables are never replaced.
Only the ten named skill tables are touched; player and world data are preserved.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sqlite3

TABLES = ('Ability', 'ClassXRealmAbility', 'ClassXSpecialization', 'LineXSpell',
          'SpecXAbility', 'Specialization', 'Spell', 'SpellLine', 'Style', 'StyleXSpell')


def restore(database, source, backup):
    if backup.exists():
        raise ValueError('Use a new backup path; existing backups are preserved')
    connection = sqlite3.connect(f'file:{database.as_posix()}?mode=rw', uri=True)
    try:
        payload = {}
        for table in TABLES:
            if connection.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]:
                raise ValueError(f'{table} is not empty; refusing to replace existing skills')
            raw = (source / (table + '.json')).read_bytes()
            rows = json.loads(raw)
            columns = [entry[1] for entry in connection.execute(f'PRAGMA table_info("{table}")')]
            if not rows or not columns or any(set(columns) - row.keys() for row in rows):
                raise ValueError(f'{table} does not match the installed schema')
            extras = set().union(*(row.keys() for row in rows)) - set(columns)
            if extras - ({'PackageID'} if table == 'LineXSpell' else set()):
                raise ValueError(f'{table} has unsupported columns: {extras}')
            payload[table] = columns, rows, hashlib.sha256(raw).hexdigest()
        backup.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(backup) as destination:
            connection.backup(destination)
        with connection:
            for table, (columns, rows, _) in payload.items():
                names = ','.join('"' + column + '"' for column in columns)
                placeholders = ','.join('?' for _ in columns)
                connection.executemany(f'INSERT INTO "{table}" ({names}) VALUES ({placeholders})',
                                       [[row[column] for column in columns] for row in rows])
            assert connection.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
        return {table: {'rows': len(rows), 'sha256': digest}
                for table, (_, rows, digest) in payload.items()}
    finally:
        connection.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database', required=True, type=Path)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--backup', required=True, type=Path)
    parser.add_argument('--report', required=True, type=Path)
    args = parser.parse_args()
    report = restore(args.database, args.source, args.backup)
    args.report.write_text(json.dumps(report, indent=2) + '\n')
    print('Restored', sum(entry['rows'] for entry in report.values()), 'skill rows in ten tables.')
