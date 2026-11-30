import unittest
from mercury_t.reader_feedback import summarize_reader_feedback
class ReaderFeedbackTests(unittest.TestCase):
    def test_aggregates_consented_feedback_and_joins_signals(self):
        records=[
            {"scene_key":"chapter-1.md#1","consent_for_aggregate":True,"wanted_to_continue":True,"engagement_1_to_5":4,"reread_interest":"yes","remembered_questions":["Кто звонил?"]},
            {"scene_key":"chapter-1.md#1","consent_for_aggregate":True,"wanted_to_continue":False,"engagement_1_to_5":2,"reread_interest":"unsure","stop_point":"после разговора"},
            {"scene_key":"chapter-1.md#1","consent_for_aggregate":False,"wanted_to_continue":True,"engagement_1_to_5":5}]
        reports=[{"path":"chapter-1.md","scenes":[{"id":1,"findings":[{"kind":"stakes","confidence":"средняя"}]}]}]
        item=summarize_reader_feedback(records,reports)["scenes"][0]
        self.assertEqual(item["responses"],2)
        self.assertEqual(item["mean_engagement_1_to_5"],3.0)
        self.assertEqual(item["automatic_signal_kinds"],["stakes"])
    def test_empty_data_is_neutral(self):
        self.assertEqual(summarize_reader_feedback([])["status"],"NO_DATA")
if __name__=="__main__": unittest.main()
