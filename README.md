# Living Research Library

An open-source research library for agents. Keep track of papers around a research question, review their findings, and retrieve the evidence that fits the next decision.

The local Python CLI combines a discovery queue with deterministic search over reviewed records. A research team owns its JSONL catalog. SQLite stores its local index and candidate queue, while the repository ships reusable code and synthetic examples.

## Quick start

Use Python 3.11 or later with SQLite FTS5. Install from this checkout.

```sh
python -m pip install .
living-research --db demo.sqlite watch-import rainfall examples/leads.jsonl
living-research --db demo.sqlite watch-list rainfall
living-research --db demo.sqlite index examples/catalog.jsonl
living-research --db demo.sqlite watch-list rainfall
living-research --db demo.sqlite search "rainfall calibration"
living-research --db demo.sqlite show paired-calibration
```

The example imports two synthetic revisions. After indexing the reviewed catalog, the inbox shows only v2. Search returns short evidence headers. A missing decision fact is shown as unknown. Pass a JSON object with `--facts` to compare recorded conditions against the experiment. In POSIX shells, for example, use `--facts '{"paired_reference":true}'`.

Search uses SQLite FTS5 BM25 over titles, tags, and summaries. The order favors matching conditions, then records with no conditions, missing facts, and conflicting facts. BM25 and the record ID break ties within each group. Each page defaults to five headers and 3,000 characters, including the pagination fields. Follow `next_offset` against the same snapshot and query if more results are needed. Read a full record only when it can affect the decision.

## Run a public watch

```sh
living-research --db demo.sqlite watch-arxiv forecasting 'ti:nowcasting' --since 2026-01-01
living-research --db demo.sqlite watch-list forecasting
```

Use a query that can be sent to arXiv. The command stages one bounded page of recent revisions and reports when more results may fall within the requested UTC window. Choose a narrower query or shorter overlapping window when the page is truncated. The first release expects the caller to choose and record these windows. Run the command manually or from a scheduler with a single arXiv connection and at least three seconds between requests. [arXiv API manual](https://info.arxiv.org/help/api/user-manual.html) · [arXiv API limits](https://info.arxiv.org/help/api/tou.html)

Use `--transport curl` when you need the TLS trust settings of an installed curl 8.4 or newer. The default uses Python's HTTPS client.

Review candidate evidence against its primary source, write the reviewed record to the project catalog, and rebuild the index. The inbox compares exact source IDs and revisions. Use a project-owned adapter to normalize aliases and keep provenance consistent. Search returns reviewed material only.

- [Record format and output semantics](docs/records.md)
- [CLI and data contract](docs/cli.md)
- [Agent skill](skills/living-research-library/SKILL.md)
- [Design references](docs/references.md)
- [Shared maintenance workflow](CONTRIBUTING.md)
