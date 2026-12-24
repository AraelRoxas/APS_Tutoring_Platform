import unittest

from models.transcript import (
    create_empty_transcript,
    create_transcript_course
)

from services.transcript_classification_service import (
    classify_transcript_courses,
    confirm_course_classification,
    reset_course_classification,
    get_classification_summary
)


class TestTranscriptClassification(unittest.TestCase):

    def setUp(self):

        self.student = {
            "student_id": "S000001",
            "student_code": "TEST001",
            "major": "自动化"
        }

        self.knowledge_base_courses = [
            {
                "course_id": "C000001",
                "course_name": "模式识别",
                "course_tags": [
                    "人工智能",
                    "自动化"
                ],
                "course_category": {
                    "primary": "Major Course",
                    "secondary": "Core Course"
                },
                "major_categories": {
                    "人工智能": {
                        "primary": "Major Course",
                        "secondary": "Core Course"
                    },
                    "自动化": {
                        "primary": "Major Course",
                        "secondary": "Advanced Course"
                    }
                }
            }
        ]

        self.transcript = create_empty_transcript(
            self.student
        )

        course = create_transcript_course(
            course_no=1,
            course_name="模式识别",
            grade=90
        )

        course["course_id"] = "C000001"

        course["matching"] = {
            "status": "matched",
            "method": "canonical"
        }

        self.transcript["courses"] = [course]

        self.transcript["course_count"] = 1

    def test_major_context_classification(self):

        result = classify_transcript_courses(
            self.transcript,
            self.knowledge_base_courses
        )

        classification = result["courses"][0][
            "classification"
        ]

        self.assertEqual(
            classification["status"],
            "classified"
        )

        self.assertEqual(
            classification["classification_method"],
            "major_context"
        )

        self.assertEqual(
            classification["course_category"]["secondary"],
            "Advanced Course"
        )

    def test_different_student_major(self):

        self.transcript["major"] = "人工智能"

        result = classify_transcript_courses(
            self.transcript,
            self.knowledge_base_courses
        )

        self.assertEqual(
            result["courses"][0]["classification"][
                "course_category"
            ]["secondary"],
            "Core Course"
        )

    def test_unknown_major_requires_review(self):

        self.transcript["major"] = "未知专业"

        result = classify_transcript_courses(
            self.transcript,
            self.knowledge_base_courses
        )

        self.assertEqual(
            result["courses"][0]["classification"]["status"],
            "review_required"
        )

    def test_manual_classification(self):

        result = confirm_course_classification(
            self.transcript,
            1,
            "Major-related Course"
        )

        self.assertEqual(
            result["courses"][0]["classification"][
                "classification_method"
            ],
            "manual"
        )

    def test_manual_classification_preserved(self):

        manual = confirm_course_classification(
            self.transcript,
            1,
            "Major-related Course"
        )

        result = classify_transcript_courses(
            manual,
            self.knowledge_base_courses,
            force_reclassify=True
        )

        self.assertEqual(
            result["courses"][0]["classification"][
                "classification_method"
            ],
            "manual"
        )

    def test_reset_classification(self):

        classified = classify_transcript_courses(
            self.transcript,
            self.knowledge_base_courses
        )

        result = reset_course_classification(
            classified,
            1
        )

        self.assertEqual(
            result["courses"][0]["classification"]["status"],
            "pending"
        )

    def test_unmatched_course(self):

        course = self.transcript["courses"][0]

        course["course_id"] = None

        course["matching"] = {
            "status": "unmatched",
            "method": None
        }

        result = classify_transcript_courses(
            self.transcript,
            self.knowledge_base_courses
        )

        self.assertEqual(
            result["courses"][0]["classification"]["status"],
            "review_required"
        )

    def test_classification_summary(self):

        result = classify_transcript_courses(
            self.transcript,
            self.knowledge_base_courses
        )

        summary = get_classification_summary(result)

        self.assertEqual(summary["classified"], 1)

        self.assertEqual(
            summary["classification_progress"],
            1.0
        )

    def test_original_transcript_unchanged(self):

        classify_transcript_courses(
            self.transcript,
            self.knowledge_base_courses
        )

        self.assertEqual(
            self.transcript["courses"][0][
                "classification"
            ]["status"],
            "pending"
        )


if __name__ == "__main__":

    unittest.main()