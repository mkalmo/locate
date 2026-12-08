# Locate: General Specification

This spec describes what the existing app (`~/git/lucene`, Java 17 + Spring MVC + Lucene 4.5 + AngularJS 1.6) does,
so it can be rebuilt on a different stack. It covers behaviour, not the current implementation. Where the rewrite
deliberately changes behaviour, this spec describes the new behaviour. The implementation is in [stack.md](stack.md).

## 1. Purpose

Locate is a personal file-name search engine for a home media/storage server. It indexes the names of all
files and directories under a configured set of root folders, such as audiobooks, books and lectures on `/mnt/2tb`.
It then lets the user search those names from a browser. Results appear as a directory tree, and each directory
links to a local file manager (Double Commander) so the user can open it.

It does **not** index file contents. Only file and directory names are searched.

The system has two parts:

1. **Indexer**: a command-line batch job that scans the file system and builds the search index.
2. **Web app**: an HTTP server with a JSON search API and a single-page UI.

They share only the index, which sits at a location on disk that both of them know.

## 2. Configuration

This section describes the old app. In the rewrite, `config.py` replaces `conf.properties` (see stack.md, section 3).

The configuration lives in a directory (the *conf dir*) that holds:

### 2.1 `conf.properties`

| Key | Meaning | Example |
|---|---|---|
| `index_location` | Directory where the index is stored. Used by both the indexer and the web app. | `/opt/storage_indexer/.cache` |
| `deleted_list_file` | Path to a text file that lists "deleted" files (see 3.3). The value may contain the placeholder `${conf_dir}`, which is replaced with the absolute path of the conf dir. | `/mnt/2tb/deleted_list.txt` |

### 2.2 `locations.txt`

A UTF-8 text file with one absolute directory path per line. These are the roots to index. Any line that is not
an existing directory is skipped, and a warning `<path> is not a valid directory` goes to stderr.

Example:
```
/mnt/2tb/audio_books_eng
/mnt/2tb/books_it
/mnt/2tb/lectures
```

## 3. Indexer

### 3.1 Invocation

```
indexer <conf-dir>
```

- If no argument is given, it prints `Provide configuration directory as an argument` and exits with code 1.
- If the path does not exist, it prints `<dir> does not exist` and exits with code 1.
- If the path is not a directory, it prints `<dir> is not dir` and exits with code 1.

The indexer is meant to run periodically, for example from cron, by hand, or through a wrapper script.

### 3.2 Scanning

- Every valid root in `locations.txt` is walked recursively. The walk is breadth-first in the current
  implementation, but order does not matter.
- **Every** entry becomes one index document. That includes the root directories themselves and all
  subdirectories and files, hidden ones too.
- There are no exclusion rules and no size or extension filters.

### 3.3 Deleted-files list

The file named by `deleted_list_file` holds one path per line, for files that have been removed from the disk
but should stay findable, so the user can tell they once had them. Each line is indexed as a virtual file whose
path is `/deleted` + `<line>`. For example, the line `/mnt/2tb/books_it/foo.pdf` is indexed as
`/deleted/mnt/2tb/books_it/foo.pdf`.

- These entries do not exist on disk, so they are always indexed as type **file**.
- If the list file is missing, the run fails. Any rewrite should make this optional.

### 3.4 Index document

Each indexed entry stores:

| Field | Content | Searchable how |
|---|---|---|
| `name` | The base name of the entry. The characters `_ . ' , - +` are replaced with spaces, and the result is tokenized into words. In the old app, matching is case-insensitive and English stop words are removed; the rewrite also ignores case, additionally folds diacritics, and keeps stop words (see 4.1). | Full text, by word |
| `type` | `D` for a directory, `F` for a file | Exact |
| `path` | The absolute path, stored as is | Not searched; returned in results |

So `Clean_Code-R.C.Martin.pdf` can be found by `clean`, `code`, `martin` or `pdf`.

### 3.5 Rebuild semantics

Every run **rebuilds the whole index from scratch**, replacing the old one. Updates are not incremental.
When it finishes, the indexer prints the list of locations and deleted entries, followed by `... Indexed ...`.

## 4. Search

### 4.1 Query semantics

The input is a free-text string and an optional type filter.

