import tempfile
import unittest
from pathlib import Path

from mercury_t.scene_blueprint import analyze_registry, validate_scene


def valid_scene(root: Path) -> dict:
    draft = root / "manuscript/chapters/01" / "draft"
    draft.mkdir(parents=True)
    (draft / "scene.md").write_text("Тест.", encoding="utf-8")
    return {
        "id": "scene-1", "source": "manuscript/chapters/01/draft/scene.md",
        "status": "editorial_hypothesis", "title": "Тестовая сцена",
        "dramatic": {key: "Заполнено" for key in ("purpose", "pov", "desire", "resistance", "change", "exit_impulse")},
        "presence": {key: "Заполнено" for key in ("spatial_anchor", "sensory_anchor", "action", "local_texture")},
        "reader": {key: "Заполнено" for key in ("question_or_expectation", "emotional_trajectory", "reason_to_continue")},
        "composition": {"burroughs": 30, "welsh": 30, "burgess": 15, "pelevin": 20, "other": 5,
                        "planned_realization_percent": 60, "other_note": "Самостоятельная основа."},
    }


class SceneBlueprintTests(unittest.TestCase):
    def test_valid_scene_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(validate_scene(valid_scene(root), root), [])

    def test_chapter_iv_draft_source_is_allowed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            draft = root / "manuscript/chapters/04" / "draft"
            draft.mkdir(parents=True)
            (draft / "chapter-04-full-draft-v0.4.md").write_text("Тест.", encoding="utf-8")
            scene = valid_scene(root)
            scene["source"] = "manuscript/chapters/04/draft/chapter-04-full-draft-v0.4.md"
            self.assertEqual(validate_scene(scene, root), [])

    def test_composition_must_total_100(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            scene = valid_scene(root)
            scene["composition"]["other"] = 4
            self.assertIn("composition_total", {x["code"] for x in validate_scene(scene, root)})

    def test_nonzero_author_share_must_respect_range(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            scene = valid_scene(root)
            scene["composition"]["burgess"] = 8
            self.assertIn("author_range", {x["code"] for x in validate_scene(scene, root)})

    def test_realization_must_be_50_to_70(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            scene = valid_scene(root)
            scene["composition"]["planned_realization_percent"] = 75
            self.assertIn("realization_range", {x["code"] for x in validate_scene(scene, root)})

    def test_clean_path_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            scene = valid_scene(root)
            scene["source"] = "manuscript/chapters/01/clean/part-01.md"
            self.assertIn("unsafe_source", {x["code"] for x in validate_scene(scene, root)})

    def test_duplicate_ids_are_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            scene = valid_scene(root)
            result = analyze_registry({"schema_version": "1.0", "scenes": [scene, scene]}, root)
            self.assertEqual(result["issue_count"], 1)
            self.assertEqual(result["status"], "REVIEW_REQUIRED")


if __name__ == "__main__":
    unittest.main()
