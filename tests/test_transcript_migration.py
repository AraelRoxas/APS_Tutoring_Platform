import json
import unittest

from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from models.transcript import (
    create_empty_transcript,
    create_transcript_course
)

from repositories.transcript_repository import (
    load_transcript_analysis,
    save_transcript_analysis,
    migrate_v2_transcript
)


class TestTranscriptMigration(unittest.TestCase):

    def setUp(self):

        self.temp_dir = TemporaryDirectory()

        self.addCleanup(
            self.temp_dir.cleanup
        )

        self.folder = Path(
            self.temp_dir.name
        )

        self.student = {
            "student_id": "S000001",
            "student_code": "HQ000001",
            "major": "自动化",
            "folder_path": str(self.folder)
        }

        self.path = (
            self.folder
            / "transcript_analysis.json"
        )

    def make_v2_transcript(self):

        transcript = create_empty_transcript(
            self.student
        )

        transcript["schema_version"] = "2.0"

        transcript.pop("transcript_status")
        transcript.pop("confirmed_at")

        course = create_transcript_course(
            course_no=1,
            course_name="自动控制原理",
            grade=90
        )

        course["course_id"] = "C000001"

        course["matching"] = {
            "status": "matched",
            "method": "manual"
        }

        course["classification"] = {
            "course_category": {
                "primary": "Major Course",
                "secondary": "Core Course"
            },
            "classification_method": "manual",
            "status": "classified"
        }

        transcript["courses"] = [course]

        transcript["course_count"] = 1

        return transcript

    def write_transcript(self, transcript):

        self.path.write_text(
            json.dumps(
                transcript,
                ensure_ascii=False,
                indent=4
            ),
            encoding="utf-8"
        )

    def test_v2_migration(self):

        original = self.make_v2_transcript()

        migrated = migrate_v2_transcript(
            self.student,
            original
        )

        self.assertEqual(
            migrated["schema_version"],
            "2.1"
        )

        self.assertEqual(
            migrated["transcript_status"],
            "draft"
        )

        self.assertIsNone(
            migrated["confirmed_at"]
        )

    def test_preserve_course_data(self):

        original = self.make_v2_transcript()

        migrated = migrate_v2_transcript(
            self.student,
            original
        )

        self.assertEqual(
            migrated["courses"],
            original["courses"]
        )

    def test_original_not_modified(self):

        original = self.make_v2_transcript()

        snapshot = deepcopy(original)

        migrate_v2_transcript(
            self.student,
            original
        )

        self.assertEqual(
            original,
            snapshot
        )

    def test_load_without_disk_modification(self):

        original = self.make_v2_transcript()

        self.write_transcript(original)

        original_bytes = self.path.read_bytes()

        loaded = load_transcript_analysis(
            self.student
        )

        self.assertEqual(
            loaded["schema_version"],
            "2.1"
        )

        self.assertEqual(
            self.path.read_bytes(),
            original_bytes
        )

    def test_save_with_backup(self):

        original = self.make_v2_transcript()

        self.write_transcript(original)

        original_bytes = self.path.read_bytes()

        loaded = load_transcript_analysis(
            self.student
        )

        save_transcript_analysis(
            self.student,
            loaded
        )

        saved = json.loads(
            self.path.read_text(
                encoding="utf-8"
            )
        )

        self.assertEqual(
            saved["schema_version"],
            "2.1"
        )

        backups = list(
            (self.folder / "backups").glob(
                "transcript_analysis_v2_0_*.json"
            )
        )

        self.assertEqual(len(backups), 1)

        self.assertEqual(
            backups[0].read_bytes(),
            original_bytes
        )

    def test_no_duplicate_version_backup(self):

        self.write_transcript(
            self.make_v2_transcript()
        )

        loaded = load_transcript_analysis(
            self.student
        )

        save_transcript_analysis(
            self.student,
            loaded
        )

        save_transcript_analysis(
            self.student,
            loaded
        )

        backups = list(
            (self.folder / "backups").glob(
                "*.json"
            )
        )

        self.assertEqual(len(backups), 1)

    def test_unsupported_version(self):

        transcript = self.make_v2_transcript()

        transcript["schema_version"] = "99.0"

        self.write_transcript(transcript)

        with self.assertRaises(ValueError):

            load_transcript_analysis(
                self.student
            )

    def test_missing_transcript(self):

        self.assertIsNone(
            load_transcript_analysis(
                self.student
            )
        )

    def test_v1_migration(self):

        legacy = {
            "schema_version": "1.0",
            "student_id": self.student["student_id"],
            "student_code": self.student["student_code"],
            "major": self.student["major"],
            "course_count": 1,
            "courses": [
                {
                    "course_no": 1,
                    "course_name": "高等数学",
                    "grade": 90
                }
            ]
        }

        self.write_transcript(legacy)

        loaded = load_transcript_analysis(
            self.student
        )

        self.assertEqual(
            loaded["schema_version"],
            "2.1"
        )

        self.assertEqual(
            loaded["transcript_status"],
            "draft"
        )

        self.assertEqual(
            loaded["courses"][0]["matching"]["status"],
            "pending"
        )


if __name__ == "__main__":

    unittest.main()