- If the string is blank, the result is empty and the index is not queried.
- The string is split on whitespace into terms. **All** terms must match the `name` field (AND semantics).
- Matching is by word, not by substring: `code` matches `Clean_Code.pdf`, but `cod` does not.
- Prefix search is supported: `cod*` matches `code`, `codex`, etc. There is no fuzzy matching and no
  `?` wildcard, which drops two features of the Lucene version.
- Matching ignores case and diacritics: `horbok` matches `Hörbok`. There are no stop words, so `the`
  is an ordinary word that must match.
- No input causes a server error. Punctuation and quotes in the input are treated as plain text, and
  anything that still cannot be searched gets a readable error message.
- The type filter is one of these:
  - empty: files and directories (the default)
  - `D`: directories only
  - `F`: files only
- Results are ranked by relevance, and **at most 200** hits are returned.
- The index is reopened for each request, so the web app picks up a new index without a restart.

### 4.2 Result structure: a path tree

The flat list of matching paths is turned into a tree of path segments:

- Each path is split into segments. The intermediate segments become directory nodes, which are merged when
  two results share them. The last segment becomes a leaf.
- Every hit becomes a leaf, **including hits that are directories**. A directory hit is shown as a leaf with
  no children and no link.
- Directory nodes (the intermediate segments) carry a link: `doublecmd://` followed by the absolute path,
  for example `doublecmd:///mnt/2tb/books_it`. Clicking it opens that folder in Double Commander through a
  custom URL handler on the client machine. Leaves have no link.
- The tree has no root node. The response is the list of top-level children, which for absolute paths is
  usually a single node such as `mnt`, plus `deleted` when deleted entries match.
- Children appear in the order they were first seen in the ranked hit list. They are not sorted alphabetically.

## 5. Web API

### `GET /api/search?query=<text>&type=<''|D|F>`

In the new stack this is `GET api.py?cmd=search&query=…&type=…` (see stack.md, section 6).

Both parameters are optional and default to empty. The response is a JSON array of nodes:

```json
[
  {
    "text": "mnt",
    "href": "doublecmd:///mnt",
    "nodes": [
      {
        "text": "2tb",
        "href": "doublecmd:///mnt/2tb",
        "nodes": [
          {
            "text": "books_it",
            "href": "doublecmd:///mnt/2tb/books_it",
            "nodes": [ { "text": "Clean_Code.pdf" } ]
          }
        ]
      }
    ]
  }
]
```

- `text`: segment name (required).
- `href`: present only on directory (intermediate) nodes.
- `nodes`: present only when the node has children.
- A blank query returns `[]`.

Static UI files are served from `/`.

## 6. User interface

The UI is one page with these parts:

1. **Type selector**: radio buttons labelled *Both* (default), *Dir* and *File*.
2. **Search box** with the placeholder "Search for..." and a **Go!** button. Pressing Enter in the box also
   starts a search.
3. **Message area**: shows `No results!` when the result is empty, or the error text when the request fails.
4. **Result tree**: a collapsible tree view of the API response.
   - It opens fully expanded, up to 10 levels deep.
   - Directory nodes are clickable links (`doublecmd://…`), and nodes can be collapsed and expanded.
   - There is no selection highlighting and no border.

Starting a new search clears the message and replaces the tree.

Known bug: the current UI does not URL-encode the query string, so characters such as `&`, `#` and `+` break
the search. The rewrite must encode the parameters.

## 7. Deployment (current, for reference)

- The web app is a WAR deployed to Jetty on port 8090, run as a systemd service under the owner's user account.
- The web app reads `index_location` from a `conf.properties` bundled on its classpath.
- The indexer is a separate JAR, started through `indexer.sh`, which passes the script's own directory as the
  conf dir.
- Single user, on a local network. There is **no authentication**.

## 8. Notes for the rewrite

Keep this behaviour:
- Name-only, word-based search with AND semantics.
- Separator characters (`_ . ' , - +`) split words.
- The type filter.
- The 200-result cap.
- The tree-shaped results with `doublecmd://` directory links.
- The deleted-files list mapped under `/deleted`.
- Full-rebuild indexing that runs as a separate job, with the web app seeing a new index without a restart.

Fix these known problems in the current app:
- The UI does not URL-encode the query.
- Invalid query syntax returns a server error instead of a readable message.
- A missing deleted-list file makes indexing fail.
- An unreadable directory can crash the scan. The current code does not check for a null directory listing.
- The scan follows symlinks without guarding against cycles.
- The readme is out of date: it mentions Maven and Tomcat, but the build is Gradle and the server is Jetty.
