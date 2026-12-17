# Comparing catalogs across projects

Proposed interface. The current CLI supports project-local search and discovery.

## Purpose and inputs

Help a receiving project find references reviewed elsewhere and decide which deserve local review. Use an explicitly prepared bibliography of public references from each participating project. Keep its reviewed evidence catalog, PDFs, annotations, experiments, and local paths in its own workspace.

A versioned bibliography carries a canonical work ID, title, public source URL, and an exact revision when verified. An unknown revision is explicit. Optional tags describe a public source in terms suitable for sharing. Link alternate identifiers only when a reliable source verifies the relationship. Exporting a bibliography is a distinct action from reading or indexing a private catalog. A local adapter supplies the selected public entries. The comparison tool consumes those entries and reads the receiving project's catalog locally.

## Command proposal

```sh
living-research --db recipient.sqlite compare +  --references references.jsonl --query "rainfall sensor calibration" +  --limit 5 --max-chars 3000
```

The command reads explicit input files and emits bounded JSON for a recipient's review. It reports whether a matched work is absent locally, already known at the same revision, known with a revision difference, or known with an unresolved revision. A possible alias collision goes to review. Where an exact duplicate already exists, group the matching public pointers so it consumes one result slot.

Rank eligible records from a common comparison index using a reproducible keyword query, then use a stable identifier to resolve ties. Return the ranking reason, version comparison, public citation, and a continuation tied to the input digests, query and ranking version. Local facts about the recipient's setup are for recipient-side review. Assess whether the cited method fits that setup before recording a local finding or changing a design.

## Acceptance criteria

- Compare supplied inputs locally and reproduce results for the same catalog, references, query, and library revision. A changed input invalidates continuation.
- Keep public references and private assessment fields in distinct formats. Reject unexpected fields, ambiguous identifiers, non-public pointers, credentials in URLs, and excessive record sizes. Use explicit export selection so operators decide what public metadata is shared.
- Exercise exact duplicates, alternate identifiers, different and unknown revisions, disjoint topics, malformed bundles and tight budgets using synthetic examples.
- Report total eligible matches and omitted results, including the case where a first record will exceed the budget. The recipient reviews a candidate before adding a scoped catalog entry. The comparison itself is read-only and offline.
