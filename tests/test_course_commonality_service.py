
import unittest

from copy import deepcopy
from unittest.mock import patch

from models.transcript import (
    create_empty_transcript,
    create_transcript_course
)

from services.transcript_service import (
    confirm_transcript
)

from services.course_commonality_service import (
    get_unique_course_ids,
    build_commonality_statistics,
    get_course_commonality,
    get_major_commonality_map,
    get_commonality_summary,
    update_commonality_statistics
)


class TestCourseCommonalityService(unittest.TestCase):

    # ======================================
    # Test Environment
    # ======================================

    def setUp(self):

        self.students = [

            {
                "student_id": "S000001",
                "student_code": "HQ000001",
                "name": "Student A",
                "major": "自动化",
                "status": "completed"
            },

            {
                "student_id": "S000002",
                "student_code": "HQ000002",
                "name": "Student B",
                "major": "自动化",
                "status": "in_progress"
            },

            {
                "student_id": "S000003",
                "student_code": "HQ000003",
                "name": "Student C",
                "major": "通信工程",
                "status": "completed"
            }
        ]

        self.knowledge_base_courses = [

            {
                "course_id": "C000001",
                "course_name": "高等数学"
            },

            {
                "course_id": "C000002",
                "course_name": "线性代数"
            },

            {
                "course_id": "C000003",
                "course_name": "信号与系统"
            }
        ]

        self.transcripts = {

            "S000001": self.create_test_transcript(
                self.students[0],
                [
                    "C000001",
                    "C000001",
                    "C000002"
                ]
            ),

            "S000002": self.create_test_transcript(
                self.students[1],
                [
                    "C000001",
                    "C000003"
                ]
            ),

            "S000003": self.create_test_transcript(
                self.students[2],
                [
                    "C000002",
                    "C000003"
                ]
            )
        }

    # ======================================
    # Create Test Transcript
    # ======================================

    def create_test_transcript(
        self,
        student,
        course_ids
    ):

        transcript = create_empty_transcript(
            student
        )

        course_index = {

            course["course_id"]: course

            for course in self.knowledge_base_courses
        }

        for course_no, course_id in enumerate(
            course_ids,
            start=1
        ):

            course = create_transcript_course(
                course_no=course_no,
                course_name=course_index[
                    course_id
                ]["course_name"],
                grade=90
            )

            course["course_id"] = course_id

            course["matching"] = {
                "status": "matched",
                "method": "manual"
            }

            transcript["courses"].append(
                course
            )

        transcript["course_count"] = len(
            transcript["courses"]
        )

        return confirm_transcript(
            transcript
        )

    # ======================================
    # Build Statistics Helper
    # ======================================

    def build_statistics(self):

        return build_commonality_statistics(
            students=self.students,
            transcripts=self.transcripts,
            knowledge_base_courses=(
                self.knowledge_base_courses
            )
        )

    # ======================================
    # Unique Course Counting
    # ======================================

    def test_unique_course_ids(self):

        course_ids = get_unique_course_ids(
            self.transcripts["S000001"]
        )

        self.assertEqual(
            course_ids,
            {"C000001", "C000002"}
        )

    def test_duplicate_courses_count_once(self):

        statistics = self.build_statistics()

        course_data = statistics[
            "major_statistics"
        ]["自动化"]["courses"]["C000001"]

        self.assertEqual(
            course_data["student_count"],
            2
        )

        self.assertEqual(
            course_data["commonality"],
            1.0
        )

    def test_duplicate_student_count_once(self):

        self.students.append(
            deepcopy(self.students[0])
        )

        statistics = self.build_statistics()

        self.assertEqual(
            statistics["total_students"],
            3
        )

        self.assertEqual(
            statistics["valid_students"],
            3
        )

    # ======================================
    # Major Statistics
    # ======================================

    def test_global_statistics(self):

        statistics = self.build_statistics()

        self.assertEqual(
            statistics["total_students"],
            3
        )

        self.assertEqual(
            statistics["valid_students"],
            3
        )

        self.assertEqual(
            statistics["major_count"],
            2
        )

    def test_major_sample_size(self):

        statistics = self.build_statistics()

        self.assertEqual(
            statistics["major_statistics"][
                "自动化"
            ]["sample_size"],
            2
        )

    def test_major_commonality(self):

        statistics = self.build_statistics()

        self.assertEqual(
            statistics["major_statistics"][
                "自动化"
            ]["courses"]["C000002"][
                "commonality"
            ],
            0.5
        )

    def test_independent_major_statistics(self):

        statistics = self.build_statistics()

        self.assertEqual(
            statistics["major_statistics"][
                "通信工程"
            ]["courses"]["C000002"][
                "commonality"
            ],
            1.0
        )

    # ======================================
    # Student Eligibility
    # ======================================

    def test_deleted_student_excluded(self):

        self.students[0]["status"] = "deleted"

        statistics = self.build_statistics()

        self.assertEqual(
            statistics["total_students"],
            2
        )

        self.assertEqual(
            statistics["valid_students"],
            2
        )

    def test_missing_major_excluded(self):

        self.students[0]["major"] = "未记录"

        statistics = self.build_statistics()

        self.assertEqual(
            statistics["valid_students"],
            2
        )

    def test_missing_transcript_excluded(self):

        del self.transcripts["S000001"]

        statistics = self.build_statistics()

        self.assertEqual(
            statistics["total_students"],
            3
        )

        self.assertEqual(
            statistics["valid_students"],
            2
        )

    def test_unconfirmed_transcript_excluded(self):

        transcript = self.transcripts["S000001"]

        transcript["transcript_status"] = "draft"

        transcript["confirmed_at"] = None

        statistics = self.build_statistics()

        self.assertEqual(
            statistics["valid_students"],
            2
        )

    def test_unmatched_transcript_excluded(self):

        course = self.transcripts[
            "S000001"
        ]["courses"][0]

        course["course_id"] = None

        course["matching"] = {
            "status": "unmatched",
            "method": None
        }

        statistics = self.build_statistics()

        self.assertEqual(
            statistics["valid_students"],
            2
        )

    def test_missing_course_reference_excluded(self):

        self.knowledge_base_courses = [

            course

            for course in self.knowledge_base_courses

            if course["course_id"] != "C000001"
        ]

        statistics = self.build_statistics()

        self.assertEqual(
            statistics["valid_students"],
            1
        )

    def test_classification_not_required(self):

        statistics = self.build_statistics()

        self.assertEqual(
            statistics["valid_students"],
            3
        )

    # ======================================
    # Empty Statistics
    # ======================================

    def test_empty_student_database(self):

        statistics = build_commonality_statistics(
            students=[],
            transcripts={},
            knowledge_base_courses=[]
        )

        self.assertEqual(
            statistics["valid_students"],
            0
        )

        self.assertEqual(
            statistics["major_statistics"],
            {}
        )

    # ======================================
    # Query Commonality
    # ======================================

    def test_get_course_commonality(self):

        statistics = self.build_statistics()

        result = get_course_commonality(
            statistics=statistics,
            major="自动化",
            course_id="C000002"
        )

        self.assertEqual(
            result["commonality"],
            0.5
        )

        self.assertEqual(
            result["status"],
            "available"
        )

    def test_zero_commonality(self):

        statistics = self.build_statistics()

        result = get_course_commonality(
            statistics=statistics,
            major="通信工程",
            course_id="C000001"
        )

        self.assertEqual(
            result["commonality"],
            0.0
        )

        self.assertEqual(
            result["student_count"],
            0
        )

    def test_no_major_sample(self):

        statistics = self.build_statistics()

        result = get_course_commonality(
            statistics=statistics,
            major="机械工程",
            course_id="C000001"
        )

        self.assertIsNone(
            result["commonality"]
        )

        self.assertEqual(
            result["status"],
            "no_sample"
        )

    def test_statistics_not_generated(self):

        result = get_course_commonality(
            statistics=None,
            major="自动化",
            course_id="C000001"
        )

        self.assertEqual(
            result["status"],
            "not_generated"
        )

        self.assertIsNone(
            result["commonality"]
        )

    def test_major_commonality_map(self):

        statistics = self.build_statistics()

        result = get_major_commonality_map(
            statistics=statistics,
            major="自动化"
        )

        self.assertEqual(
            result,
            {
                "C000001": 1.0,
                "C000002": 0.5,
                "C000003": 0.5
            }
        )

    # ======================================
    # Statistics Summary
    # ======================================

    def test_commonality_summary(self):

        statistics = self.build_statistics()

        summary = get_commonality_summary(
            statistics
        )

        self.assertEqual(
            summary["course_count"],
            3
        )

        self.assertEqual(
            summary["major_count"],
            2
        )

        self.assertEqual(
            summary["valid_student_ratio"],
            1.0
        )

    # ======================================
    # Original Data Protection
    # ======================================

    def test_original_data_not_modified(self):

        original_students = deepcopy(
            self.students
        )

        original_transcripts = deepcopy(
            self.transcripts
        )

        self.build_statistics()

        self.assertEqual(
            self.students,
            original_students
        )

        self.assertEqual(
            self.transcripts,
            original_transcripts
        )

    # ======================================
    # Update Statistics
    # ======================================

    @patch(
        "services.course_commonality_service."
        "save_commonality_statistics"
    )
    @patch(
        "services.course_commonality_service."
        "generate_commonality_statistics"
    )
    def test_update_statistics(
        self,
        mock_generate,
        mock_save
    ):

        statistics = self.build_statistics()

        mock_generate.return_value = statistics

        result = update_commonality_statistics()

        mock_save.assert_called_once_with(
            statistics
        )

        self.assertEqual(
            result,
            statistics
        )

    @patch(
        "services.course_commonality_service."
        "save_commonality_statistics"
    )
    @patch(
        "services.course_commonality_service."
        "generate_commonality_statistics"
    )
    def test_failed_generation_does_not_save(
        self,
        mock_generate,
        mock_save
    ):

        mock_generate.side_effect = ValueError(
            "Simulated generation failure"
        )

        with self.assertRaises(ValueError):

            update_commonality_statistics()

        mock_save.assert_not_called()


if __name__ == "__main__":

    unittest.main()
