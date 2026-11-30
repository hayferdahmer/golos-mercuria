import unittest
from mercury_t.rules import analyze_text

RULES = {"phrases":[{"phrase":"тишина звенела"}],"stop_words":[],"thresholds":{"paragraph_start_min":3}}

class AnalyzerTests(unittest.TestCase):
    def test_phrase_watchlist_is_warning_not_error(self):
        report = analyze_text("sample.md", "Тишина звенела. Он сел.", RULES)
        self.assertEqual(report["findings"][0]["category"], "phrase_watchlist")
        self.assertEqual(report["findings"][0]["severity"], "LOW")

    def test_metrics_and_dialogue(self):
        report = analyze_text("sample.md", "— Привет.\n\nОн вошёл в комнату.", RULES)
        self.assertEqual(report["metrics"]["words"], 5)
        self.assertEqual(report["metrics"]["dialogue_lines"], 1)

    def test_no_fake_humanity_score(self):
        report = analyze_text("sample.md", "Обычный текст.", RULES)
        self.assertNotIn("humanity_score", report)
        self.assertNotIn("uniqueness_score", report)

if __name__ == "__main__":
    unittest.main()
