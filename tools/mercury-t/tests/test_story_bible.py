import tempfile
import unittest
from pathlib import Path

from mercury_t.story_bible import analyze_story_bible, load_story_bible, render_story_intelligence


BIBLE = {
    "entities": [{
        "id": "nikita",
        "name": "Никита",
        "aliases": ["Никита", "Никите", "Никиту"],
        "canon_status": "confirmed",
        "facts": ["30 лет", "Не пьёт алкоголь"],
        "conflict_patterns": [
            {"id": "age", "description": "Возраст отличается", "pattern": r"Никит\w*\s+был\w*\s+31\s+год\w*"},
            {"id": "alcohol", "description": "Алкоголь", "pattern": r"Никит\w*\s+выпил\s+вино"}
        ],
        "editorial_questions": ["Это точно Никита?"]
    }],
    "timeline": {"events": [], "note": "Не заполнена."},
    "plot_threads": [{
        "id": "call", "title": "Звонок", "status": "unresolved",
        "reader_question": "Что значит звонок?", "patterns": [r"неизвестн\w* номер"],
        "resolution_patterns": []
    }],
    "reader_memory": [{
        "id": "call", "title": "Тихий звонок", "importance": "high",
        "seed_patterns": [r"неизвестн\w* номер"],
        "callback_patterns": [r"неизвестн\w* номер"],
        "intended_re_read_effect": "Переосмысление."
    }]
}


class StoryBibleTests(unittest.TestCase):
    def test_explicit_canon_conflict_is_review_candidate(self):
        docs = [("chapter-01.md", "Никита был 31 год. Никита выпил вино.")]
        report = analyze_story_bible(docs, BIBLE)
        self.assertEqual(len(report["possible_canon_conflicts"]), 2)
        self.assertTrue(all(item["status"] == "REVIEW_CANDIDATE" for item in report["possible_canon_conflicts"]))

    def test_missing_mentions_are_not_conflicts(self):
        report = analyze_story_bible([("chapter-01.md", "Он вошёл в комнату.")], BIBLE)
        self.assertEqual(report["possible_canon_conflicts"], [])
        self.assertEqual(report["entities"][0]["files_with_mentions"], 0)

    def test_denial_and_unrelated_drink_are_not_conflicts(self):
        report = analyze_story_bible([("chapter-01.md", "Никита не пил алкоголь. Никита выпил кофе.")], BIBLE)
        self.assertEqual(report["possible_canon_conflicts"], [])

    def test_reader_memory_callback_is_tracked_across_files_in_natural_order(self):
        docs = [
            ("02_CHAPTER_02/draft/part-01.md", "Снова появился неизвестный номер."),
            ("02_CHAPTER_01/draft/part-01.md", "На экране был неизвестный номер.")
        ]
        report = analyze_story_bible(docs, BIBLE)
        self.assertEqual(report["chronological_order"][0], "02_CHAPTER_01/draft/part-01.md")
        self.assertEqual(len(report["reader_memory_callback_candidates"]), 1)
        self.assertEqual(report["reader_memory_callback_candidates"][0]["returned_at"]["path"], docs[0][0])

    def test_unresolved_thread_is_not_auto_resolved(self):
        report = analyze_story_bible([("chapter-01.md", "На экране был неизвестный номер.")], BIBLE)
        self.assertEqual(report["plot_threads"][0]["status_in_registry"], "unresolved")
        self.assertEqual(report["plot_threads"][0]["resolution_status"], "not_configured")

    def test_markdown_renderer_mentions_limitations(self):
        report = analyze_story_bible([], BIBLE)
        rendered = render_story_intelligence(report)
        self.assertIn("Кандидатов на противоречие", rendered)
        self.assertIn("не доказывает", rendered)

    def test_missing_registry_loads_safe_empty_defaults(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = load_story_bible(Path(tmp) / "missing.json")
            self.assertEqual(report["entities"], [])
            self.assertEqual(report["reader_memory"], [])


if __name__ == "__main__":
    unittest.main()
