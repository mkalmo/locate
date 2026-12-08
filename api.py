#!/usr/bin/env python3
"""The Locate search API (spec/general.md section 5, spec/stack.md section 6)."""

import os
import sqlite3
import sys
import traceback

import config
from web_helper import WebHelper


class ApiError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message


TYPES = ('', 'D', 'F')


def match_expression(query):
    """Turn user input into a safe FTS5 MATCH expression, or None if empty.

    Every word becomes a quoted phrase, so FTS5 syntax in the input is plain
    text. A trailing * is kept as a prefix search. Words are ANDed.
    """
    terms = []
    for word in query.split():
        prefix = word.endswith('*')
        word = word.replace('"', '').rstrip('*')
        if not any(c.isalnum() for c in word):
            continue
        terms.append(f'"{word}"' + ('*' if prefix else ''))
    return ' '.join(terms) if terms else None


def find_paths(expression, kind):
    if not os.path.isfile(config.INDEX_PATH):
        raise ApiError(503, 'Index not built yet, run indexer.py')

    sql = 'SELECT path FROM entry WHERE entry MATCH ?'
    params = [expression]
    if kind:
        sql += ' AND type = ?'
        params.append(kind)
    sql += ' ORDER BY rank LIMIT ?'
    params.append(config.MAX_RESULTS)

    conn = sqlite3.connect(f'file:{config.INDEX_PATH}?mode=ro', uri=True)
    try:
        return [row[0] for row in conn.execute(sql, params)]
    except sqlite3.OperationalError as e:
        raise ApiError(400, f'Cannot search for this: {e}')
    finally:
        conn.close()


def build_tree(paths):
    """Turn paths into the node tree of spec/general.md section 4.2."""
    roots = []
    folders = {}  # path prefix -> folder node

    for path in paths:
        segments = [s for s in path.split('/') if s]
        if not segments:
            continue
        children = roots
        prefix = ''
        for segment in segments[:-1]:
            prefix += '/' + segment
            node = folders.get(prefix)
            if node is None:
                node = {'text': segment, 'href': 'doublecmd://' + prefix}
                folders[prefix] = node
                children.append(node)
            children = node.setdefault('nodes', [])
        children.append({'text': segments[-1]})

    return roots


def search(web):
    query = web.get_param('query', '')
    kind = web.get_param('type', '')
    if kind not in TYPES:
        raise ApiError(400, f'Invalid type: {kind} (use empty, D or F)')

    expression = match_expression(query)
    if expression is None:
        return []
    return build_tree(find_paths(expression, kind))


COMMANDS = {'search': search}


def main():
    web = WebHelper()
    try:
        cmd = web.get_param('cmd')
        handler = COMMANDS.get(cmd)
        if handler is None:
            raise ApiError(400, f'Unknown command: {cmd}. '
                                f'Supported: {", ".join(COMMANDS)}')
        if web.method != 'GET':
            raise ApiError(405, f'{cmd} accepts only GET')
        result = handler(web)
    except ApiError as e:
        web.render_json_and_exit(e.status, {'error': e.message})
    except Exception as e:
        traceback.print_exc(file=sys.stderr)
        web.render_json_and_exit(500, {'error': f'Server error: {e}'})
    web.render_json_and_exit(200, result)


if __name__ == '__main__':
    main()
