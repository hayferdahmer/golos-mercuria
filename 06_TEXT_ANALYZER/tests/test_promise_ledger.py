import unittest
from mercury_t.promise_ledger import analyze_promise_ledger
class PromiseLedgerTests(unittest.TestCase):
    def test_seed_and_callback_are_detected_without_closing(self):
        registry={"promises":[{"id":"P-001","title":"Запись","status":"open","seed_patterns":["странная запись"],"callback_patterns":["та же запись"]}]}
        docs=[("02_CHAPTER_01/draft.md","Он увидел странную запись."),("02_CHAPTER_02/draft.md","Позже появилась та же запись.")]
        item=analyze_promise_ledger(docs,registry)["promises"][0]
        self.assertEqual(item["first_detected_appearance"]["path"],docs[0][0])
        self.assertEqual(item["callback_count_after_first_appearance"],1)
        self.assertEqual(item["status"],"open")
        self.assertTrue(item["author_status_is_preserved"])
    def test_unregistered_question_does_not_create_promise(self):
        result=analyze_promise_ledger([("chapter-01.md","Кто это был?")],{"promises":[]})
        self.assertEqual(result["status"],"NO_REGISTERED_PROMISES")
        self.assertEqual(result["registered_promises"],0)
    def test_markdown_notes_and_code_are_masked(self):
        registry={"promises":[{"id":"P-002","seed_patterns":["тайная дверь"],"callback_patterns":["тайная дверь"],"status":"open"}]}
        text=chr(96)*3+"text\nтайная дверь\n"+chr(96)*3+"\n\n## Заметки\nтайная дверь"
        result=analyze_promise_ledger([("chapter-01.md",text)],registry)
        self.assertIsNone(result["promises"][0]["first_detected_appearance"])
if __name__=="__main__": unittest.main()
