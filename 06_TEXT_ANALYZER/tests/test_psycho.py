import json
import tempfile
import unittest
from pathlib import Path

from mercury_t.psycho_rules import analyze_corpus, analyze_engagement, load_psycho_rules

RULES = {
    "open_loop_terms": ["почему", "не помнил", "не мог объяснить"],
    "scene_cues": {
        "goal": ["хотел", "решил"],
        "obstacle": ["отказался", "мешал"],
        "choice": ["выбрал", "согласился"],
        "change": ["теперь", "после этого"]
    },
    "stakes_terms": ["риск", "угроза", "потерять"],
    "emotion_groups": {"страх": ["страх*", "боялся"], "тепло": ["любил", "тепло"]},
    "motifs": ["ключ", "звонок"],
    "closure_terms": ["ответил", "нашёл", "выяснилось"],
    "ending_turn_terms": ["дверь открылась"],
    "echo_stop_words": ["никита", "человек", "время"]
}


class PsychoTests(unittest.TestCase):
    def test_detects_questions_and_anomalies_without_claiming_effect(self):
        text = "Он не мог объяснить странный звонок. Почему ключ лежал на столе?"
        report = analyze_engagement("chapter.md", text, RULES)
        self.assertEqual(len(report["scenes"][0]["open_loops"]), 2)
        self.assertNotIn("psychological_impact_score", report)
        self.assertNotIn("addiction_score", report)

    def test_everyday_dialogue_questions_are_not_open_loops(self):
        text = "— Никит, ты домой? — С кем? — А чего там опять?"
        report = analyze_engagement("dialogue.md", text, RULES)
        self.assertEqual(report["scenes"][0]["open_loops"], [])

    def test_hyphenated_rhetorical_pochemu_to_is_not_an_open_loop(self):
        text = "Он почему-то вспомнил старую историю."
        report = analyze_engagement("narration.md", text, RULES)
        self.assertEqual(report["scenes"][0]["open_loops"], [])

    def test_notes_section_is_not_analyzed(self):
        text = "# Глава\n\nНикита вошёл в комнату.\n\n## Заметки\n\nПочему он не помнил ключ? Звонок звенел."
        report = analyze_engagement("chapter.md", text, RULES)
        self.assertEqual(report["metrics"]["sections"], 1)
        self.assertEqual(report["scenes"][0]["open_loops"], [])

    def test_motif_recurrence_and_cross_file_callback_are_candidates(self):
        documents = [
            ("chapter-01.md", "# Первая глава\n\nПочему рукопись исчезла? Ключ лежал рядом.\n\nЗвонок повторился."),
            ("chapter-02.md", "# Вторая глава\n\nРукопись снова оказалась на столе. Звонок прозвучал ночью.")
        ]
        report = analyze_corpus(documents, RULES)
        self.assertTrue(any(item["motif"] == "звонок" for item in report["cross_file_echoes"]))
        self.assertTrue(any(item["anchor"] == "рукопись" for item in report["candidate_callbacks"]))

    def test_scene_turn_requires_distributed_markers(self):
        text = "Он хотел уйти. Ему мешал охранник. Он выбрал остаться. Теперь всё изменилось."
        report = analyze_engagement("scene.md", text, RULES)
        finding = next(item for item in report["scenes"][0]["findings"] if item["kind"] == "scene_turn")
        self.assertEqual(finding["confidence"], "средняя")

    def test_prefix_emotion_term_matches_inflections(self):
        report = analyze_engagement("scene.md", "Страх охватил его. Тревога не отпускала.", RULES)
        finding = next(item for item in report["scenes"][0]["findings"] if item["kind"] == "emotional_transition")
        self.assertNotEqual(finding["evidence"], "Словарь эмоциональных маркеров не сработал")

    def test_heading_inside_fenced_code_does_not_split_scene(self):
        fence = chr(96) * 3
        text = "# Глава\n\nТекст до блока.\n\n" + fence + "markdown\n## Поддельная сцена\n" + fence + "\n\nТекст после блока."
        report = analyze_engagement("chapter.md", text, RULES)
        self.assertEqual(report["metrics"]["sections"], 1)

    def test_yaml_frontmatter_is_not_a_psycho_scene(self):
        text = "---\ntitle: metadata\n---\n# Глава\n\nХудожественный текст."
        report = analyze_engagement("chapter.md", text, RULES)
        self.assertEqual(report["metrics"]["sections"], 1)
        self.assertEqual(report["scenes"][0]["title"], "Глава")

    def test_rules_loader_and_missing_file_defaults(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "rules.json"
            path.write_text(json.dumps({"motifs": ["луна"]}), encoding="utf-8")
            self.assertEqual(load_psycho_rules(path)["motifs"], ["луна"])
            self.assertIn("open_loop_terms", load_psycho_rules(Path(tmp) / "missing.json"))



    def test_multiple_markdown_sections_in_one_file_support_later_callbacks(self):
        text = (
            "# Первая сцена\\n\\nПочему рукопись исчезла? Ключ лежал рядом."
            "\\n\\n# Вторая сцена\\n\\nРукопись снова оказалась на столе."
        )
        report = analyze_engagement("merged-chapter.md", text, RULES)
        self.assertEqual(report["metrics"]["sections"], 2)
        self.assertTrue(any(
            item["anchor"] == "рукопись"
            for item in report["candidate_callbacks"]
        ))

if __name__ == "__main__":
    unittest.main()
