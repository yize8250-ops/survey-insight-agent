import unittest

from src.survey_agent import analyze_rows


class SurveyAgentTest(unittest.TestCase):
    def test_detects_core_question_types(self):
        rows = [
            {"评分": "5", "选项": "A", "多选": "图表;报告", "意见": "希望报告更具体"},
            {"评分": "4", "选项": "A", "多选": "报告;总结", "意见": "界面清楚"},
            {"评分": "3", "选项": "B", "多选": "图表", "意见": "希望速度更快"},
        ]
        result = analyze_rows(rows)
        kinds = {item["name"]: item["kind"] for item in result["questions"]}
        self.assertEqual(kinds["评分"], "rating")
        self.assertEqual(kinds["选项"], "single_choice")
        self.assertEqual(kinds["多选"], "multiple_choice")
        self.assertEqual(kinds["意见"], "text")
        self.assertIn("本次共回收 3 份问卷", result["overview"])


if __name__ == "__main__":
    unittest.main()
