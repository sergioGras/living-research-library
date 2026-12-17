"""Stable work identifiers derived from known scholarly URL formats."""

import hashlib
import re
from urllib.parse import unquote, urlsplit, urlunsplit

_ARXIV_ID = re.compile(r"(\d{4}\.\d{4,5}|[a-zA-Z.-]+/\d{7})(v[1-9]\d*)?")
_EPRINT_PATH = re.compile(r"/(\d{4}/\d+)(?:\.pdf|/text|/pdf)?")
_ACL_ID = re.compile(r"\d{4}\.[a-z0-9._-]+\.\d+")
UNKNOWN_REVISION = "unknown"


def source_identity(url: str) -> tuple[str, str]:
    """Return a work key and the revision asserted by the URL, if any."""
    parsed = urlsplit(url)
    if parsed.scheme not in {"https", "http"} or not parsed.hostname or parsed.username is not None:
        raise ValueError("expected an HTTP(S) source URL without credentials")
    host = parsed.hostname.removeprefix("www.")
    path = unquote(parsed.path).rstrip("/")

    if host in {"arxiv.org", "export.arxiv.org"}:
        match = re.fullmatch(r"/(?:abs|pdf|html)/(.+)", path.removesuffix(".pdf"))
        if match and (arxiv := _ARXIV_ID.fullmatch(match[1])):
            return f"arxiv:{arxiv[1].lower()}", arxiv[2] or UNKNOWN_REVISION
    elif host in {"doi.org", "dx.doi.org"} and path.startswith("/10."):
        doi = path[1:].lower()
        if doi.startswith("10.48550/arxiv.") and (arxiv := _ARXIV_ID.fullmatch(doi.removeprefix("10.48550/arxiv."))):
            return f"arxiv:{arxiv[1]}", UNKNOWN_REVISION
        if re.fullmatch(r"10\.\d{4,9}/[a-z0-9._:/-]+", doi) and len(doi) <= 156:
            return f"doi:{doi}", UNKNOWN_REVISION
    elif host in {"eprint.iacr.org", "opencryptology.org"}:
        if eprint := _EPRINT_PATH.fullmatch(path):
            return f"eprint:{eprint[1]}", UNKNOWN_REVISION
    elif host == "aclanthology.org":
        acl_id = path.removeprefix("/").removesuffix(".pdf").lower()
        if _ACL_ID.fullmatch(acl_id):
            return f"doi:10.18653/v1/{acl_id}", UNKNOWN_REVISION

    stable_url = urlunsplit((parsed.scheme, parsed.netloc.lower(), parsed.path, parsed.query, ""))
    digest = hashlib.sha256(stable_url.encode("utf-8")).hexdigest()
    return f"url:{digest}", UNKNOWN_REVISION
