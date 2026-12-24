
import unittest

from models.course_commonality import (
    COMMONALITY_SCHEMA_VERSION,
    create_empty_commonality_statistics,
    calculate_commonality,
    validate_commonality_statistics
)


class TestCourseCommonality(unittest.TestCase):

    # ======================================
    # Test Data
    # ======================================

    def setUp(self):

        self.statistics = (
            create_empty_commonality_statistics()
        )

        self.statistics.update({
            "total_students": 100,
            "valid_students": 83,
            "major_count": 2,

            "major_statistics": {

                "自动化": {
                    "sample_size": 48,
                    "courses": {
                        "C000001": {
                            "student_count": 46,
                            "commonality": 0.958333
                        }
                    }
                },

                "通信工程": {
                    "sample_size": 35,
                    "courses": {
                        "C000001": {
                            "student_count": 12,
                            "commonality": 0.342857
                        }
                    }
                }
            }
        })

    # ======================================
    # Empty Statistics
    # ======================================

    def test_create_empty_statistics(self):

        statistics = (
            create_empty_commonality_statistics()
        )

        self.assertEqual(
            statistics["schema_version"],
            COMMONALITY_SCHEMA_VERSION
        )

        self.assertEqual(
            statistics["total_students"],
            0
        )

        self.assertEqual(
            statistics["valid_students"],
            0
        )

        self.assertEqual(
            statistics["major_count"],
            0
        )

        self.assertEqual(
            statistics["major_statistics"],
            {}
        )

        validate_commonality_statistics(
            statistics
        )

    # ======================================
    # Valid Statistics
    # ======================================

    def test_valid_statistics(self):

        validate_commonality_statistics(
            self.statistics
        )

    # ======================================
    # Commonality Calculation
    # ======================================

    def test_calculate_commonality(self):

        self.assertEqual(
            calculate_commonality(46, 48),
            0.958333
        )

    def test_full_commonality(self):

        self.assertEqual(
            calculate_commonality(48, 48),
            1.0
        )

    def test_zero_commonality(self):

        self.assertEqual(
            calculate_commonality(0, 48),
            0.0
        )

    def test_zero_sample_size(self):

        with self.assertRaises(ValueError):

            calculate_commonality(0, 0)

    # ======================================
    # Schema Validation
    # ======================================

    def test_invalid_schema_version(self):

        self.statistics["schema_version"] = "9.0"

        with self.assertRaises(ValueError):

            validate_commonality_statistics(
                self.statistics
            )

    def test_missing_required_field(self):

        del self.statistics["valid_students"]

        with self.assertRaises(ValueError):

            validate_commonality_statistics(
                self.statistics
            )

    # ======================================
    # Global Consistency
    # ======================================

    def test_invalid_total_students(self):

        self.statistics["total_students"] = -1

        with self.assertRaises(ValueError):

            validate_commonality_statistics(
                self.statistics
            )

    def test_invalid_valid_students(self):

        self.statistics["valid_students"] = 101

        with self.assertRaises(ValueError):

            validate_commonality_statistics(
                self.statistics
            )

    def test_invalid_major_count(self):

        self.statistics["major_count"] = 3

        with self.assertRaises(ValueError):

            validate_commonality_statistics(
                self.statistics
            )

    def test_inconsistent_sample_size(self):

        self.statistics["valid_students"] = 82

        with self.assertRaises(ValueError):

            validate_commonality_statistics(
                self.statistics
            )

    # ======================================
    # Course Statistics Validation
    # ======================================

    def test_invalid_student_count(self):

        self.statistics[
            "major_statistics"
        ]["自动化"]["courses"]["C000001"][
            "student_count"
        ] = 49

        with self.assertRaises(ValueError):

            validate_commonality_statistics(
                self.statistics
            )

    def test_invalid_commonality(self):

        self.statistics[
            "major_statistics"
        ]["自动化"]["courses"]["C000001"][
            "commonality"
        ] = 1.5

        with self.assertRaises(ValueError):

            validate_commonality_statistics(
                self.statistics
            )

    def test_inconsistent_commonality(self):

        self.statistics[
            "major_statistics"
        ]["自动化"]["courses"]["C000001"][
            "commonality"
        ] = 0.5

        with self.assertRaises(ValueError):

            validate_commonality_statistics(
                self.statistics
            )

    def test_invalid_course_id(self):

        courses = self.statistics[
            "major_statistics"
        ]["自动化"]["courses"]

        courses["INVALID_ID"] = courses.pop(
            "C000001"
        )

        with self.assertRaises(ValueError):

            validate_commonality_statistics(
                self.statistics
            )

    # ======================================
    # Timestamp Validation
    # ======================================

    def test_invalid_timestamp(self):

        self.statistics["generated_at"] = (
            "invalid_timestamp"
        )

        with self.assertRaises(ValueError):

            validate_commonality_statistics(
                self.statistics
            )

    def test_missing_timezone(self):

        self.statistics["generated_at"] = (
            "2026-12-22T19:55:00"
        )

        with self.assertRaises(ValueError):

            validate_commonality_statistics(
                self.statistics
            )


if __name__ == "__main__":

    unittest.main()