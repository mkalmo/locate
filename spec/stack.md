# Locate: Technology Stack

This spec covers how the behaviour in [general.md](general.md) is built. The stack is the same as
`~/git/other/article-db`, and the scaffolding was copied from that project.

## 1. Overview

| Part | Technology |
|---|---|
| Search index | SQLite with the FTS5 full-text extension (one file, `data/index.db`) |
| Indexer | `indexer.py`: a Python 3 script that uses only the standard library and runs from cron |
| API | `api.py`: a Python 3 CGI script that uses only the standard library, run by nginx through fcgiwrap |
| UI | React 18 and TypeScript (`.tsx`), compiled in the browser by Babel standalone and loaded by SystemJS. There is no build step and no npm. |
| Styling | Bootstrap 5.3 (from a CDN), dark theme |
| Tree view | react-complex-tree 2.6.4 (`libs/react-complex-tree.js`, the browser bundle) |
| Dev server | `serve-dev.sh`: Python's built-in HTTP server, which also runs `.py` files as CGI, on `http://localhost:8081/` |
| Deployment | `deploy.sh`: rsync to `/var/www/html/locate` |

There are no Python packages to install. The JavaScript libraries are committed to `libs/`.

## 2. Project layout

```
api.py               CGI entry point, the JSON API (to be written)
indexer.py           builds data/index.db (to be written)
config.py            paths and limits, each overridable by an environment variable
web_helper.py        CGI request and response helper (copied from article-db)
conf/locations.txt   roots to index, one per line
data/index.db        the index (not in git, not deployed)
index.html           page shell: import map, Bootstrap, the loader
front/
  systemjs-setup.js  compiles .ts/.tsx in the browser and fixes the loading order
  index.tsx          UI entry point (currently a placeholder)
  http.ts            apiCall(): fetch wrapper that URL-encodes parameters and raises the server's error message
  common.tsx         ErrorAlert component
libs/                babel, systemjs, react, react-dom, react-complex-tree (.js, .css, LICENSE)
serve-dev.sh, deploy.sh, install.txt
```

## 3. Configuration

`config.py` replaces the old `conf.properties`. Each value can be overridden with an environment variable.

| Setting | Env override | Default |
|---|---|---|
| `INDEX_PATH` | `LOCATE_INDEX_PATH` | `<app>/data/index.db` |
| `LOCATIONS_FILE` | `LOCATE_LOCATIONS_FILE` | `<app>/conf/locations.txt` |
| `DELETED_LIST_FILE` | `LOCATE_DELETED_LIST_FILE` | `/mnt/2tb/deleted_list.txt` (optional; a missing file is skipped with a warning) |
| `MAX_RESULTS` | n/a | `200` |

## 4. Index (SQLite FTS5)

Schema:

```sql
CREATE VIRTUAL TABLE entry USING fts5(
    name,                 -- base name, tokenized
    type UNINDEXED,       -- 'D' or 'F'
    path UNINDEXED,       -- absolute path
    tokenize = 'unicode61 remove_diacritics 2'
);
```

- **Tokenizer:** `unicode61` treats every character that is not a letter or a digit as a separator, so
  `_ . ' , - +` split words with no extra code. Searches are case-insensitive.
- **Diacritics are folded.** `horbok` matches `Hörbok`. This is a deliberate change from the Lucene
  version and suits the Swedish, Norwegian and Estonian collections.
- **No stop words.** `the` is an ordinary word and must match. This is also a deliberate change.
- **Ranking:** `ORDER BY rank`, which is FTS5's BM25 score.
- **Type filter:** `type` is unindexed, so the filter is a plain `AND type = ?` next to the `MATCH`.

Measured on this machine against the current 7 locations: 99,513 entries, an index of about 19 MB,
a build time of 0.2 s with the disk cache warm, and 14 ms for one query including Python startup.

## 5. Indexer (`indexer.py`)

- It is run as `./indexer.py` with no arguments and reads `config.py`. A missing configuration directory
  can no longer happen.
- It walks each root with `os.walk(followlinks=False)`, so symlink cycles are impossible. An `onerror`
  handler logs unreadable directories to stderr and the walk continues.
- It adds each root itself, plus every subdirectory and file. Deleted-list lines are added as type `F`
  with the path `/deleted` + line.
- **Atomic rebuild:** it writes to `index.db.tmp` in a single transaction, closes the file, and then
  moves it over `index.db` with `os.replace`. It uses SQLite's default rollback journal, not WAL, so no
  `-wal` or `-shm` files sit beside the index. A request that is reading the old file keeps its handle
  and finishes normally.
- When it finishes, it prints the entry count and the elapsed time.
- It runs from cron as the owner's user. It needs read access to the media and write access to `data/`.

## 6. API (`api.py`)

It follows the conventions of article-db: one CGI script, the operation chosen with `cmd`, and JSON in
and out through `WebHelper`. Errors come back as `{"error": "<message>"}` with a 4xx or 5xx status.

### `GET api.py?cmd=search&query=<text>&type=<''|D|F>`

This is the endpoint that general.md section 5 calls `/api/search`. The response body is the same node
tree described there.

