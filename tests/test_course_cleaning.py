
import unittest

from services.course_cleaning_service import (
    clean_course_name,
    clean_course_names
)


class TestCourseCleaning(unittest.TestCase):

    # ======================================
    # Arabic Sequence
    # ======================================

    def test_arabic_sequence(self):

        cases = [
            ("高等数学1", "高等数学", 1),
            ("高等数学 2", "高等数学", 2),
            ("高等数学(3)", "高等数学", 3),
            ("高等数学（4）", "高等数学", 4)
        ]

        self.check_cases(cases)

    # ======================================
    # Roman Sequence
    # ======================================

    def test_roman_sequence(self):

        cases = [
            ("高等数学I", "高等数学", 1),
            ("高等数学 II", "高等数学", 2),
            ("高等数学Ⅲ", "高等数学", 3),
            ("高等数学(IV)", "高等数学", 4)
        ]

        self.check_cases(cases)

    # ======================================
    # Chinese Sequence
    # ======================================

    def test_chinese_sequence(self):

        cases = [
            ("高等数学一", "高等数学", 1),
            ("高等数学（一）", "高等数学", 1),
            ("高等数学(二)", "高等数学", 2),
            ("高等数学（三）", "高等数学", 3)
        ]

        self.check_cases(cases)

    # ======================================
    # Preserve Course Level
    # ======================================

    def test_course_level(self):

        cases = [
            ("高等数学A", "高等数学A", None),
            ("高等数学B", "高等数学B", None),
            ("高等数学A(一)", "高等数学A", 1),
            ("高等数学B2", "高等数学B", 2)
        ]

        self.check_cases(cases)

    # ======================================
    # Preserve Technical Names
    # ======================================

    def test_technical_names(self):

        course_names = [
            "Python 3",
            "HTML5",
            "5G通信技术",
            "C++程序设计",
            "C#程序设计",
            "IPv6"
        ]

        for course_name in course_names:

            with self.subTest(course=course_name):

                result = clean_course_name(
                    course_name
                )

                self.assertEqual(
                    result["base_name"],
                    course_name
                )

                self.assertIsNone(
                    result["sequence"]
                )

    # ======================================
    # Preserve Practical Courses
    # ======================================

    def test_practical_courses(self):

        cases = [
            ("数字电路实验", "数字电路实验", None),
            ("数字电路实验2", "数字电路实验", 2),
            ("软件工程课程设计", "软件工程课程设计", None),
            ("生产实习", "生产实习", None)
        ]

        self.check_cases(cases)

    # ======================================
    # Batch Cleaning
    # ======================================

    def test_batch_cleaning(self):

        results = clean_course_names([
            "高等数学（一）",
            "高等数学II",
            "高等数学3"
        ])

        self.assertEqual(len(results), 3)

        for result in results:

            self.assertEqual(
                result["matching_key"],
                "高等数学"
            )

    # ======================================
    # Empty Input
    # ======================================

    def test_empty_input(self):

        result = clean_course_name("")

        self.assertEqual(
            result["base_name"],
            ""
        )

        self.assertIsNone(
            result["sequence"]
        )

        self.assertTrue(
            result["warnings"]
        )

    # ======================================
    # Shared Test Helper
    # ======================================

    def check_cases(self, cases):

        for original, base, sequence in cases:

            with self.subTest(original=original):

                result = clean_course_name(
                    original
                )

                self.assertEqual(
                    result["base_name"],
                    base
                )

                self.assertEqual(
                    result["sequence"],
                    sequence
                )


if __name__ == "__main__":

    unittest.main()
