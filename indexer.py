#!/usr/bin/env python3
"""Builds the file-name index (spec/general.md section 3, spec/stack.md section 5).

Walks every root in config.LOCATIONS_FILE and adds each root, subdirectory and
file to a fresh SQLite FTS5 index. Entries of the optional deleted list are
added as files under /deleted. The new index is written to a temporary file
and then moved over the old one, so readers never see a half-built index.
"""

import os
import sqlite3
import sys
import time

import config

SCHEMA = """
CREATE VIRTUAL TABLE entry USING fts5(
    name,
    type UNINDEXED,
    path UNINDEXED,
    tokenize = 'unicode61 remove_diacritics 2'
)
"""


def warn(message):
    print(message, file=sys.stderr)


def read_lines(path):
    with open(path, encoding='utf-8') as f:
        return [line.strip() for line in f if line.strip()]


def read_locations():
    locations = []
    for path in read_lines(config.LOCATIONS_FILE):
        if os.path.isdir(path):
            locations.append(path)
        else:
            warn(f'{path} is not a valid directory')
    return locations


def read_deleted():
    try:
        return read_lines(config.DELETED_LIST_FILE)
    except FileNotFoundError:
        warn(f'{config.DELETED_LIST_FILE} not found, no deleted entries indexed')
        return []


def base_name(path):
    return os.path.basename(path.rstrip('/')) or path


def walk(root):
    """Yield (type, path) for the root and everything below it."""
    root = os.path.normpath(root)
    yield 'D', root

    def on_error(error):
        warn(f'Cannot read {error.filename}: {error.strerror}')

    for dir_path, dir_names, file_names in os.walk(root, onerror=on_error,
                                                   followlinks=False):
        for name in dir_names:
            yield 'D', os.path.join(dir_path, name)
        for name in file_names:
            yield 'F', os.path.join(dir_path, name)


def entries(locations, deleted):
    for root in locations:
        yield from walk(root)
    for line in deleted:
        yield 'F', '/deleted' + ('' if line.startswith('/') else '/') + line


def build(locations, deleted):
    os.makedirs(os.path.dirname(config.INDEX_PATH), exist_ok=True)
    tmp_path = config.INDEX_PATH + '.tmp'
    if os.path.exists(tmp_path):
        os.remove(tmp_path)

    conn = sqlite3.connect(tmp_path)
    try:
        with conn:
            conn.execute(SCHEMA)
            conn.executemany(
                'INSERT INTO entry (name, type, path) VALUES (?, ?, ?)',
                ((base_name(path), kind, path)
                 for kind, path in entries(locations, deleted)))
            count = conn.execute('SELECT count(*) FROM entry').fetchone()[0]
    finally:
        conn.close()

    os.chmod(tmp_path, 0o644)
    os.replace(tmp_path, config.INDEX_PATH)
    return count


def main():
    start = time.monotonic()
    locations = read_locations()
    deleted = read_deleted()

    print('Locations:')
    for path in locations:
        print(f'  {path}')
    print(f'Deleted entries: {len(deleted)}')

    count = build(locations, deleted)
    print(f'... Indexed {count} entries into {config.INDEX_PATH} '
          f'in {time.monotonic() - start:.1f} s')


if __name__ == '__main__':
    main()