- The index is opened read-only on every request: `sqlite3.connect('file:<path>?mode=ro', uri=True)`.
  A rebuilt index is therefore picked up immediately.
- **Query sanitizing:** user input is never passed to `MATCH` as is.
  1. Split the input on whitespace.
  2. For each word, remove double quotes and a trailing `*`, then wrap the word in double quotes.
  3. Add the `*` back after the closing quote: `cod*` becomes `"cod"*`, which is a prefix search.
  4. Join the words with spaces. In FTS5 that means AND.

  `"…"` is a phrase in FTS5. A word with punctuation, such as `R.C`, becomes the phrase `r c`, which still
  matches the indexed name. Input that leaves no words gives `[]`. Any remaining `sqlite3.OperationalError`
  becomes a `400` with a readable message instead of a `500`.
- If the index file is missing, the response is a `503` with `{"error": "Index not built yet, run indexer.py"}`.
- An unknown `cmd` gets a `400` that lists the supported commands.

## 7. UI

- The page shell is `index.html`. Its import map points `react`, `react-dom` and `react-complex-tree` at
  `libs/`. `front/systemjs-setup.js` loads them in that order and then loads `front/index.tsx`.
- **Requests** go through `apiCall('search', 'GET', null, {query, type})` in `front/http.ts`. It
  URL-encodes the parameters, which fixes the old bug, and turns error responses into exceptions that are
  shown with `ErrorAlert`.
- **Tree:** `react-complex-tree` with `UncontrolledTreeEnvironment` and `StaticTreeDataProvider`.
  - The API's nested nodes are flattened into the library's item map
    (`{index, isFolder, children, data}`). Use a generated unique `index` per node, because names repeat.
  - Every folder index goes into `viewState.<treeId>.expandedItems`, so the tree opens fully expanded.
  - `renderItemTitle` renders folders that have an `href` as `<a href="doublecmd://…">` links.
  - The `env` key (or the tree's `key` prop) is changed on every search, so the tree is rebuilt and the
    expanded state starts over.
  - `libs/react-complex-tree.css` (the library's "modern" theme, which imports the base
    `libs/react-complex-tree-base.css`) is loaded, and its CSS variables are adjusted in `index.html` to
    fit Bootstrap's dark theme.
  - The interaction mode is `click-arrow-to-expand`, so clicking a directory link opens Double Commander
    without collapsing the node.
- **Form:** Bootstrap radio buttons for Both, Dir and File; an input group with the search box and the
  *Go!* button; Enter submits.

## 8. Development and deployment

- **Development:** run `./serve-dev.sh` and open `http://localhost:8081/`. Port 8081 is used so it does not
  clash with article-db's dev server on 8080. Build a development index first with `./indexer.py`,
  pointing the `LOCATE_*` variables at test data if needed.
- **Deployment:** follow `install.txt`.
  - The app is deployed to **one place only**, `/var/www/html/locate`. The web app and the indexer run
    from the same copy and share the same `config.py`. `deploy.sh` updates both, and there is no
    separate install of the indexer.
  - nginx runs only `/locate/api.py` through fcgiwrap. It denies every other `.py` file and the `data/`
    and `conf/` directories, so the index and the indexer cannot be reached from the web.
  - `deploy.sh` copies the app with rsync. `data/` is excluded, and rsync's `--delete` does not remove
    excluded files, so the index and its log survive a deploy.
  - **`conf/locations.txt` is managed in the repo.** `deploy.sh` overwrites the deployed copy, so edit it
    in the project and redeploy, never on the server. After changing it, rebuild the index by hand with
    `/var/www/html/locate/indexer.py`.
  - The indexer runs nightly from the owner's crontab:
    ```
    17 3 * * * flock -n /tmp/locate-indexer.lock /var/www/html/locate/indexer.py >> /var/www/html/locate/data/indexer.log 2>&1
    ```
    `flock -n` skips a run while the previous one is still going, because two runs would collide on
    `index.db.tmp`. The output goes to `data/indexer.log` instead of cron mail. `indexer.py` starts with
    `#!/usr/bin/env python3` and is executable; rsync keeps the executable bit.
  - Ownership: the owner's user runs both the deploy and the cron job, so it owns the code and `data/`.
    `www-data` needs read access only to `data/index.db`.
- **Retiring the old app:** stop and disable `my-jetty.service`, which runs the old app on port 8090.

## 9. Dependencies and versions

| Library | Version | Source |
|---|---|---|
| React, ReactDOM | 18 (UMD production builds) | copied from article-db |
| Babel standalone | from article-db (Jan 2025) | copied from article-db |
| SystemJS | from article-db | copied from article-db |
| react-complex-tree | 2.6.4 | npm `lib/bundle.js`, `lib/style-modern.css` (its `@import` points at `lib/style.css`, copied as `react-complex-tree-base.css`), MIT |
| Bootstrap | 5.3.3 | jsDelivr CDN |
| Python | 3.14 (standard library only) | system |
| SQLite | 3.46 with FTS5 | system Python's `sqlite3` |

The react-complex-tree bundle is a UMD file that takes React from the global `React`. This works
because React's UMD build sets `window.React` when SystemJS loads it, which is why `systemjs-setup.js`
loads `react` first.
