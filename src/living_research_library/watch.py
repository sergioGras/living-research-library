"""Stage metadata leads for review, indexed by profile, source and revision."""

from datetime import datetime, timezone
import re
from pathlib import Path
import subprocess
from urllib.parse import urlencode, urlsplit
from urllib.request import urlopen
from xml.etree import ElementTree

from .catalog import DEFAULT_CHARS, bounded_page, database, page_args
from .records import identifier, iso_day, jsonl, lead, short_text
from .references import UNKNOWN_REVISION

_ARXIV = "https://export.arxiv.org/api/query"
_ATOM = {"a": "http://www.w3.org/2005/Atom", "s": "http://a9.com/-/spec/opensearch/1.1/"}
_ARXIV_ID = re.compile(r"(\d{4}\.\d{4,5}|[a-zA-Z.-]+/\d{7})v([1-9]\d*)\Z")
_MAX_RESPONSE = 2_000_000


def stage(path: Path, profile: str, leads):
    identifier(profile, "profile")
    inserted = 0
    with database(path, writable=True) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute(
            "CREATE TABLE IF NOT EXISTS leads (profile TEXT NOT NULL, source_id TEXT NOT NULL, "
            "revision TEXT NOT NULL, title TEXT NOT NULL, url TEXT NOT NULL, updated_on TEXT NOT NULL, "
            "PRIMARY KEY (profile, source_id, revision))"
        )
        for candidate in leads:
            candidate = lead(candidate)
            result = db.execute(
                "INSERT INTO leads VALUES (?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(profile, source_id, revision) DO NOTHING",
                (profile, candidate["source_id"], candidate["revision"],
                 candidate["title"], candidate["url"], candidate["updated_on"]),
            )
            inserted += result.rowcount
    return inserted


def import_leads(path: Path, profile: str, feed: Path):
    if path.resolve() == feed.resolve():
        raise ValueError("database and feed must use different paths")
    return stage(path, profile, jsonl(feed, lead))


def inbox(path: Path, profile: str, *, limit=5, offset=0, max_chars=DEFAULT_CHARS):
    identifier(profile, "profile")
    page_args(limit, offset)
    with database(path) as db:
        db.execute("BEGIN")
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        if "leads" not in tables:
            return bounded_page((), total=0, offset=offset, max_chars=max_chars, profile=profile)
        where = "WHERE profile = ?"
        filters = [profile]
        if "evidence" in tables:
            where += (
                " AND (leads.revision = ? OR NOT EXISTS "
                "(SELECT 1 FROM evidence WHERE evidence.source_id = leads.source_id "
                "AND evidence.revision = leads.revision))"
            )
            filters.append(UNKNOWN_REVISION)
        total = db.execute(f"SELECT count(*) FROM leads {where}", filters).fetchone()[0]
        rows = db.execute(
            f"SELECT source_id, revision, title, url, updated_on FROM leads {where} "
            "ORDER BY updated_on DESC, source_id, revision LIMIT ? OFFSET ?", (*filters, limit, offset)
        )
        return bounded_page(
            map(dict, rows), total=total, offset=offset, max_chars=max_chars, profile=profile
        )


def _arxiv_feed(data):
    if len(data) > _MAX_RESPONSE or b"\0" in data or b"<!DOCTYPE" in data.upper():
        raise ValueError("arXiv response is oversized or uses an unsupported XML encoding or DTD")
    root = ElementTree.fromstring(data)
    if root.tag != f'{{{_ATOM["a"]}}}feed':
        raise ValueError("expected an arXiv Atom feed")
    total = int(root.findtext("s:totalResults", "-1", _ATOM))
    entries = []
    for node in root.findall("a:entry", _ATOM):
        raw_id = urlsplit(node.findtext("a:id", "", _ATOM))
        match = _ARXIV_ID.fullmatch(raw_id.path.removeprefix("/abs/"))
        if raw_id.hostname != "arxiv.org" or not raw_id.path.startswith("/abs/") or not match:
            raise ValueError("feed entry has no versioned arXiv ID")
        source, revision = match.groups()
        updated = datetime.fromisoformat(node.findtext("a:updated", "", _ATOM))
        if updated.tzinfo is None:
            raise ValueError("arXiv update timestamp has no timezone")
        updated = updated.astimezone(timezone.utc).date().isoformat()
        entries.append(lead({
            "schema_version": 1,
            "source_id": f"arxiv:{source.lower()}",
            "revision": f"v{revision}",
            "title": " ".join(node.findtext("a:title", "", _ATOM).split()),
            "url": f"https://arxiv.org/abs/{source}v{revision}",
            "updated_on": updated,
        }))
    if total < len(entries) or (total and not entries):
        raise ValueError("arXiv returned an incomplete or invalid result feed")
    if any(left["updated_on"] < right["updated_on"] for left, right in zip(entries, entries[1:])):
        raise ValueError("arXiv results are not ordered by the requested update date")
    return total, entries


def scan_arxiv(path: Path, profile: str, query: str, since: str, *, limit=50, transport="python"):
    """Fetch one public, bounded page ordered by revision date."""
    identifier(profile, "profile")
    query = short_text(query, "public arXiv query", 512)
    iso_day(since, "since")
    if not 1 <= limit <= 100:
        raise ValueError("arXiv limit must be between 1 and 100")
    params = urlencode({
        "search_query": query,
        "max_results": limit,
        "sortBy": "lastUpdatedDate",
        "sortOrder": "descending",
    })
    url = f"{_ARXIV}?{params}"
    if transport == "curl":
        response = subprocess.run(
            ["curl", "--disable", "--silent", "--show-error", "--fail", "--max-time", "20",
             "--max-filesize", str(_MAX_RESPONSE), url],
            stdout=subprocess.PIPE, check=True, timeout=25,
        )
        data = response.stdout
    elif transport == "python":
        with urlopen(url, timeout=20) as response:
            data = response.read(_MAX_RESPONSE + 1)
    else:
        raise ValueError(f"unknown arXiv transport: {transport}")
    total, entries = _arxiv_feed(data)
    candidates = [entry for entry in entries if entry["updated_on"] >= since]
    return {
        "inserted": stage(path, profile, candidates),
        "eligible_on_page": len(candidates),
        "provider_total": total,
        "since": since,
        "window_truncated": total > len(entries) and len(candidates) == len(entries),
    }
