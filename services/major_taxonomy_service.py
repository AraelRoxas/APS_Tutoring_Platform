from copy import deepcopy

from services.course_normalization_service import (
    generate_matching_key
)

from repositories.major_taxonomy_repository import (
    MAJOR_TAXONOMY_PATH,
    MAJOR_TAXONOMY_SCHEMA_VERSION,
    MAJOR_TAXONOMY_LOCK,
    validate_major_taxonomy,
    load_major_taxonomy,
    save_major_taxonomy
)

from repositories.student_repository import (
    load_all_students
)

# ==========================================
# Constants
# ==========================================

LANGUAGE_FIELDS = {
    "cn": "name_cn",
    "en": "name_en",
    "de": "name_de"
}

# ==========================================
# Build Major Family Index
# ==========================================

def build_major_family_index(
    taxonomy: dict | None = None
) -> dict:

    if taxonomy is None:
        taxonomy = load_major_taxonomy()

    validate_major_taxonomy(taxonomy)

    index = {}

    for family in taxonomy["major_families"]:

        family_info = {
            "family_id": family["family_id"],
            "name_cn": family["name_cn"],
            "name_en": family["name_en"],
            "name_de": family["name_de"]
        }

        names = [
            family["name_cn"],
            *family["majors"]
        ]

        for name in names:

            matching_key = generate_matching_key(name)

            if not matching_key:
                continue

            index.setdefault(matching_key, {})

            index[matching_key][
                family["family_id"]
            ] = family_info

    return {
        key: list(families.values())
        for key, families in index.items()
    }


# ==========================================
# Get Major Families
# ==========================================

def get_major_families(
    major: str,
    major_index: dict | None = None
) -> list:

    if not isinstance(major, str):
        return []

    if not major.strip():
        return []

    if major_index is None:

        major_index = build_major_family_index()

    matching_key = generate_matching_key(major)

    return deepcopy(
        major_index.get(matching_key, [])
    )


# ==========================================
# Get Course Major Families
# ==========================================

def get_course_major_families(
    course: dict,
    major_index: dict | None = None
) -> list:

    if major_index is None:

        major_index = build_major_family_index()

    course_tags = course.get("course_tags", [])

    families = {}

    for major in course_tags:

        matched_families = get_major_families(
            major=major,
            major_index=major_index
        )

        for family in matched_families:

            families.setdefault(
                family["family_id"],
                family
            )

    return list(families.values())


# ==========================================
# Build Course Major Family Map
# ==========================================

def build_course_major_family_map(
    courses: list,
    language: str = "en",
    major_index: dict | None = None
) -> dict:

    if language not in LANGUAGE_FIELDS:

        raise ValueError(
            f"Unsupported language: {language}"
        )

    if major_index is None:

        major_index = build_major_family_index()

    language_field = LANGUAGE_FIELDS[language]

    result = {}

    for course in courses:

        course_id = course.get("course_id")

        if not course_id:
            continue

        families = get_course_major_families(
            course=course,
            major_index=major_index
        )

        result[course_id] = [
            family[language_field]
            for family in families
        ]

    return result


# ==========================================
# Get Unmapped Majors
# ==========================================

def get_unmapped_majors(
    courses: list,
    major_index: dict | None = None
) -> list:

    if major_index is None:

        major_index = build_major_family_index()

    unmapped = {}

    for course in courses:

        for major in course.get("course_tags", []):

            if not isinstance(major, str):
                continue

            matching_key = generate_matching_key(major)

            if not matching_key:
                continue

            if matching_key not in major_index:

                unmapped.setdefault(
                    matching_key,
                    major
                )

    return sorted(unmapped.values())

# ==========================================
# Get Major Family by ID
# ==========================================

def get_major_family_by_id(
    family_id: str,
    taxonomy: dict | None = None
) -> dict:

    if taxonomy is None:

        taxonomy = load_major_taxonomy()

    for family in taxonomy["major_families"]:

        if family["family_id"] == family_id:

            return family

    raise ValueError(
        f"Major family not found: {family_id}"
    )

# ==========================================
# Add Major to Family
# ==========================================

def add_major_to_family(
    family_id: str,
    major: str
) -> dict:

    if not isinstance(major, str):

        raise ValueError("Invalid major name.")

    major = major.strip()

    matching_key = generate_matching_key(major)

    if not matching_key or major == "未记录":

        raise ValueError("Invalid major name.")

    with MAJOR_TAXONOMY_LOCK:

        taxonomy = load_major_taxonomy()

        family = get_major_family_by_id(
            family_id=family_id,
            taxonomy=taxonomy
        )

        existing_keys = {
            generate_matching_key(name)
            for name in [
                family["name_cn"],
                *family["majors"]
            ]
        }

        if matching_key in existing_keys:

            raise ValueError(
                f"Major '{major}' already belongs "
                f"to family {family_id}."
            )

        family["majors"].append(major)

        return save_major_taxonomy(taxonomy)

# ==========================================
# Remove Major from Family
# ==========================================

