import unittest
from mercury_t.combined_analysis import analyze_scene_combinations
class CombinedAnalysisTests(unittest.TestCase):
    def test_supported_cooccurrence_is_reported(self):
        report={"scenes":[{"id":1,"title":"Сцена","findings":[{"kind":"open_loops","confidence":"средняя"},{"kind":"stakes","confidence":"средняя"},{"kind":"ending_impulse","confidence":"низкая"}]}]}
        result=analyze_scene_combinations(report)
        self.assertEqual(result["scenes"][0]["detected_mechanisms"],["curiosity","consequence"])
        self.assertEqual(len(result["scenes"][0]["interactions"]),1)
    def test_low_confidence_fallbacks_are_ignored(self):
        report={"scenes":[{"id":1,"findings":[{"kind":"open_loops","confidence":"низкая"},{"kind":"stakes","confidence":"низкая"}]}]}
        self.assertEqual(analyze_scene_combinations(report)["scenes_with_combinations"],0)
if __name__=="__main__": unittest.main()
