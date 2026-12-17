# CLI and data contract

This reference covers the 0.2.2 CLI. See the [record format](records.md) for field definitions and the [README](../README.md) for installation and a complete example.

## Entry point

`living-research --db PATH COMMAND` uses an explicitly selected local SQLite database. Give each project its own database and JSONL catalog. The catalog belongs to the project and can be versioned separately from this package. The database holds a derived search index and a persistent discovery queue. Keep it with the project when you want to retain the queue.

| Command | Input | Output and effect |
| --- | --- | --- |
| `index CATALOG` | Reviewed evidence JSONL | Rebuilds the reviewed index in one transaction. Returns the record count and the SHA-256 of the input bytes. A failed rebuild preserves the prior index. |
| `search QUERY` | Query text and optional `--facts JSON` | Reads ranked headers with evidence depth, citations, revision, keyword score, and condition matches. Returns the catalog digest. |
| `show ID` | An exact catalog ID from search | Reads a single record including its source section, summary and limitations. |
| `watch-import PROFILE FEED` | A project-selected profile and candidate JSONL | Stages candidates by profile, source ID and exact revision. Replaying a feed preserves the same pending revisions. Returns the number newly inserted. |
| `watch-arxiv PROFILE QUERY --since YYYY-MM-DD` | Public arXiv query and lower UTC update date | Requests one page and stages candidates. Returns the eligible count, inserted count, provider total and a truncation flag. Supports `--limit` and `--transport`. A scheduler can invoke this command with explicit date windows. |
| `watch-list PROFILE` | A watch profile | Reads candidates with unresolved revisions or whose exact source revision has no reviewed record in this database. |

Commands report JSON on standard output and command errors on standard error. Unicode is escaped in the JSON stream so that Windows console encodings preserve the original characters when a caller parses the result. Character limits apply to the serialized output. Argument errors use exit status 2. Caught input, storage and provider errors use exit status 1. `watch-arxiv` is the network entry point. Supply public search terms to it and keep private experiment facts in local `search` requests.

## Retrieval for agents

Start with search or list. Both support `--limit`, `--offset` and `--max-chars`. The defaults are five results, offset zero and 3,000 characters including pagination. `remaining` counts hits after the page. A non-null `next_offset` continues the current query against the same snapshot. If the first header exceeds the budget, the page reports that condition. Changing the query, decision facts or input snapshot calls for a fresh first page.

Matching conditions indicate that the facts supplied agree with the recorded conditions. Open a precise record via `show` to see which limitations matter, then verify the source section when evidence could change a decision. A curated record can cover a single scoped method even when several records cite the same paper.

## Reuse and compatibility

Pin a package version or commit for repeatable results. A consumer writes its own adapter from its records to the versioned JSONL format. To customize the tool, install an editable checkout with `python -m pip install -e .`. Keep that development install separate from a pinned research environment. The CLI, JSONL format, and `living_research_library.references.source_identity` are the consumer interfaces. Use the CLI to read and update SQLite. For a consumer upgrade, validate the adapter against the documented format and build a fresh index from its catalog before switching. Preserve the old catalog snapshot and discovery queue for replay or rollback. The [comparison design](catalog-comparison.md) describes a proposed interface for exchanging public paper references.
