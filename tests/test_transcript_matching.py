import unittest

from models.transcript import (
    create_empty_transcript,
    create_transcript_course
)

from services.course_alias_service import (
    build_alias_index
)

from services.transcript_matching_service import (
    resolve_course_match,
    match_transcript_courses,
    get_matching_summary
)


class TestTranscriptMatching(unittest.TestCase):

    def setUp(self):

        self.courses = [
            {
                "course_id": "C000001",
                "course_name": "自动控制原理",
                "aliases": [
                    "自控原理",
                    "自动控制基础",
                    "控制系统"
                ],
                "verified_aliases": [
                    "自控原理"
                ]
            },
            {
                "course_id": "C000002",
                "course_name": "现代控制理论",
                "aliases": [
                    "控制系统"
                ],
                "verified_aliases": []
            }
        ]

        self.alias_index = build_alias_index(
            self.courses
        )

        self.student = {
            "student_id": "S000001",
            "student_code": "TEST001",
            "major": "自动化"
        }

    def make_transcript(self, names):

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
                names,
                start=1
            )
        ]

        transcript["course_count"] = len(
            transcript["courses"]
        )

        return transcript

    def test_canonical_match(self):

        result = resolve_course_match(
            "自动控制原理",
            self.alias_index
        )

        self.assertEqual(
            result["status"],
            "matched"
        )

        self.assertEqual(
            result["method"],
            "canonical"
        )

        self.assertEqual(
            result["course_id"],
            "C000001"
        )

    def test_verified_alias(self):

        result = resolve_course_match(
            "自控原理",
            self.alias_index
        )

        self.assertEqual(
            result["status"],
            "matched"
        )

        self.assertEqual(
            result["method"],
            "verified_alias"
        )

    def test_ordinary_alias(self):

        result = resolve_course_match(
            "自动控制基础",
            self.alias_index
        )

        self.assertEqual(
            result["status"],
            "review_required"
        )

        self.assertIsNone(
            result["course_id"]
        )

    def test_multiple_candidates(self):

        result = resolve_course_match(
            "控制系统",
            self.alias_index
        )

        self.assertEqual(
            result["status"],
            "review_required"
        )

        self.assertEqual(
            len(result["candidates"]),
            2
        )

    def test_unmatched(self):

        result = resolve_course_match(
            "未知测试课程",
            self.alias_index
        )

        self.assertEqual(
            result["status"],
            "unmatched"
        )

    def test_batch_matching(self):

        transcript = self.make_transcript([
            "自动控制原理",
            "自控原理",
            "自动控制基础",
            "控制系统",
            "未知测试课程"
        ])

        result = match_transcript_courses(
            transcript,
            self.courses
        )

        summary = get_matching_summary(
            result
        )

        self.assertEqual(
            summary["matched"],
            2
        )

        self.assertEqual(
            summary["review_required"],
            2
        )

        self.assertEqual(
            summary["unmatched"],
            1
        )

        self.assertAlmostEqual(
            summary["matching_progress"],
            0.4
        )

    def test_original_transcript_unchanged(self):

        transcript = self.make_transcript([
            "自动控制原理"
        ])

        match_transcript_courses(
            transcript,
            self.courses
        )

        self.assertIsNone(
            transcript["courses"][0]["course_id"]
        )

    def test_manual_match_preserved(self):

        transcript = self.make_transcript([
            "控制系统"
        ])

        course = transcript["courses"][0]

        course["course_id"] = "C000002"

        course["matching"] = {
            "status": "matched",
            "method": "manual"
        }

        result = match_transcript_courses(
            transcript,
            self.courses,
            force_rematch=True
        )

        self.assertEqual(
            result["courses"][0]["course_id"],
            "C000002"
        )

        self.assertEqual(
            result["courses"][0]["matching"]["method"],
            "manual"
        )


if __name__ == "__main__":

    unittest.main()