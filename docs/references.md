# Design references

| Reference | What to examine |
| --- | --- |
| [Field Current](https://github.com/LKRCharon/field-current) | Topic sweeps, a review inbox that keeps discoveries distinct from checked entries, and bounded read access for agents. |
| [FreshLit](https://github.com/natevmp/FreshLit) | Search profiles, scheduled invocations and deduplication across runs. |
| [Research Literature Hub](https://github.com/yzyzieee/Research-Literature-Hub) | Structured source records and the progression from catalog metadata to selected records. |
| [Agent Skills](https://github.com/agentskills/agentskills) | A small discovery header and instructions loaded on demand. |
| [PaperQA2](https://github.com/Future-House/paper-qa) | Selecting relevant passages and retaining citations during deeper reading. |
| [SAGE](https://github.com/HughieHu/Sage) | Labeled scientific retrieval queries for evaluating whether the right sources surface. |

The first implementation uses [SQLite FTS5](https://www.sqlite.org/fts5.html) to keep retrieval local and reproducible. Compare keyword ranking with an exact-tag baseline on held-out, date-bounded decisions before adding more retrieval methods.
