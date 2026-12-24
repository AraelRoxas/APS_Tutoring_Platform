
import json
import unittest

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from models.course_commonality import (
    create_empty_commonality_statistics
)

from repositories.statistics_repository import (
    initialize_statistics_directory,
    get_commonality_statistics_path,
    commonality_statistics_exists,
    load_commonality_statistics,
    save_commonality_statistics
)


class TestStatisticsRepository(unittest.TestCase):

    # ======================================
    # Test Environment
    # ======================================

    def setUp(self):

        self.temp_directory = TemporaryDirectory()

        self.addCleanup(
            self.temp_directory.cleanup
        )

        self.statistics_dir = (
            Path(self.temp_directory.name)
            / "statistics"
        )

        self.directory_patch = patch(
            "repositories.statistics_repository."
            "STATISTICS_DIR",
            self.statistics_dir
        )

        self.directory_patch.start()

        self.addCleanup(
            self.directory_patch.stop
        )

        self.statistics = (
            create_empty_commonality_statistics()
        )

        self.statistics.update({
            "total_students": 50,
            "valid_students": 48,
            "major_count": 1,

            "major_statistics": {
                "自动化": {
                    "sample_size": 48,

                    "courses": {
                        "C000001": {
                            "student_count": 46,
                            "commonality": 0.958333
                        }
                    }
                }
            }
        })

    # ======================================
    # Directory Initialization
    # ======================================

    def test_initialize_directory(self):

        initialize_statistics_directory()

        self.assertTrue(
            self.statistics_dir.is_dir()
        )

    def test_statistics_path(self):

        expected_path = (
            self.statistics_dir
            / "course_commonality.json"
        )

        self.assertEqual(
            get_commonality_statistics_path(),
            expected_path
        )

    # ======================================
    # Missing Statistics
    # ======================================

    def test_missing_statistics(self):

        result = load_commonality_statistics()

        self.assertIsNone(result)

    def test_missing_statistics_exists(self):

        self.assertFalse(
            commonality_statistics_exists()
        )

    def test_load_does_not_create_directory(self):

        load_commonality_statistics()

        self.assertFalse(
            self.statistics_dir.exists()
        )

    # ======================================
    # Save and Load
    # ======================================

    def test_save_statistics(self):

        save_commonality_statistics(
            self.statistics
        )

        self.assertTrue(
            get_commonality_statistics_path().is_file()
        )

    def test_load_statistics(self):

        save_commonality_statistics(
            self.statistics
        )

        loaded = load_commonality_statistics()

        self.assertEqual(
            loaded,
            self.statistics
        )

    def test_existing_statistics(self):

        save_commonality_statistics(
            self.statistics
        )

        self.assertTrue(
            commonality_statistics_exists()
        )

    def test_save_empty_statistics(self):

        empty_statistics = (
            create_empty_commonality_statistics()
        )

        save_commonality_statistics(
            empty_statistics
        )

        self.assertEqual(
            load_commonality_statistics(),
            empty_statistics
        )

    # ======================================
    # Update Statistics
    # ======================================

    def test_replace_existing_statistics(self):

        save_commonality_statistics(
            self.statistics
        )

        self.statistics["total_students"] = 60

        save_commonality_statistics(
            self.statistics
        )

        loaded = load_commonality_statistics()

        self.assertEqual(
            loaded["total_students"],
            60
        )

    def test_preserve_generated_timestamp(self):

        original_timestamp = (
            self.statistics["generated_at"]
        )

        save_commonality_statistics(
            self.statistics
        )

        loaded = load_commonality_statistics()

        self.assertEqual(
            loaded["generated_at"],
            original_timestamp
        )

    # ======================================
    # Validation
    # ======================================

    def test_reject_invalid_statistics(self):

        self.statistics["valid_students"] = 100

        with self.assertRaises(ValueError):

            save_commonality_statistics(
                self.statistics
            )

        self.assertFalse(
            commonality_statistics_exists()
        )

    def test_invalid_update_preserves_original(self):

        save_commonality_statistics(
            self.statistics
        )

        original_data = (
            load_commonality_statistics()
        )

        self.statistics["valid_students"] = 100

        with self.assertRaises(ValueError):

            save_commonality_statistics(
                self.statistics
            )

        self.assertEqual(
            load_commonality_statistics(),
            original_data
        )

    # ======================================
    # Invalid JSON
    # ======================================

    def test_invalid_json_file(self):

        initialize_statistics_directory()

        path = get_commonality_statistics_path()

        path.write_text(
            "{ invalid json }",
            encoding="utf-8"
        )

        with self.assertRaises(ValueError):

            load_commonality_statistics()

    def test_invalid_saved_schema(self):

        initialize_statistics_directory()

        path = get_commonality_statistics_path()

        path.write_text(
            json.dumps({
                "schema_version": "9.0"
            }),
            encoding="utf-8"
        )

        with self.assertRaises(ValueError):

            load_commonality_statistics()

    # ======================================
    # UTF-8 Encoding
    # ======================================

    def test_chinese_major_encoding(self):

        save_commonality_statistics(
            self.statistics
        )

        path = get_commonality_statistics_path()

        content = path.read_text(
            encoding="utf-8"
        )

        self.assertIn(
            "自动化",
            content
        )

    # ======================================
    # Atomic Writing
    # ======================================

    def test_no_temporary_files_after_save(self):

        save_commonality_statistics(
            self.statistics
        )

        temporary_files = list(
            self.statistics_dir.glob("*.tmp")
        )

        self.assertEqual(
            temporary_files,
            []
        )

    def test_failed_replace_preserves_original(self):

        save_commonality_statistics(
            self.statistics
        )

        path = get_commonality_statistics_path()

        original_content = path.read_bytes()

        self.statistics["total_students"] = 60

        with patch(
            "repositories.statistics_repository."
            "os.replace",
            side_effect=OSError(
                "Simulated write failure"
            )
        ):

            with self.assertRaises(OSError):

                save_commonality_statistics(
                    self.statistics
                )

        self.assertEqual(
            path.read_bytes(),
            original_content
        )

        self.assertEqual(
            list(self.statistics_dir.glob("*.tmp")),
            []
        )


if __name__ == "__main__":

    unittest.main()
