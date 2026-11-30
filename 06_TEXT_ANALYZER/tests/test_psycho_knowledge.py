import unittest
from pathlib import Path

from mercury_t.psycho_knowledge import enrich_report_with_knowledge, load_knowledge_bundle, recommendations_for_finding

KNOWLEDGE_DIR = Path(__file__).resolve().parents[1] / "knowledge" / "psycho_lab"


class PsychoKnowledgeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bundle = load_knowledge_bundle(KNOWLEDGE_DIR)

    def test_loads_complete_curated_library(self):
        self.assertGreaterEqual(len(self.bundle["mechanism_index"]), 9)
        self.assertGreaterEqual(len(self.bundle["technique_index"]), 5)
        self.assertGreaterEqual(len(self.bundle["reference_index"]), 5)
        self.assertGreaterEqual(len(self.bundle["nlp"]["concepts"]), 5)

    def test_stakes_signal_gets_suspense_reference_and_questions(self):
        result = recommendations_for_finding({"kind": "stakes"}, self.bundle)
        self.assertEqual(result[0]["mechanism_id"], "suspense")
        self.assertTrue(result[0]["editor_questions"])
        self.assertTrue(result[0]["references"])

    def test_unknown_finding_does_not_get_speculative_recommendations(self):
        self.assertEqual(recommendations_for_finding({"kind": "unknown"}, self.bundle), [])

    def test_enrichment_adds_guidance_without_changing_scene_text(self):
        report = {"scenes": [{"title": "Сцена", "findings": [
            {"kind": "open_loops", "evidence": "Почему пропал документ?"}
        ]}]}
        original = report["scenes"][0]["findings"][0]["evidence"]
        enriched = enrich_report_with_knowledge(report, self.bundle)
        self.assertEqual(enriched["scenes"][0]["findings"][0]["evidence"], original)
        self.assertTrue(enriched["scenes"][0]["findings"][0]["knowledge"])
        self.assertEqual(enriched["knowledge_base"]["name"], "Mercury Psycho Lab")

    def test_nlp_concepts_are_explicitly_evidence_labeled(self):
        for concept in self.bundle["nlp"]["concepts"]:
            self.assertIn(concept["evidence_level"], {"A", "B", "C", "D", "E"})
            self.assertTrue(concept.get("critical_note"))


if __name__ == "__main__":
    unittest.main()
