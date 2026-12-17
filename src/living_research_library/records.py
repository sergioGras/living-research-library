"""Validation for the version 1 catalog and discovery formats."""

import json
import re
from datetime import date
from itertools import count
from pathlib import Path
from urllib.parse import urlsplit

_MAX_LINE_BYTES = 16_384
_ID = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9._:/-]*\Z")
_TAG = re.compile(r"[a-z0-9][a-z0-9_-]*\Z")
_NETWORK_SCHEMES = {"https", "http"}
_EVIDENCE_LEVELS = {
    "metadata", "abstract", "full_text", "reproduced", "overview", "method_sections",
    "artifact_inspected",
}


def encode(value):
    """Stable JSON for storage and measured CLI output."""
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def identifier(value, key):
    if not isinstance(value, str) or len(value) > 160 or not _ID.fullmatch(value):
        raise ValueError(f"{key} must be a nonempty identifier of at most 160 characters")
    return value


def short_text(value, key, maximum):
    if not isinstance(value, str) or not value.strip() or len(value) > maximum:
        raise ValueError(f"{key} must be nonempty text of at most {maximum} characters")
    if any(ord(char) < 32 or 0xD800 <= ord(char) <= 0xDFFF for char in value):
        raise ValueError(f"{key} must be single-line Unicode text")
    return value.strip()


def iso_day(value, key):
    if not isinstance(value, str):
        raise ValueError(f"{key} must be a YYYY-MM-DD date")
    day = date.fromisoformat(value)
    if day.isoformat() != value:
        raise ValueError(f"{key} must be a YYYY-MM-DD date")
    return day


def facts(value):
    if not isinstance(value, dict) or len(value) > 12:
        raise ValueError("facts must be an object with at most 12 entries")
    for key, item in value.items():
        identifier(key, "fact key")
        if type(item) is not bool:
            short_text(item, key, 100)
    return value


def expect_fields(row, keys):
    if not isinstance(row, dict) or row.keys() != set(keys.split()):
        raise ValueError(f"expected exactly these fields: {keys}")
    if type(row["schema_version"]) is not int or row["schema_version"] != 1:
        raise ValueError("expected schema_version 1")


def citation(row, date_key):
    identifier(row["source_id"], "source_id")
    identifier(row["revision"], "revision")
    row["title"] = short_text(row["title"], "title", 280)
    url = urlsplit(short_text(row["url"], "url", 600))
    if url.scheme not in _NETWORK_SCHEMES or not url.hostname or url.username is not None:
        raise ValueError("url must be an HTTP(S) source URL without credentials")
    iso_day(row[date_key], date_key)


def evidence(row):
    expect_fields(
        row, "schema_version id source_id revision title url available_on evidence_level "
        "tags summary limitations locator requirements"
    )
    identifier(row["id"], "id")
    citation(row, "available_on")
    level = row["evidence_level"]
    if not isinstance(level, str) or level not in _EVIDENCE_LEVELS:
        raise ValueError("unsupported evidence_level")
    tags = row["tags"]
    if not isinstance(tags, list) or not 1 <= len(tags) <= 20:
        raise ValueError("tags must contain 1 to 20 entries")
    for tag in tags:
        if not isinstance(tag, str) or len(tag) > 64 or not _TAG.fullmatch(tag):
            raise ValueError("tags must use lowercase letters, digits, underscores or hyphens")
    if len(set(tags)) != len(tags):
        raise ValueError("tags must be unique")
    row["tags"] = sorted(tags)
    row["summary"] = short_text(row["summary"], "summary", 600)
    row["limitations"] = short_text(row["limitations"], "limitations", 1200)
    row["locator"] = short_text(row["locator"], "locator", 240)
    facts(row["requirements"])
    return row


def lead(row):
    expect_fields(row, "schema_version source_id revision title url updated_on")
    citation(row, "updated_on")
    return row


def jsonl(path: Path, validate, digest=None):
    """Read one bounded record at a time and optionally hash the exact input."""
    with path.open("rb") as stream:
        for number in count(1):
            line = stream.readline(_MAX_LINE_BYTES + 1)
            if not line:
                break
            if len(line) > _MAX_LINE_BYTES:
                raise ValueError(f"{path}:{number}: record exceeds {_MAX_LINE_BYTES} bytes")
            if digest is not None:
                digest.update(line)
            if not line.strip():
                continue
            try:
                yield validate(json.loads(line.decode("utf-8-sig" if number == 1 else "utf-8")))
            except (ValueError, RecursionError) as error:
                raise ValueError(f"{path}:{number}: {error}") from error
