
import unittest

from services.course_normalization_service import (
    normalize_course_name,
    generate_matching_key,
    analyze_course_normalization,
    normalize_course_names
)


class TestCourseNormalization(unittest.TestCase):

    # ======================================
    # Unicode Normalization
    # ======================================

    def test_unicode_normalization(self):

        cases = [

            ("Ｃ＋＋程序设计", "C++程序设计"),

            ("高等数学（一）", "高等数学(一)"),

            ("大学物理Ⅱ", "大学物理II"),

            ("Ｐｙｔｈｏｎ", "Python")
        ]

        for original, expected in cases:

            with self.subTest(original=original):

                self.assertEqual(
                    normalize_course_name(original),
                    expected
                )

    # ======================================
    # Whitespace Normalization
    # ======================================

    def test_whitespace_normalization(self):

        cases = [

            ("  数字电路  ", "数字电路"),

            ("Machine   Learning", "Machine Learning"),

            ("计算机\u200b网络", "计算机网络"),

            ("Digital\tElectronics", "Digital Electronics")
        ]

        for original, expected in cases:

            with self.subTest(original=original):

                self.assertEqual(
                    normalize_course_name(original),
                    expected
                )

    # ======================================
    # Preserve Semantic Information
    # ======================================

    def test_semantic_preservation(self):

        course_names = [

            "Python 3",

            "HTML5",

            "5G通信技术",

            "C++程序设计",

            "C#程序设计",

            "高等数学2",

            "高等数学A",

            "大学物理实验",

            "计算机网络(双语)",

            "信号与系统"
        ]

        for course_name in course_names:

            with self.subTest(course=course_name):

                self.assertEqual(
                    normalize_course_name(course_name),
                    course_name
                )

    # ======================================
    # Matching Key
    # ======================================

    def test_matching_key(self):

        self.assertEqual(

            generate_matching_key(
                "Machine Learning"
            ),

            generate_matching_key(
                "machine learning"
            )
        )

        self.assertEqual(

            generate_matching_key(
                "Ｃ＋＋ 程序设计"
            ),

            "c++程序设计"
        )

        self.assertNotEqual(

            generate_matching_key(
                "Python 2"
            ),

            generate_matching_key(
                "Python 3"
            )
        )

        self.assertNotEqual(

            generate_matching_key(
                "C++程序设计"
            ),

            generate_matching_key(
                "C程序设计"
            )
        )

    # ======================================
    # Structured Output
    # ======================================

    def test_structured_output(self):

        result = analyze_course_normalization(
            " 高等数学（一） "
        )

        self.assertEqual(
            result["normalized_name"],
            "高等数学(一)"
        )

        self.assertEqual(
            result["matching_key"],
            "高等数学(一)"
        )

        self.assertTrue(
            result["is_changed"]
        )

    # ======================================
    # Batch Normalization
    # ======================================

    def test_batch_normalization(self):

        results = normalize_course_names([

            "高等数学（一）",

            "数字电路",

            "Ｃ语言程序设计"
        ])

        self.assertEqual(
            len(results),
            3
        )

        self.assertEqual(
            results[2]["normalized_name"],
            "C语言程序设计"
        )

    # ======================================
    # Empty Input
    # ======================================

    def test_empty_input(self):

        self.assertEqual(
            normalize_course_name(None),
            ""
        )

        self.assertEqual(
            normalize_course_name(""),
            ""
        )

        self.assertEqual(
            normalize_course_name("   "),
            ""
        )

    # ======================================
    # Invalid Input
    # ======================================

    def test_invalid_input(self):

        with self.assertRaises(TypeError):

            normalize_course_name(123)

        with self.assertRaises(TypeError):

            normalize_course_names("高等数学")


if __name__ == "__main__":

    unittest.main()