def remove_major_from_family(
    family_id: str,
    major: str
) -> dict:

    if not isinstance(major, str):

        raise ValueError("Invalid major name.")

    matching_key = generate_matching_key(major)

    if not matching_key:

        raise ValueError("Invalid major name.")

    with MAJOR_TAXONOMY_LOCK:

        taxonomy = load_major_taxonomy()

        family = get_major_family_by_id(
            family_id=family_id,
            taxonomy=taxonomy
        )

        if matching_key == generate_matching_key(
            family["name_cn"]
        ):

            raise ValueError(
                "The major family name is an implicit "
                "mapping and cannot be removed."
            )

        updated_majors = [
            name
            for name in family["majors"]
            if generate_matching_key(name) != matching_key
        ]

        if len(updated_majors) == len(family["majors"]):

            raise ValueError(
                f"Major '{major}' does not belong "
                f"to family {family_id}."
            )

        family["majors"] = updated_majors

        return save_major_taxonomy(taxonomy)

# ==========================================
# Move Major to Another Family
# ==========================================

def move_major_to_family(
    source_family_id: str,
    target_family_id: str,
    major: str
) -> dict:

    if source_family_id == target_family_id:

        raise ValueError(
            "Source and target families must differ."
        )

    if not isinstance(major, str):

        raise ValueError("Invalid major name.")

    matching_key = generate_matching_key(major)

    if not matching_key:

        raise ValueError("Invalid major name.")

    with MAJOR_TAXONOMY_LOCK:

        taxonomy = load_major_taxonomy()

        source_family = get_major_family_by_id(
            family_id=source_family_id,
            taxonomy=taxonomy
        )

        target_family = get_major_family_by_id(
            family_id=target_family_id,
            taxonomy=taxonomy
        )

        if matching_key == generate_matching_key(
            source_family["name_cn"]
        ):

            raise ValueError(
                "An implicit family-name mapping "
                "cannot be moved."
            )

        matched_major = next(
            (
                name
                for name in source_family["majors"]
                if generate_matching_key(name)
                == matching_key
            ),
            None
        )

        if matched_major is None:

            raise ValueError(
                f"Major '{major}' not found "
                f"in family {source_family_id}."
            )

        target_keys = {
            generate_matching_key(name)
            for name in [
                target_family["name_cn"],
                *target_family["majors"]
            ]
        }

        source_family["majors"] = [
            name
            for name in source_family["majors"]
            if generate_matching_key(name)
            != matching_key
        ]

        if matching_key not in target_keys:

            target_family["majors"].append(
                matched_major
            )

        return save_major_taxonomy(taxonomy)

# ==========================================
# Allocate Major Family ID
# ==========================================

def allocate_major_family_id(
    taxonomy: dict
) -> str:

    used_ids = {
        family["family_id"]
        for family in taxonomy["major_families"]
    }

    numbers = []

    for family_id in used_ids:

        if (
            family_id.startswith("MF")
            and family_id[2:].isdigit()
        ):

            numbers.append(
                int(family_id[2:])
            )

    next_number = max(
        numbers,
        default=0
    ) + 1

    while f"MF{next_number:03d}" in used_ids:

        next_number += 1

    return f"MF{next_number:03d}"

# ==========================================
# Create Major Family
# ==========================================

def create_major_family(
    name_cn: str,
    name_en: str,
    name_de: str,
    majors: list | None = None
) -> dict:

    names = {
        "name_cn": name_cn,
        "name_en": name_en,
        "name_de": name_de
    }

    for field, value in names.items():

        if (
            not isinstance(value, str)
            or not value.strip()
        ):

            raise ValueError(
                f"Invalid family field: {field}"
            )

        names[field] = value.strip()

    if majors is None:

        majors = []

    if not isinstance(majors, list):

        raise ValueError("Invalid major list.")

    cleaned_majors = []

    used_keys = set()

    for major in majors:

        if not isinstance(major, str):

            raise ValueError("Invalid major name.")

        major = major.strip()

        matching_key = generate_matching_key(major)

        if not matching_key or major == "未记录":

            raise ValueError("Invalid major name.")

        if matching_key not in used_keys:

            cleaned_majors.append(major)

            used_keys.add(matching_key)

    with MAJOR_TAXONOMY_LOCK:

        taxonomy = load_major_taxonomy()

        for family in taxonomy["major_families"]:

            for field, value in names.items():

                if generate_matching_key(
                    family[field]
                ) == generate_matching_key(value):

                    raise ValueError(
                        f"Major family already exists: "
                        f"{value}"
                    )

        family_id = allocate_major_family_id(
            taxonomy
        )

        new_family = {
            "family_id": family_id,
            **names,
            "majors": cleaned_majors
        }

        taxonomy["major_families"].append(
            new_family
        )

        save_major_taxonomy(taxonomy)

        return deepcopy(new_family)

# ==========================================
# Update Major Family
# ==========================================

