import os

APP_DIR = os.path.dirname(os.path.abspath(__file__))

# SQLite FTS5 index, built by indexer.py and read by api.py.
# Can be overridden with LOCATE_INDEX_PATH (e.g. for tests).
INDEX_PATH = os.environ.get('LOCATE_INDEX_PATH',
                            os.path.join(APP_DIR, 'data', 'index.db'))

# Root directories to index, one absolute path per line.
LOCATIONS_FILE = os.environ.get('LOCATE_LOCATIONS_FILE',
                                os.path.join(APP_DIR, 'conf', 'locations.txt'))

# Deleted files that stay findable under /deleted (optional, may be missing).
DELETED_LIST_FILE = os.environ.get('LOCATE_DELETED_LIST_FILE',
                                   '/mnt/2tb/deleted_list.txt')

# Most results a search returns.
MAX_RESULTS = 200
