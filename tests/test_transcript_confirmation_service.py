import unittest

from copy import deepcopy

from models.transcript import (
    create_empty_transcript,
    create_transcript_course
)

from services.transcript_service import (
    confirm_transcript,
    reset_transcript_confirmation,
    has_transcript_course_changes,
    synchronize_transcript_confirmation,
    get_transcript_statistical_eligibility,
    update_transcript_courses
)


class TestTranscriptConfirmationService(
    unittest.TestCase
):

    def setUp(self):

        self.student = {
            "student_id": "S000001",
            "student_code": "HQ000001",
            "major": "自动化"
        }

        self.transcript = create_empty_transcript(
            self.student
        )

        self.transcript["courses"] = [
            create_transcript_course(
                course_no=1,
                course_name="高等数学",
                grade=90
            ),
            create_transcript_course(
                course_no=2,
                course_name="自动控制原理",
                grade=85
            )
        ]

        self.transcript["course_count"] = 2

        self.knowledge_base_courses = [
            {"course_id": "C000001"},
            {"course_id": "C000002"}
        ]

    def test_confirm_transcript(self):

        result = confirm_transcript(
            self.transcript
        )

        self.assertEqual(
            result["transcript_status"],
            "confirmed"
        )

        self.assertIsNotNone(
            result["confirmed_at"]
        )

    def test_confirm_empty_transcript(self):

        empty = create_empty_transcript(
            self.student
        )

        with self.assertRaises(ValueError):

            confirm_transcript(empty)

    def test_repeat_confirmation(self):

        confirmed = confirm_transcript(
            self.transcript
        )

        repeated = confirm_transcript(
            confirmed
        )

        self.assertEqual(
            repeated["confirmed_at"],
            confirmed["confirmed_at"]
        )

    def test_reset_confirmation(self):

        confirmed = confirm_transcript(
            self.transcript
        )

        result = reset_transcript_confirmation(
            confirmed
        )

        self.assertEqual(
            result["transcript_status"],
            "draft"
        )

        self.assertIsNone(
            result["confirmed_at"]
        )

    def test_grade_change(self):

        original = confirm_transcript(
            self.transcript
        )

        updated = deepcopy(original)

        updated["courses"][0]["grade"] = 95

        result = (
            synchronize_transcript_confirmation(
                original,
                updated
            )
        )

        self.assertEqual(
            result["transcript_status"],
            "confirmed"
        )

    def test_course_name_change(self):

        original = confirm_transcript(
            self.transcript
        )

        updated = deepcopy(original)

        updated["courses"][0]["course_name"] = (
            "工程数学"
        )

        result = (
            synchronize_transcript_confirmation(
                original,
                updated
            )
        )

        self.assertEqual(
            result["transcript_status"],
            "draft"
        )

    def test_add_course(self):

        original = confirm_transcript(
            self.transcript
        )

        updated = deepcopy(original)

        updated["courses"].append(
            create_transcript_course(
                course_no=3,
                course_name="线性代数",
                grade=88
            )
        )

        updated["course_count"] = 3

        result = (
            synchronize_transcript_confirmation(
                original,
                updated
            )
        )

        self.assertEqual(
            result["transcript_status"],
            "draft"
        )

    def test_delete_course(self):

        original = confirm_transcript(
            self.transcript
        )

        updated = deepcopy(original)

        updated["courses"].pop()

        updated["course_count"] = 1

        result = (
            synchronize_transcript_confirmation(
                original,
                updated
            )
        )

        self.assertEqual(
            result["transcript_status"],
            "draft"
        )

    def test_reorder_courses(self):

        original = confirm_transcript(
            self.transcript
        )

        updated = deepcopy(original)

        updated["courses"].reverse()

        for index, course in enumerate(
            updated["courses"],
            start=1
        ):

            course["course_no"] = index

        self.assertFalse(
            has_transcript_course_changes(
                original,
                updated
            )
        )

        result = (
            synchronize_transcript_confirmation(
                original,
                updated
            )
        )

        self.assertEqual(
            result["transcript_status"],
            "confirmed"
        )

    def test_duplicate_course_detection(self):

        updated = deepcopy(self.transcript)

        updated["courses"].append(
            create_transcript_course(
                course_no=3,
                course_name="高等数学",
                grade=92
            )
        )

        updated["course_count"] = 3

        self.assertTrue(
            has_transcript_course_changes(
                self.transcript,
                updated
            )
        )

    def test_delete_all_courses(self):

        original = confirm_transcript(
            self.transcript
        )

        result = update_transcript_courses(
            transcript=original,
            edited_rows=[],
            student=self.student
        )

        self.assertEqual(
            result["course_count"],
            0
        )

        self.assertEqual(
            result["transcript_status"],
            "draft"
        )

        self.assertIsNone(
            result["confirmed_at"]
        )

    def test_original_not_modified(self):

        snapshot = deepcopy(
            self.transcript
        )

        confirm_transcript(
            self.transcript
        )

        self.assertEqual(
            self.transcript,
            snapshot
        )

    def test_unconfirmed_not_eligible(self):

        result = (
            get_transcript_statistical_eligibility(
                self.transcript,
                self.knowledge_base_courses
            )
        )

        self.assertFalse(
            result["eligible"]
        )

        self.assertIn(
            "transcript_not_confirmed",
            result["reasons"]
        )

    def test_unmatched_not_eligible(self):

        confirmed = confirm_transcript(
            self.transcript
        )

        result = (
            get_transcript_statistical_eligibility(
                confirmed,
                self.knowledge_base_courses
            )
        )

        self.assertFalse(
            result["eligible"]
        )

        self.assertEqual(
            result["unmatched_count"],
            2
        )

    def test_valid_statistical_sample(self):

        confirmed = confirm_transcript(
            self.transcript
        )

        for index, course in enumerate(
            confirmed["courses"],
            start=1
        ):

            course["course_id"] = (
                f"C{index:06d}"
            )

            course["matching"] = {
                "status": "matched",
                "method": "canonical"
            }

        result = (
            get_transcript_statistical_eligibility(
                confirmed,
                self.knowledge_base_courses
            )
        )

        self.assertTrue(
            result["eligible"]
        )

        self.assertEqual(
            result["reasons"],
            []
        )

    def test_missing_course_reference(self):

        confirmed = confirm_transcript(
            self.transcript
        )

        for course in confirmed["courses"]:

            course["course_id"] = "C999999"

            course["matching"] = {
                "status": "matched",
                "method": "manual"
            }

        result = (
            get_transcript_statistical_eligibility(
                confirmed,
                self.knowledge_base_courses
            )
        )

        self.assertFalse(
            result["eligible"]
        )

        self.assertEqual(
            result["missing_reference_count"],
            2
        )


if __name__ == "__main__":

    unittest.main()