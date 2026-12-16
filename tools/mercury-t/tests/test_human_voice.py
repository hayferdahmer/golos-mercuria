import unittest

from mercury_t.human_voice import analyze_text, visible_markdown, discover_manuscripts


class HumanVoiceTests(unittest.TestCase):
    def test_discovery_adds_only_latest_full_chapter_iv_draft(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            old = root / "manuscript/chapters/03" / "draft"
            clean = root / "manuscript/chapters/03" / "clean"
            iv = root / "manuscript/chapters/04" / "draft"
            old.mkdir(parents=True)
            clean.mkdir(parents=True)
            iv.mkdir(parents=True)
            (old / "scene-v1.md").write_text("Глава III.", encoding="utf-8")
            (clean / "chapter-03-final.md").write_text("Чистовик III.", encoding="utf-8")
            (iv / "chapter-04-full-draft-v0.3.md").write_text("Старая IV.", encoding="utf-8")
            (iv / "chapter-04-full-draft-v0.4.md").write_text("Новая IV.", encoding="utf-8")
            (iv / "scene-06-caesia-insert-v3.md").write_text("Отдельная сцена.", encoding="utf-8")
            found = [p.relative_to(root).as_posix() for p in discover_manuscripts(root)]
            self.assertEqual(found, [
                "manuscript/chapters/03/draft/scene-v1.md",
                "manuscript/chapters/03/clean/chapter-03-final.md",
                "manuscript/chapters/04/draft/chapter-04-full-draft-v0.4.md",
            ])

    def test_dialogue_opening_dashes_are_not_narrative_dashes(self):
        text = "— Ты пришёл?\n— Да. Но я не уверен — кажется, опоздал."
        result = analyze_text("sample.md", text)
        self.assertEqual(result["dialogue_lines"], 2)
        self.assertEqual(result["narrative_dashes"], 0)
        self.assertEqual(result["dialogue_inner_dashes"], 1)


    def test_dialogue_only_dash_clusters_are_not_flagged(self):
        text = "— Реплика, — сказал он. — Продолжение.\n— Ещё одна реплика."
        result = analyze_text("sample.md", text)
        self.assertNotIn("DASH_CLUSTER", {x["category"] for x in result["findings"]})

    def test_narrative_dash_is_counted_separately(self):
        result = analyze_text("sample.md", "Он посмотрел на дверь — там никого не было.")
        self.assertEqual(result["narrative_dashes"], 1)

    def test_common_template_patterns_are_flagged_as_review(self):
        text = (
            "Это не просто странность, а важный момент.\n"
            "Важно отметить, что он пришёл.\n"
            "Он видел холод, страх и усталость."
        )
        result = analyze_text("sample.md", text)
        categories = {x["category"] for x in result["findings"]}
        self.assertIn("CONTRAST_TEMPLATE", categories)
        self.assertIn("METADISCOURSE_FILLER", categories)

    def test_markdown_code_is_excluded(self):
        fence = chr(96) * 3
        text = "Он вошёл.\n" + fence + "python\nважно отметить\n— реплика\n" + fence + "\nОн сел."
        cleaned = visible_markdown(text)
        self.assertNotIn("важно отметить", cleaned)
        self.assertNotIn("реплика", cleaned)


    def test_clause_chain_is_not_a_three_item_list(self):
        text = "Он услышал, как в батарее что-то щёлкнуло, и посмотрел на неё."
        result = analyze_text("sample.md", text)
        self.assertNotIn("TRIADIC_LIST", {x["category"] for x in result["findings"]})

    def test_compact_three_item_list_is_reviewed_only_after_repetition(self):
        text = "Холод, страх и усталость. Свет, шум и запах. Пыль, грязь и сырость."
        result = analyze_text("sample.md", text)
        self.assertIn("TRIADIC_LIST", {x["category"] for x in result["findings"]})


    def test_not_but_also_is_not_a_three_item_list(self):
        text = "Не вчерашняя, но и не древняя. Не из радости, но и не из вежливости."
        result = analyze_text("sample.md", text)
        self.assertNotIn("TRIADIC_LIST", {x["category"] for x in result["findings"]})

    def test_report_does_not_assign_humanity_score(self):
        result = analyze_text("sample.md", "Он открыл дверь.")
        self.assertNotIn("humanity_score", result)
        self.assertNotIn("ai_probability", result)


if __name__ == "__main__":
    unittest.main()
