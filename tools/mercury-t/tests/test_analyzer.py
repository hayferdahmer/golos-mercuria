import tempfile
import unittest
from pathlib import Path

from mercury_t.rules import analyze_corpus, analyze_text
from mercury_t.text_utils import discover_drafts, extract_paragraphs, prose_view, split_sentences

RULES = {
    "phrases": [{"phrase": "тишина звенела"}],
    "stop_words": ["который", "никита"],
    "thresholds": {"paragraph_opening_min": 2, "sentence_opening_min": 3, "local_repeat_min": 3, "local_window_words": 50}
}


class MercuryTTests(unittest.TestCase):
    def test_phrase_watchlist_is_located_and_non_blocking(self):
        report = analyze_text("sample.md", "До этого.\n\nТишина звенела в комнате.", RULES)
        finding = next(item for item in report["findings"] if item["category"] == "phrase_watchlist")
        self.assertEqual(finding["line"], 3)
        self.assertEqual(finding["severity"], "REVIEW")
        self.assertIn("не ошибка", finding["message"])

    def test_markdown_code_headings_and_notes_are_not_counted_as_prose(self):
        fence = chr(96) * 3
        source = "# Заголовок\n\nОдин обычный абзац.\n\n" + fence + "python\nprint('слово')\n" + fence + "\n\n## Заметки\n\nЭто служебная заметка."
        report = analyze_text("sample.md", source, RULES)
        self.assertEqual(report["metrics"]["words"], 3)
        self.assertNotIn("служебная", " ".join(item["evidence"] for item in report["findings"]))

    def test_yaml_frontmatter_is_not_treated_as_a_scene_or_prose(self):
        source = "---\ntitle: Secret metadata\n---\n# Глава\n\nХудожественный текст начинается здесь."
        report = analyze_text("sample.md", source, RULES)
        self.assertEqual(report["metrics"]["words"], 4)

    def test_abbreviations_do_not_create_false_sentence_boundaries(self):
        view = prose_view("Он приехал в г. Москву. Затем ушёл.")
        sentences = split_sentences(view, extract_paragraphs(view))
        self.assertEqual(len(sentences), 2)
        self.assertIn("г.", sentences[0].text)

    def test_common_indefinite_pronoun_refrain_is_not_flagged(self):
        rules = dict(RULES)
        rules["stop_words"] = list(RULES["stop_words"]) + ["кто-то"]
        report = analyze_text("sample.md", "Кто-то пришёл. Кто-то ушёл. Кто-то вернулся.", rules)
        self.assertFalse(any(item["category"] == "local_word_repetition" for item in report["findings"]))

    def test_initials_and_decimal_points_do_not_split_sentences(self):
        view = prose_view("Профессор А. С. Петров приехал в 3.14. Потом ушёл.")
        sentences = split_sentences(view, extract_paragraphs(view))
        self.assertEqual(len(sentences), 2)
        self.assertIn("А. С. Петров", sentences[0].text)

    def test_adjacent_duplicate_sentence_is_flagged(self):
        report = analyze_text("sample.md", "Он открыл дверь. Он открыл дверь.", RULES)
        self.assertTrue(any(item["category"] == "adjacent_duplicate_sentence" for item in report["findings"]))

    def test_corpus_finds_exact_sentence_repeated_across_files(self):
        documents = [
            ("one.md", "Это очень важное предложение повторяется в обоих файлах."),
            ("two.md", "Это очень важное предложение повторяется в обоих файлах.")
        ]
        report = analyze_corpus(documents, RULES)
        self.assertEqual(len(report["cross_file_repeated_sentences"]), 1)

    def test_no_fake_humanity_or_uniqueness_score(self):
        report = analyze_text("sample.md", "Обычный текст.", RULES)
        self.assertNotIn("humanity_score", report)
        self.assertNotIn("uniqueness_score", report)

    def test_discover_drafts_excludes_readmes_and_sorts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "manuscript/chapters/02" / "draft").mkdir(parents=True)
            (root / "manuscript/chapters/01" / "draft").mkdir(parents=True)
            (root / "manuscript/chapters/01" / "draft" / "README.md").write_text("readme")
            (root / "manuscript/chapters/01" / "draft" / "part-02.md").write_text("a")
            (root / "manuscript/chapters/02" / "draft" / "part-01.md").write_text("b")
            found = discover_drafts(tmp)
            self.assertEqual([Path(item).name for item in found], ["part-02.md", "part-01.md"])


if __name__ == "__main__":
    unittest.main()
