import tempfile
import unittest
from pathlib import Path

from mercury_t.text_utils import discover_drafts


class DraftDiscoveryTests(unittest.TestCase):
    def test_redirect_stub_is_not_treated_as_manuscript(self):
        with tempfile.TemporaryDirectory() as tmp:
            draft = Path(tmp) / "manuscript/chapters/01" / "draft"
            draft.mkdir(parents=True)
            (draft / "part-01.md").write_text("Полноценный текст рукописи.", encoding="utf-8")
            (draft / "part-02.md").write_text(
                "# ГЛАВА I — прежняя часть 2\n\n"
                "**Статус:** материал объединён в расширенный черновик первой части "
                "и больше не является самостоятельным продолжением.\n\n"
                "Актуальная объединённая редакция находится здесь. "
                "История изменений Git сохраняет предыдущую редакцию.",
                encoding="utf-8",
            )
            found = [Path(path).relative_to(tmp).as_posix() for path in discover_drafts(tmp)]
            self.assertEqual(found, ["manuscript/chapters/01/draft/part-01.md"])

    def test_chapter_iv_uses_only_latest_full_draft_not_scene_fragments(self):
        with tempfile.TemporaryDirectory() as tmp:
            draft = Path(tmp) / "manuscript/chapters/04" / "draft"
            draft.mkdir(parents=True)
            (draft / "chapter-04-full-draft-v0.3.md").write_text("Старая сборка.", encoding="utf-8")
            (draft / "chapter-04-full-draft-v0.4.md").write_text("Новая сборка.", encoding="utf-8")
            (draft / "scene-01-morning-v1.md").write_text("Отдельная сцена.", encoding="utf-8")
            (draft / "scene-06-caesia-insert-v3.md").write_text("Вставка.", encoding="utf-8")
            found = [Path(path).relative_to(tmp).as_posix() for path in discover_drafts(tmp)]
            self.assertEqual(found, ["manuscript/chapters/04/draft/chapter-04-full-draft-v0.4.md"])

    def test_short_real_scene_is_not_filtered_by_length(self):
        with tempfile.TemporaryDirectory() as tmp:
            draft = Path(tmp) / "manuscript/chapters/01" / "draft"
            draft.mkdir(parents=True)
            (draft / "scene.md").write_text("Он вошёл. Сел. Подождал. Потом ушёл.", encoding="utf-8")
            found = [Path(path).relative_to(tmp).as_posix() for path in discover_drafts(tmp)]
            self.assertEqual(found, ["manuscript/chapters/01/draft/scene.md"])


if __name__ == "__main__":
    unittest.main()
