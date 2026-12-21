
import unittest
from copy import deepcopy

from services.course_alias_service import (
    clean_course_aliases,
    prepare_course_aliases,
    build_alias_index,
    detect_alias_conflicts,
    search_course_by_alias,
    get_alias_statistics
)


class TestCourseAlias(unittest.TestCase):

    def setUp(self):

        self.courses = [
            {
                "course_id": "C000001",
                "course_name": "数字电路",
                "aliases": [
                    "数字电子技术",
                    "数字逻辑"
                ],
                "verified_aliases": [
                    "数字电子技术"
                ]
            },
            {
                "course_id": "C000002",
                "course_name": "数字系统设计",
                "aliases": [
                    "数字逻辑"
                ],
                "verified_aliases": []
            }
        ]

    # ======================================
    # Alias Cleaning
    # ======================================

    def test_alias_cleaning(self):

        aliases = clean_course_aliases(
            "计算机网络",
            [
                "计算机网络",
                " 计算机网络原理 ",
                "计算机网络原理",
                "Computer Networks",
                "computer networks",
                ""
            ]
        )

        self.assertEqual(
            aliases,
            [
                "计算机网络原理",
                "Computer Networks"
            ]
        )

    # ======================================
    # Preserve Course Sequences
    # ======================================

    def test_preserve_sequence(self):

        aliases = clean_course_aliases(
            "高等数学",
            [
                "高等数学（一）",
                "高等数学（二）",
                "高等数学II"
            ]
        )

        self.assertEqual(
            aliases,
            [
                "高等数学(一)",
                "高等数学(二)",
                "高等数学II"
            ]
        )

    # ======================================
    # Preserve Verified Aliases
    # ======================================

    def test_verified_aliases(self):

        result = prepare_course_aliases(
            self.courses[0]
        )

        self.assertEqual(
            result["cleaned_verified_aliases"],
            ["数字电子技术"]
        )

    # ======================================
    # Build Alias Index
    # ======================================

    def test_build_index(self):

        index = build_alias_index(
            self.courses
        )

        self.assertIn(
            "数字电路",
            index
        )

        self.assertEqual(
            len(index["数字逻辑"]),
            2
        )

        self.assertEqual(
            index["数字电子技术"][0]["match_type"],
            "verified_alias"
        )

    # ======================================
    # Alias Conflict Detection
    # ======================================

    def test_alias_conflict(self):

        index = build_alias_index(
            self.courses
        )

        conflicts = detect_alias_conflicts(
            index
        )

        self.assertEqual(
            len(conflicts),
            1
        )

        self.assertEqual(
            conflicts[0]["matching_key"],
            "数字逻辑"
        )

    # ======================================
    # Canonical Name and Alias Conflict
    # ======================================

    def test_canonical_alias_conflict(self):

        courses = deepcopy(
            self.courses
        )

        courses[1]["aliases"].append(
            "数字电路"
        )

        index = build_alias_index(
            courses
        )

        result = search_course_by_alias(
            "数字电路",
            index
        )

        self.assertEqual(
            result["candidate_count"],
            2
        )

    # ======================================
    # Unique Candidate
    # ======================================

    def test_unique_candidate(self):

        index = build_alias_index(
            self.courses
        )

        result = search_course_by_alias(
            "数字电子技术",
            index
        )

        self.assertEqual(
            result["status"],
            "unique_candidate"
        )

        self.assertEqual(
            result["candidates"][0]["course_id"],
            "C000001"
        )

    # ======================================
    # Multiple Candidates
    # ======================================

    def test_multiple_candidates(self):

        index = build_alias_index(
            self.courses
        )

        result = search_course_by_alias(
            "数字逻辑",
            index
        )

        self.assertEqual(
            result["status"],
            "multiple_candidates"
        )

    # ======================================
    # Unmatched Course
    # ======================================

    def test_unmatched(self):

        index = build_alias_index(
            self.courses
        )

        result = search_course_by_alias(
            "高等数学",
            index
        )

        self.assertEqual(
            result["status"],
            "unmatched"
        )

    # ======================================
    # Alias Statistics
    # ======================================

    def test_statistics(self):

        index = build_alias_index(
            self.courses
        )

        statistics = get_alias_statistics(
            self.courses,
            index
        )

        self.assertEqual(
            statistics["total_courses"],
            2
        )

        self.assertEqual(
            statistics["total_cleaned_aliases"],
            3
        )

        self.assertEqual(
            statistics["total_index_keys"],
            4
        )

        self.assertEqual(
            statistics["conflicting_index_keys"],
            1
        )

    # ======================================
    # Preserve Original Data
    # ======================================

    def test_preserve_original_data(self):

        original_courses = deepcopy(
            self.courses
        )

        build_alias_index(
            self.courses
        )

        self.assertEqual(
            self.courses,
            original_courses
        )


if __name__ == "__main__":

    unittest.main()
