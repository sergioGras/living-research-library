"""Build a local SQLite index and query it with bounded output."""

import hashlib
import json
import re
import sqlite3
import unicodedata
from contextlib import closing, contextmanager
from pathlib import Path

from .records import encode, evidence, facts, identifier, jsonl

DEFAULT_CHARS = 3000
_TABLES = (
    "CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL)",
    "CREATE TABLE IF NOT EXISTS evidence (id TEXT PRIMARY KEY, source_id TEXT NOT NULL, "
    "revision TEXT NOT NULL, body TEXT NOT NULL)",
    "CREATE INDEX IF NOT EXISTS evidence_source ON evidence(source_id, revision)",
    "CREATE VIRTUAL TABLE IF NOT EXISTS terms USING fts5(id UNINDEXED, title, tags, summary)",
)


@contextmanager
def database(path: Path, *, writable=False):
    mode = "rwc" if writable else "ro"
    with closing(sqlite3.connect(path.resolve().as_uri() + f"?mode={mode}", uri=True)) as connection:
        connection.row_factory = sqlite3.Row
        yield connection


def index(path: Path, catalog: Path):
    """Replace the reviewed index atomically from a versioned catalog."""
    if path.resolve() == catalog.resolve():
        raise ValueError("database and catalog must use different paths")
    digest = hashlib.sha256()
    count = 0
    with database(path, writable=True) as db, db:
        db.execute("BEGIN IMMEDIATE")
        for statement in _TABLES:
            db.execute(statement)
        db.execute("DELETE FROM terms")
        db.execute("DELETE FROM evidence")
        for record in jsonl(catalog, evidence, digest):
            record_id = record["id"]
            try:
                db.execute("INSERT INTO evidence VALUES (?, ?, ?, ?)", (
                    record_id, record["source_id"], record["revision"], encode(record),
                ))
            except sqlite3.IntegrityError as error:
                raise ValueError(f"duplicate evidence ID: {record_id}") from error
            db.execute("INSERT INTO terms VALUES (?, ?, ?, ?)", (
                record_id, record["title"], " ".join(record["tags"]), record["summary"],
            ))
            count += 1
        snapshot = digest.hexdigest()
        db.execute("INSERT OR REPLACE INTO metadata VALUES ('catalog_sha256', ?)", (snapshot,))
    return {"count": count, "catalog_sha256": snapshot}


def applicability(requirements, observed):
    matched, unknown, conflicts = [], [], []
    for key, expected in sorted(requirements.items()):
        if key not in observed:
            unknown.append(key)
        elif type(expected) is not type(observed[key]) or expected != observed[key]:
            conflicts.append(key)
        else:
            matched.append(key)
    status = 3 if conflicts else 2 if unknown else 0 if matched else 1
    return status, {
        "status": ("conditions_met", "no_conditions_recorded", "conditions_unknown", "conditions_conflict")[status],
        "matched": matched, "unknown": unknown, "conflicts": conflicts,
    }


def bounded_page(rows, *, total, offset, max_chars, **metadata):
    """Fit complete ranked headers, including pagination metadata, into a character cap."""
    if not 256 <= max_chars <= 16_000:
        raise ValueError("max_chars must be between 256 and 16000")
    results = []
    page = {**metadata, "results": results, "remaining": 0, "next_offset": None}

    def update_counts():
        consumed = offset + len(results)
        page["remaining"] = max(total - consumed, 0)
        page["next_offset"] = consumed if page["remaining"] and results else None

    for row in rows:
        results.append(row)
        update_counts()
        if len(encode(page)) + 1 > max_chars:
            results.pop()
            break
    update_counts()
    if not results and page["remaining"]:
        page["reason"] = "first result exceeds the character budget"
    if len(encode(page)) + 1 > max_chars:
        raise ValueError("character budget is too small for pagination metadata")
    return page


def page_args(limit, offset):
    if not 1 <= limit <= 20 or offset < 0:
        raise ValueError("limit must be between 1 and 20 and offset must be nonnegative")


def _expression(query):
    if len(query) > 512:
        raise ValueError("query must be at most 512 characters")
    words = sorted(set(re.findall(r"[^\W_]+", unicodedata.normalize("NFC", query).lower())))
    if not 1 <= len(words) <= 32:
        raise ValueError("query must contain between 1 and 32 distinct words")
    return " OR ".join(f'"{word}"' for word in words)


def search(path: Path, query: str, *, observed=None, limit=5, offset=0, max_chars=DEFAULT_CHARS):
    """Rank keyword hits by known applicability, BM25 and stable record ID."""
    page_args(limit, offset)
    observed = facts({} if observed is None else observed)
    expression = _expression(query)

    def ranking(body):
        status, _ = applicability(json.loads(body)["requirements"], observed)
        return status

    with database(path) as db:
        db.create_function("applicability", 1, ranking, deterministic=True)
        db.execute("BEGIN")
        snapshot = reviewed_snapshot(db)
        total = db.execute("SELECT count(*) FROM terms WHERE terms MATCH ?", (expression,)).fetchone()[0]
        rows = db.execute(
            "SELECT evidence.body, "
            "bm25(terms, 0, 3, 5, 1) AS score "
            "FROM terms JOIN evidence ON evidence.id = terms.id WHERE terms MATCH ? "
            "ORDER BY applicability(evidence.body), score, evidence.id LIMIT ? OFFSET ?",
            (expression, limit, offset),
        )

        def headers():
            for row in rows:
                record = json.loads(row["body"])
                _, scope = applicability(record["requirements"], observed)
                yield {
                    "id": record["id"], "source_id": record["source_id"], "revision": record["revision"],
                    "title": record["title"], "evidence_level": record["evidence_level"],
                    "locator": record["locator"], "url": record["url"], "applicability": scope,
                    "keyword_score": row["score"],
                }

        return bounded_page(headers(), total=total, offset=offset, max_chars=max_chars, catalog_sha256=snapshot)


def show(path: Path, record_id: str):
    """Open one reviewed record using its exact ID."""
    identifier(record_id, "id")
    with database(path) as db:
        db.execute("BEGIN")
        reviewed_snapshot(db)
        row = db.execute("SELECT body FROM evidence WHERE id = ?", (record_id,)).fetchone()
    if row is None:
        raise ValueError(f"unknown evidence ID: {record_id}")
    return json.loads(row["body"])


def reviewed_snapshot(db):
    """Require a reviewed index in a database that can also hold only leads."""
    table = db.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'metadata'").fetchone()
    if table is not None:
        snapshot = db.execute("SELECT value FROM metadata WHERE key = 'catalog_sha256'").fetchone()
        if snapshot is not None:
            return snapshot[0]
    raise ValueError("no reviewed catalog is indexed; run the index command first")