def update_major_family(
    family_id: str,
    name_cn: str,
    name_en: str,
    name_de: str
) -> dict:

    names = {
        "name_cn": name_cn,
        "name_en": name_en,
        "name_de": name_de
    }

    for field, value in names.items():

        if (
            not isinstance(value, str)
            or not value.strip()
        ):

            raise ValueError(
                f"Invalid family field: {field}"
            )

        names[field] = value.strip()

    with MAJOR_TAXONOMY_LOCK:

        taxonomy = load_major_taxonomy()

        family = get_major_family_by_id(
            family_id=family_id,
            taxonomy=taxonomy
        )

        for other_family in taxonomy["major_families"]:

            if other_family["family_id"] == family_id:

                continue

            for field, value in names.items():

                if generate_matching_key(
                    other_family[field]
                ) == generate_matching_key(value):

                    raise ValueError(
                        f"Major family already exists: "
                        f"{value}"
                    )

        # Preserve the old implicit Chinese-name mapping

        old_name_cn = family["name_cn"]

        existing_keys = {
            generate_matching_key(major)
            for major in family["majors"]
        }

        if (
            generate_matching_key(old_name_cn)
            != generate_matching_key(names["name_cn"])
            and generate_matching_key(old_name_cn)
            not in existing_keys
        ):

            family["majors"].append(old_name_cn)

        family.update(names)

        save_major_taxonomy(taxonomy)

        return deepcopy(family)

# ==========================================
# Get Student Major Distribution
# ==========================================

def get_student_major_distribution(
    students: list | None = None
) -> list:

    if students is None:

        students = load_all_students()

    distribution = {}

    processed_student_ids = set()

    for student in students:

        # Ignore deleted students

        if student.get("status") == "deleted":

            continue

        student_id = student.get("student_id")

        if not student_id:

            continue

        # Prevent duplicate student counting

        if student_id in processed_student_ids:

            continue

        processed_student_ids.add(student_id)

        major = student.get("major")

        # Ignore missing major information

        if not isinstance(major, str):

            continue

        major = major.strip()

        if not major or major == "未记录":

            continue

        matching_key = generate_matching_key(major)

        if not matching_key:

            continue

        if matching_key not in distribution:

            distribution[matching_key] = {
                "major": major,
                "matching_key": matching_key,
                "student_count": 0
            }

        distribution[matching_key][
            "student_count"
        ] += 1

    return sorted(
        distribution.values(),
        key=lambda item: (
            -item["student_count"],
            item["major"]
        )
    )

# ==========================================
# Get Student Major Mapping Table
# ==========================================

def get_student_major_mapping_table(
    students: list | None = None,
    taxonomy: dict | None = None
) -> list:

    if taxonomy is None:

        taxonomy = load_major_taxonomy()

    major_index = build_major_family_index(
        taxonomy=taxonomy
    )

    distribution = get_student_major_distribution(
        students=students
    )

    result = []

    for item in distribution:

        major = item["major"]

        families = get_major_families(
            major=major,
            major_index=major_index
        )

        result.append({

            "major": major,

            "matching_key": item["matching_key"],

            "student_count": item["student_count"],

            "family_ids": [
                family["family_id"]
                for family in families
            ],

            "family_names_cn": [
                family["name_cn"]
                for family in families
            ],

            "family_names_en": [
                family["name_en"]
                for family in families
            ],

            "family_names_de": [
                family["name_de"]
                for family in families
            ],

            "mapping_status": (
                "mapped"
                if families
                else "unmapped"
            )
        })

    return result

# ==========================================
# Get Unmapped Student Majors
# ==========================================

def get_unmapped_student_majors(
    students: list | None = None,
    taxonomy: dict | None = None,
    mapping_table: list | None = None
) -> list:

    if mapping_table is None:

        mapping_table = (
            get_student_major_mapping_table(
                students=students,
                taxonomy=taxonomy
            )
        )

    return [
        deepcopy(item)
        for item in mapping_table
        if item["mapping_status"] == "unmapped"
    ]

# ==========================================
# Get Student Major Mapping Summary
# ==========================================

def get_student_major_mapping_summary(
    students: list | None = None,
    taxonomy: dict | None = None,
    mapping_table: list | None = None
) -> dict:

    if mapping_table is None:

        mapping_table = (
            get_student_major_mapping_table(
                students=students,
                taxonomy=taxonomy
            )
        )

    total_majors = len(mapping_table)

    mapped_majors = 0

    unmapped_majors = 0

    total_students = 0

    mapped_students = 0

    unmapped_students = 0

    for item in mapping_table:

        student_count = item["student_count"]

        total_students += student_count

        if item["mapping_status"] == "mapped":

            mapped_majors += 1

            mapped_students += student_count

        else:

            unmapped_majors += 1

            unmapped_students += student_count

    return {

        "total_majors": total_majors,

        "mapped_majors": mapped_majors,

        "unmapped_majors": unmapped_majors,

        "total_students": total_students,

        "mapped_students": mapped_students,

        "unmapped_students": unmapped_students,

        "major_mapping_progress": (
            mapped_majors / total_majors
            if total_majors > 0
            else 0.0
        ),

        "student_mapping_progress": (
            mapped_students / total_students
            if total_students > 0
            else 0.0
        )
    }