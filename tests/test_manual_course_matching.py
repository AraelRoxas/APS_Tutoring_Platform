import unittest

from models.transcript import (
    create_empty_transcript,
    create_transcript_course
)

from services.transcript_matching_service import (
    match_transcript_courses,
    get_matching_summary,
    confirm_course_match,
    remove_course_match,
    get_manual_matching_courses,
    search_knowledge_base_courses,
    resolve_course_match
)


class TestManualCourseMatching(unittest.TestCase):

    def setUp(self):

        self.student = {
            "student_id": "S000001",
            "student_code": "TEST001",
            "major": "自动化"
        }

        self.knowledge_base_courses = [
            {
                "course_id": "C000001",
                "course_name": "自动控制原理",
                "course_name_en": "Automatic Control",
                "aliases": ["自控原理"],
                "verified_aliases": [],
                "data_status": "completed"
            },
            {
                "course_id": "C000002",
                "course_name": "现代控制理论",
                "course_name_en": "Modern Control Theory",
                "aliases": [],
                "verified_aliases": [],
                "data_status": "pending"
            }
        ]

        self.transcript = create_empty_transcript(
            self.student
        )

        self.transcript["courses"] = [
            create_transcript_course(
                course_no=1,
                course_name="控制系统",
                grade=90
            )
        ]

        self.transcript["course_count"] = 1

    def test_confirm_match(self):

        result = confirm_course_match(
            self.transcript,
            1,
            "C000001",
            self.knowledge_base_courses
        )

        course = result["courses"][0]

        self.assertEqual(
            course["course_id"],
            "C000001"
        )

        self.assertEqual(
            course["matching"]["method"],
            "manual"
        )

        self.assertEqual(
            course["course_name"],
            "控制系统"
        )

    def test_invalid_course_id(self):

        with self.assertRaises(ValueError):

            confirm_course_match(
                self.transcript,
                1,
                "C999999",
                self.knowledge_base_courses
            )

    def test_pending_course_can_be_matched(self):

        result = confirm_course_match(
            self.transcript,
            1,
            "C000002",
            self.knowledge_base_courses
        )

        self.assertEqual(
            result["courses"][0]["matching"]["status"],
            "matched"
        )

    def test_remove_match(self):

        matched = confirm_course_match(
            self.transcript,
            1,
            "C000001",
            self.knowledge_base_courses
        )

        result = remove_course_match(
            matched,
            1
        )

        course = result["courses"][0]

        self.assertIsNone(course["course_id"])

        self.assertEqual(
            course["matching"]["status"],
            "pending"
        )

    def test_rematch_resets_classification(self):

        matched = confirm_course_match(
            self.transcript,
            1,
            "C000001",
            self.knowledge_base_courses
        )

        matched["courses"][0]["classification"] = {
            "course_category": {
                "primary": "Major Course",
                "secondary": "Core Course"
            },
            "classification_method": "manual",
            "status": "classified"
        }

        result = confirm_course_match(
            matched,
            1,
            "C000002",
            self.knowledge_base_courses
        )

        self.assertEqual(
            result["courses"][0]["classification"]["status"],
            "pending"
        )

    def test_search_course(self):

        results = search_knowledge_base_courses(
            "自动控制",
            self.knowledge_base_courses
        )

        self.assertEqual(
            results[0]["course_id"],
            "C000001"
        )

    def test_search_alias(self):

        results = search_knowledge_base_courses(
            "自控原理",
            self.knowledge_base_courses
        )

        self.assertEqual(
            results[0]["course_id"],
            "C000001"
        )

    def test_manual_matching_courses(self):

        result = get_manual_matching_courses(
            self.transcript,
            self.knowledge_base_courses
        )

        self.assertEqual(len(result), 1)

    def test_original_transcript_unchanged(self):

        confirm_course_match(
            self.transcript,
            1,
            "C000001",
            self.knowledge_base_courses
        )

        self.assertIsNone(
            self.transcript["courses"][0]["course_id"]
        )


if __name__ == "__main__":

    unittest.main()