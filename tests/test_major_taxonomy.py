import unittest

from services.major_taxonomy_service import (
    load_major_taxonomy,
    build_major_family_index,
    get_major_families,
    get_course_major_families,
    build_course_major_family_map,
    get_unmapped_majors
)


class TestMajorTaxonomy(unittest.TestCase):

    @classmethod
    def setUpClass(cls):

        cls.taxonomy = load_major_taxonomy()

        cls.index = build_major_family_index(
            cls.taxonomy
        )

    def test_automation(self):

        families = get_major_families(
            "自动化",
            self.index
        )

        self.assertEqual(
            families[0]["family_id"],
            "MF001"
        )

    def test_communication_engineering(self):

        families = get_major_families(
            "通信工程",
            self.index
        )

        self.assertEqual(
            families[0]["family_id"],
            "MF001"
        )

    def test_computer_science(self):

        families = get_major_families(
            "计算机科学与技术",
            self.index
        )

        self.assertEqual(
            families[0]["family_id"],
            "MF002"
        )

    def test_unknown_major(self):

        families = get_major_families(
            "未知测试专业",
            self.index
        )

        self.assertEqual(families, [])

    def test_course_family_deduplication(self):

        course = {
            "course_id": "C000001",
            "course_tags": [
                "自动化",
                "通信工程",
                "电子信息工程",
                "人工智能",
                "计算机科学与技术"
            ]
        }

        families = get_course_major_families(
            course,
            self.index
        )

        family_ids = [
            family["family_id"]
            for family in families
        ]

        self.assertEqual(
            family_ids,
            ["MF001", "MF002"]
        )

    def test_multiple_family_mapping(self):

        taxonomy = {
            "schema_version": "1.0",
            "major_families": [
                {
                    "family_id": "MF001",
                    "name_cn": "电气工程",
                    "name_en": "Electrical Engineering",
                    "name_de": "Elektrotechnik",
                    "majors": ["机器人工程"]
                },
                {
                    "family_id": "MF003",
                    "name_cn": "机械工程",
                    "name_en": "Mechanical Engineering",
                    "name_de": "Maschinenbau",
                    "majors": ["机器人工程"]
                }
            ]
        }

        index = build_major_family_index(taxonomy)

        families = get_major_families(
            "机器人工程",
            index
        )

        self.assertEqual(
            [f["family_id"] for f in families],
            ["MF001", "MF003"]
        )

    def test_language_output(self):

        courses = [
            {
                "course_id": "C000001",
                "course_tags": ["自动化"]
            }
        ]

        result = build_course_major_family_map(
            courses,
            language="de",
            major_index=self.index
        )

        self.assertEqual(
            result["C000001"],
            ["Elektrotechnik"]
        )

    def test_unmapped_majors(self):

        courses = [
            {
                "course_id": "C000001",
                "course_tags": [
                    "自动化",
                    "未知测试专业"
                ]
            }
        ]

        result = get_unmapped_majors(
            courses,
            self.index
        )

        self.assertEqual(
            result,
            ["未知测试专业"]
        )


if __name__ == "__main__":

    unittest.main()