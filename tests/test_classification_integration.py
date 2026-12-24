import unittest

from models.transcript import (
    create_empty_transcript,
    create_transcript_course
)

from services.transcript_classification_service import (
    build_transcript_rule_results,
    classify_transcript_courses,
    confirm_course_classification
)


class TestClassificationIntegration(unittest.TestCase):

    def setUp(self):

        self.student = {
            "student_id": "S000001",
            "student_code": "TEST001",
            "major": "自动化"
        }

    def make_transcript(self, course_names):

        transcript = create_empty_transcript(
            self.student
        )

        transcript["courses"] = [
            create_transcript_course(
                course_no=index,
                course_name=name,
                grade=90
            )
            for index, name in enumerate(
                course_names,
                start=1
            )
        ]

        transcript["course_count"] = len(
            transcript["courses"]
        )

        return transcript

    def test_batch_rule_results(self):

        transcript = self.make_transcript([
            "毕业设计",
            "金工实习",
            "大学物理实验"
        ])

        results = build_transcript_rule_results(
            transcript
        )

        self.assertEqual(len(results), 3)

        self.assertEqual(
            results[1]["status"],
            "rule_matched"
        )

    def test_graduation_project(self):

        transcript = self.make_transcript([
            "毕业设计"
        ])

        result = classify_transcript_courses(
            transcript,
            []
        )

        classification = result["courses"][0][
            "classification"
        ]

        self.assertEqual(
            classification["course_category"]["primary"],
            "Graduation Project"
        )

        self.assertEqual(
            classification["classification_method"],
            "rule"
        )

    def test_course_design(self):

        transcript = self.make_transcript([
            "自动控制原理课程设计"
        ])

        result = classify_transcript_courses(
            transcript,
            []
        )

        self.assertEqual(
            result["courses"][0]["classification"][
                "course_category"
            ]["secondary"],
            "Course Design"
        )

    def test_internship(self):

        transcript = self.make_transcript([
            "金工实习"
        ])

        result = classify_transcript_courses(
            transcript,
            []
        )

        self.assertEqual(
            result["courses"][0]["classification"][
                "course_category"
            ]["secondary"],
            "Internship and Practice"
        )

    def test_laboratory_course(self):

        transcript = self.make_transcript([
            "大学物理实验"
        ])

        result = classify_transcript_courses(
            transcript,
            []
        )

        self.assertEqual(
            result["courses"][0]["classification"][
                "course_category"
            ]["secondary"],
            "Laboratory Course"
        )

    def test_general_elective(self):

        transcript = self.make_transcript([
            "公共选修课"
        ])

        result = classify_transcript_courses(
            transcript,
            []
        )

        self.assertEqual(
            result["courses"][0]["classification"][
                "course_category"
            ]["primary"],
            "General Elective"
        )

    def test_disabled_rule(self):

        transcript = self.make_transcript([
            "专业英语"
        ])

        result = classify_transcript_courses(
            transcript,
            []
        )

        self.assertEqual(
            result["courses"][0]["classification"][
                "status"
            ],
            "review_required"
        )

    def test_unknown_course(self):

        transcript = self.make_transcript([
            "未知测试课程"
        ])

        result = classify_transcript_courses(
            transcript,
            []
        )

        self.assertEqual(
            result["courses"][0]["classification"][
                "status"
            ],
            "review_required"
        )

    def test_manual_classification_preserved(self):

        transcript = self.make_transcript([
            "专业综合实验"
        ])

        manual = confirm_course_classification(
            transcript=transcript,
            course_no=1,
            primary="Practical Course",
            secondary="Course Design"
        )

        result = classify_transcript_courses(
            manual,
            [],
            force_reclassify=True
        )

        self.assertEqual(
            result["courses"][0]["classification"][
                "classification_method"
            ],
            "manual"
        )

        self.assertEqual(
            result["courses"][0]["classification"][
                "course_category"
            ]["secondary"],
            "Course Design"
        )

    def test_rule_priority(self):

        transcript = self.make_transcript([
            "自动控制原理课程设计实训"
        ])

        result = classify_transcript_courses(
            transcript,
            []
        )

        self.assertEqual(
            result["courses"][0]["classification"][
                "course_category"
            ]["secondary"],
            "Course Design"
        )

    def test_empty_transcript(self):

        transcript = self.make_transcript([])

        result = classify_transcript_courses(
            transcript,
            []
        )

        self.assertEqual(result["course_count"], 0)


if __name__ == "__main__":

    unittest.main()