# Records and query output

Version 1 uses UTF-8 JSON Lines. Each nonblank line contains one object. Keep reviewed catalogs under project version control and build each project's local SQLite index from its selected catalog.

## Reviewed evidence

| Field | Meaning |
| --- | --- |
| `schema_version` | Integer 1. |
| `id` | Stable, unique evidence record ID. A paper can have several records with their own scopes. |
| `source_id`, `revision` | Canonical source identity and exact version reviewed. Use lowercase `arxiv:` plus the unversioned arXiv ID to match the built-in watch. |
| `title`, `url` | Display title and HTTP(S) source link. |
| `available_on` | UTC date the reviewed record entered the catalog. For evaluation at a historical date, build from the catalog snapshot available on that date. |
| `evidence_level` | `metadata`, `abstract`, `overview`, `method_sections`, `full_text`, `artifact_inspected` or `reproduced`. Record the depth actually supported by the evidence. |
| `tags` | One to twenty scope or method terms using lowercase letters, digits, underscores or hyphens. |
| `summary`, `limitations`, `locator` | Single-line notes about the finding, its limits and where to check it. |
| `requirements` | Up to twelve named facts, expressed as boolean or string values. Supply an empty object when no structured conditions were recorded. |

Applicability compares recorded conditions with the facts supplied to search. An absent fact is unknown. A supplied value of another type or a different value conflicts with the condition. Read the limitations and primary source before applying a method.

`living_research_library.references.source_identity(url)` returns a work ID and URL-asserted revision. It recognizes arXiv, supported DOI URLs, ePrint and ACL Anthology. Other URLs receive a stable `url:` hash of their identity without the fragment. The value `unknown` denotes a revision the URL did not assert. Project adapters can supply a verified revision or alias from their own records.

The command returns the catalog SHA-256, evidence headers, lexical score, and the condition keys that matched, were unknown, or conflicted. Lower BM25 scores rank first within each condition group. Applying a page offset after an index rebuild can skip or repeat results. Restart the query when its catalog digest changes.

## Discovery

A candidate has `schema_version`, `source_id`, `revision`, `title`, `url` and `updated_on`. Within one profile, replaying the same source revision is idempotent. Exact revisions present in the reviewed catalog disappear from the pending view. Other revisions remain available for review. The caller handles DOI aliases, source merging and unsupported version formats.

The `unknown` placeholder keeps a candidate in the pending view, even when a reviewed record uses the same placeholder for that work. Resolve the specific revision during curation.

The catalog and lead queue share a local database file. Keep the candidate queue if you want to preserve its history across index rebuilds. The catalog file remains the record of reviewed evidence. Store publication status, local evidence paths, and experiment outcomes in the consuming project's records.
