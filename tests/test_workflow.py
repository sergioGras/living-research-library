import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from living_research_library.catalog import index, search, show
from living_research_library.records import encode
from living_research_library.references import source_identity
from living_research_library.watch import import_leads, inbox, scan_arxiv

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.db = Path(directory.name) / "research.sqlite"

    def test_machine_json_preserves_unicode_across_windows_console_encodings(self):
        catalog = self.db.with_suffix(".jsonl")
        record = json.loads((EXAMPLES / "catalog.jsonl").read_text(encoding="utf-8").splitlines()[0])
        record["title"] = "Précipitations – 雨量"
        catalog.write_text(json.dumps(record) + "\n", encoding="utf-8")
        index(self.db, catalog)
        page = search(self.db, "précipitations")
        serialized = encode(page).encode("ascii")
        self.assertEqual(json.loads(serialized)["results"][0]["title"], record["title"])
        self.assertLessEqual(len(serialized) + 1, 3000)

    def test_revision_remains_pending_until_exact_revision_is_reviewed(self):
        feed = EXAMPLES / "leads.jsonl"
        self.assertEqual(import_leads(self.db, "rainfall", feed), 2)
        self.assertEqual(import_leads(self.db, "rainfall", feed), 0)
        index(self.db, EXAMPLES / "catalog.jsonl")
        self.assertEqual([entry["revision"] for entry in inbox(self.db, "rainfall")["results"]], ["v2"])
        self.assertEqual(inbox(self.db, "other")["results"], [])

    def test_watch_database_has_actionable_error_before_reviewed_index(self):
        import_leads(self.db, "rainfall", EXAMPLES / "leads.jsonl")
        for operation, argument in ((search, "rainfall"), (show, "paired-calibration")):
            with self.assertRaisesRegex(ValueError, "run the index command first"):
                operation(self.db, argument)

    def test_unknown_revision_cannot_hide_a_pending_lead(self):
        catalog = self.db.with_suffix(".jsonl")
        feed = self.db.with_name("feed.jsonl")
        for source, target in (("catalog.jsonl", catalog), ("leads.jsonl", feed)):
            text = (EXAMPLES / source).read_text(encoding="utf-8")
            target.write_text(text.replace('"revision":"v1"', '"revision":"unknown"'), encoding="utf-8")
        index(self.db, catalog)
        import_leads(self.db, "rainfall", feed)
        revisions = {item["revision"] for item in inbox(self.db, "rainfall")["results"]}
        self.assertEqual(revisions, {"unknown", "v2"})

    def test_public_citation_aliases_preserve_known_revisions(self):
        pairs = {
            "https://arxiv.org/pdf/2601.01234v2.pdf": ("arxiv:2601.01234", "v2"),
            "https://doi.org/10.48550/arXiv.2601.01234": ("arxiv:2601.01234", "unknown"),
            "https://aclanthology.org/2026.findings-acl.9999.pdf": (
                "doi:10.18653/v1/2026.findings-acl.9999", "unknown",
            ),
            "https://opencryptology.org/2026/9999/text": ("eprint:2026/9999", "unknown"),
            "https://eprint.iacr.org/2026/9999": ("eprint:2026/9999", "unknown"),
        }
        for url, expected in pairs.items():
            with self.subTest(url=url):
                self.assertEqual(source_identity(url), expected)

    def test_conditions_update_ranking_and_small_page_preserves_the_next_hit(self):
        index(self.db, EXAMPLES / "catalog.jsonl")
        facts = {"paired_reference": True}

        def query(**kwargs):
            return search(self.db, "rainfall calibration", observed=facts, **kwargs)

        page = query(max_chars=650)
        self.assertLessEqual(len(encode(page)) + 1, 650)
        self.assertEqual([row["id"] for row in page["results"]], ["paired-calibration"])
        self.assertEqual(page, query(max_chars=650))
        following = query(offset=page["next_offset"])["results"][0]
        self.assertEqual(following["applicability"]["status"], "conditions_conflict")
        self.assertEqual(show(self.db, "paired-calibration")["revision"], "v1")
        unknown = search(self.db, "rainfall")["results"]
        self.assertTrue(all(row["applicability"]["status"] == "conditions_unknown" for row in unknown))

    def test_bad_rebuild_preserves_the_previous_snapshot(self):
        original = index(self.db, EXAMPLES / "catalog.jsonl")
        bad = self.db.with_suffix(".jsonl")
        lines = (EXAMPLES / "catalog.jsonl").read_text(encoding="utf-8")
        bad.write_text(lines + lines, encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "duplicate evidence ID"):
            index(self.db, bad)
        self.assertEqual(search(self.db, "rainfall")["catalog_sha256"], original["catalog_sha256"])

    @patch("living_research_library.watch.urlopen")
    def test_arxiv_scan_marks_a_truncated_window_and_preserves_version(self, open_url):
        open_url.return_value.__enter__.return_value.read.return_value = b"""
        <feed xmlns="http://www.w3.org/2005/Atom" xmlns:s="http://a9.com/-/spec/opensearch/1.1/">
          <s:totalResults>2</s:totalResults>
          <entry>
            <id>https://arxiv.org/abs/2601.01234v2</id>
            <updated>2026-02-01T10:00:00Z</updated>
            <title>Synthetic rainfall benchmark</title>
          </entry>
        </feed>
        """
        result = scan_arxiv(self.db, "rainfall", "ti:rainfall", "2026-01-03", limit=1)
        self.assertTrue(result["window_truncated"])
        self.assertEqual(result["inserted"], 1)
        candidate = inbox(self.db, "rainfall")["results"][0]
        self.assertEqual((candidate["source_id"], candidate["revision"]), ("arxiv:2601.01234", "v2"))
