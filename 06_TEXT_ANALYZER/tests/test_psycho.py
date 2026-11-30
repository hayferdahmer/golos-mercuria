import json
import tempfile
import unittest
from pathlib import Path

from mercury_t.psycho_rules import analyze_engagement, load_psycho_rules


RULES = {
    "curiosity_terms": ["почему", "не помнил"],
    "scene_cues": {
        "goal": ["хотел", "решил"],
        "obstacle": ["но", "мешал"],
        "choice": ["выбрал", "отказался"],
        "change": ["теперь", "после этого"]
    },
    "stakes_terms": ["риск", "потерял"],
    "emotion_groups": {
        "fear": ["страх", "боялся"],
        "tenderness": ["любил", "тепло"]
    },
    "motifs": ["ключ"],
    "ending_hook_terms": ["дверь открылась"]
}


class PsychoAnalyzerTests(unittest.TestCase):
    def test_detects_multiple_engagement_signals(self):
        text = (
            "Он хотел уйти, но страх мешал. Потом он выбрал остаться. "
            "Теперь риск стал реальным. Почему ключ лежал на столе? "
            "Он любил этот дом, хотя боялся его. Ключ был холодным. "
            "В конце дверь открылась."
        )
        result = analyze_engagement("sample.md", text, RULES)
        self.assertEqual(result["metrics"]["words"] > 0, True)
        self.assertGreaterEqual(len(result["axes"]), 6)
        self.assertTrue(any("Любопытство" in axis["name"] for axis in result["axes"]))
        self.assertTrue(any(f["kind"] == "Финальный импульс сцены" for f in result["findings"]))

    def test_does_not_claim_psychological_effect(self):
        result = analyze_engagement("sample.md", "Обычный короткий текст.", RULES)
        self.assertNotIn("psychological_impact_score", result)
        self.assertNotIn("addiction_score", result)
        self.assertEqual(len(result["axes"]), 6)

    def test_rules_loader(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "rules.json"
            path.write_text(json.dumps({"motifs": ["луна"]}), encoding="utf-8")
            self.assertEqual(load_psycho_rules(path)["motifs"], ["луна"])


if __name__ == "__main__":
    unittest.main()
