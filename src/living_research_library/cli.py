"""CLI for local search and candidate intake."""

import argparse
import json
import sqlite3
import subprocess
import sys
from pathlib import Path
from xml.etree.ElementTree import ParseError

from .catalog import DEFAULT_CHARS, index, search, show
from .records import encode, facts
from .watch import import_leads, inbox, scan_arxiv


def _page_flags(parser):
    parser.add_argument("--limit", type=int, default=5)
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--max-chars", type=int, default=DEFAULT_CHARS)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="living-research")
    parser.add_argument("--db", type=Path, required=True, help="Local SQLite database for one project")
    sub = parser.add_subparsers(dest="command", required=True)
    index_cmd = sub.add_parser("index", help="Build the search index from reviewed JSONL")
    index_cmd.add_argument("catalog", type=Path)
    search_cmd = sub.add_parser("search", help="Retrieve ranked evidence headers")
    search_cmd.add_argument("query")
    search_cmd.add_argument("--facts", default="{}", help="JSON object describing the current decision")
    _page_flags(search_cmd)
    show_cmd = sub.add_parser("show", help="Open a reviewed evidence record")
    show_cmd.add_argument("id")
    import_cmd = sub.add_parser("watch-import", help="Stage a normalized JSONL feed")
    import_cmd.add_argument("profile")
    import_cmd.add_argument("feed", type=Path)
    scan_cmd = sub.add_parser("watch-arxiv", help="Stage one page from a public arXiv query")
    scan_cmd.add_argument("profile")
    scan_cmd.add_argument("query")
    scan_cmd.add_argument("--since", required=True, help="Earliest arXiv update date in UTC")
    scan_cmd.add_argument("--limit", type=int, default=50)
    scan_cmd.add_argument("--transport", choices=("python", "curl"), default="python")
    inbox_cmd = sub.add_parser("watch-list", help="List leads awaiting review")
    inbox_cmd.add_argument("profile")
    _page_flags(inbox_cmd)

    args = parser.parse_args(argv)
    try:
        if args.command == "index":
            result = index(args.db, args.catalog)
        elif args.command == "show":
            result = show(args.db, args.id)
        elif args.command == "watch-import":
            result = {"inserted": import_leads(args.db, args.profile, args.feed)}
        elif args.command == "watch-arxiv":
            result = scan_arxiv(
                args.db, args.profile, args.query, args.since,
                limit=args.limit, transport=args.transport,
            )
        else:
            options = {"limit": args.limit, "offset": args.offset, "max_chars": args.max_chars}
            if args.command == "search":
                result = search(args.db, args.query, observed=facts(json.loads(args.facts)), **options)
            else:
                result = inbox(args.db, args.profile, **options)
        print(encode(result))
    except (ValueError, OSError, sqlite3.Error, ParseError, subprocess.SubprocessError) as error:
        print(f"living-research: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
