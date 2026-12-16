import unittest
from pathlib import Path
from mercury_t.mercury_r import analyze, calculate_score, load_config, sha256_text
from mercury_t.mercury_r_knowledge import load_library, search_sources

ROOT = Path(__file__).resolve().parents[1]
CONFIG = load_config(ROOT / "config" / "mercury_r_rubric.json")

class MercuryRTests(unittest.TestCase):
    def test_scanner_never_invents_a_score(self):
        report = analyze("sample.md", "Она произнесла слово секс, но это было лишь упоминание.", CONFIG)
        self.assertEqual(report["status"], "HUMAN_REVIEW_REQUIRED")
        self.assertIsNone(report["score"])
        self.assertGreaterEqual(len(report["evidence_candidates"]), 1)

    def test_markdown_notes_and_code_are_not_evidence(self):
        text = "# Глава\n\nОбычный текст.\n\n## Заметки\n\nсекс и наркотики\n\n```text\nнасилие\n```"
        report = analyze("sample.md", text, CONFIG)
        self.assertEqual(report["evidence_candidates"], [])

    def test_weighted_formula_matches_author_approved_example(self):
        scores = {
            "sexuality_intimacy": {"rating": 3},
            "psychoactive_states": {"rating": 2},
            "violence_coercion": {"rating": 1},
            "embodiment_physiology": {"rating": 3},
            "adult_emotional_intensity": {"rating": 4},
        }
        self.assertEqual(calculate_score(scores, CONFIG["weights"])["score_percent"], 55)

    def test_human_adjudication_is_source_bound_and_thresholded(self):
        text = "Она хотела близости, но боялась признаться ему. Их поцелуй изменил отношения. Позже ревность разрушила доверие."
        report = analyze("sample.md", text, CONFIG)
        ids = [x["id"] for x in report["evidence_candidates"]]
        adjudication = {
            "schema_version": "mercury-r-adjudication/1.0",
            "source_sha256": sha256_text(text),
            "layer": "external",
            "dimension_scores": {
                "sexuality_intimacy": {"rating": 3, "rationale": "Развёрнутая сцена близости влияет на выбор и отношения.", "evidence_ids": ids[:1]},
                "psychoactive_states": {"rating": 0, "rationale": "В тексте нет употребления или изменённого состояния.", "evidence_ids": []},
                "violence_coercion": {"rating": 0, "rationale": "В тексте нет насилия, угроз или принуждения.", "evidence_ids": []},
                "embodiment_physiology": {"rating": 1, "rationale": "Есть лишь краткое телесное указание без развития.", "evidence_ids": []},
                "adult_emotional_intensity": {"rating": 3, "rationale": "Страх и желание формируют внутренний конфликт персонажа.", "evidence_ids": ids[-1:]},
            },
        }
        result = analyze("sample.md", text, CONFIG, adjudication)
        self.assertEqual(result["status"], "HUMAN_ADJUDICATED")
        self.assertIn(result["threshold"]["status"], {"PASS", "BELOW_THRESHOLD"})

    def test_changed_source_rejects_stale_adjudication(self):
        text = "Она хотела близости."
        adjudication = {"schema_version": "mercury-r-adjudication/1.0", "source_sha256": "0"*64,
                        "layer": "external", "dimension_scores": {}}
        with self.assertRaises(ValueError):
            analyze("sample.md", text, CONFIG, adjudication)


    def test_manual_evidence_supports_semantic_passage_missed_by_lexicon(self):
        text = "Он не смог произнести ни слова, когда она ушла навсегда."
        adjudication = {
            "schema_version": "mercury-r-adjudication/1.0",
            "source_sha256": sha256_text(text),
            "layer": "external",
            "manual_evidence": [{"dimension": "adult_emotional_intensity", "line": 1, "excerpt": "когда она ушла навсегда"}],
            "dimension_scores": {
                "sexuality_intimacy": {"rating": 0, "rationale": "В этой сцене нет сексуальности или интимной близости.", "evidence_ids": []},
                "psychoactive_states": {"rating": 0, "rationale": "В этой сцене нет веществ или изменённого состояния.", "evidence_ids": []},
                "violence_coercion": {"rating": 0, "rationale": "В этой сцене нет насилия, угроз или принуждения.", "evidence_ids": []},
                "embodiment_physiology": {"rating": 1, "rationale": "Телесная реакция не развёрнута и остаётся краткой.", "evidence_ids": []},
                "adult_emotional_intensity": {"rating": 3, "rationale": "Уход близкого человека вызывает выраженную утрату и меняет состояние героя.", "evidence_ids": ["M0001"]}
            }
        }
        result = analyze("sample.md", text, CONFIG, adjudication)
        self.assertEqual(result["status"], "HUMAN_ADJUDICATED")
        self.assertEqual(result["evidence_candidates"][-1]["id"], "M0001")

    def test_manual_evidence_rejects_wrong_line(self):
        text = "Первая строка.\\nВторая строка."
        adjudication = {
            "schema_version": "mercury-r-adjudication/1.0",
            "source_sha256": sha256_text(text),
            "layer": "external",
            "manual_evidence": [{"dimension": "adult_emotional_intensity", "line": 1, "excerpt": "Вторая строка"}],
            "dimension_scores": {}
        }
        with self.assertRaises(ValueError):
            analyze("sample.md", text, CONFIG, adjudication)


    def test_curated_source_library_is_searchable_and_dimension_scoped(self):
        library = load_library(ROOT / "knowledge" / "mercury_r" / "sources.json")
        results = search_sources(library, "position bias")
        self.assertTrue(any("position bias" in item["role"].casefold() for item in results))
        self.assertTrue(search_sources(library, dimension="adult_emotional_intensity"))

if __name__ == "__main__":
    unittest.main()
