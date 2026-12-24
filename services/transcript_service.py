import math

from copy import deepcopy

from models.transcript import (
    TRANSCRIPT_SCHEMA_VERSION,
    create_empty_transcript,
    create_transcript_course,
    create_empty_classification,
    validate_transcript
)

from services.special_course_service import (
    get_excluded_course_ids
)

# ==========================================
# Format Course Category
# ==========================================

def format_course_category(category):

    if not category:
        return ""

    if isinstance(category, dict):

        primary = category.get("primary")
        secondary = category.get("secondary")

        return " / ".join(
            value
            for value in [primary, secondary]
            if value
        )

    return str(category)


# ==========================================
# Format List Values
# ==========================================

def format_list(values):

    if not values:
        return ""

    if isinstance(values, list):

        return ", ".join(
            str(value) for value in values
        )

    return str(values)


# ==========================================
# Format Course Commonality
# ==========================================

def format_commonality(value):

    if value is None:

        return "—"

    if isinstance(value, str):

        return value

    return f"{value:.1%}"


# ==========================================
# Normalize Grade
# ==========================================

def normalize_grade(raw_grade):

    if raw_grade is None:
        return None

    grade = str(raw_grade).strip()

    if not grade:
        return None

    try:

        numeric_grade = float(grade)

    except ValueError:

        # Preserve non-numeric grades
        # Examples: 优秀, 良好, 通过, A+

        return grade

    if not math.isfinite(numeric_grade):

        raise ValueError(
            f"无效的课程分数：{grade}"
        )

    if numeric_grade.is_integer():

        return int(numeric_grade)

    return numeric_grade


# ==========================================
# Create Course Index
# ==========================================

def build_course_index(
    knowledge_base_courses: list | None = None
) -> dict:

    if knowledge_base_courses is None:

        return {}

    return {
        course["course_id"]: course
        for course in knowledge_base_courses
    }


# ==========================================
# Get Linked Knowledge Base Course
# ==========================================

def get_linked_course(
    transcript_course: dict,
    course_index: dict
) -> dict | None:

    course_id = transcript_course.get("course_id")

    matching = transcript_course.get("matching", {})

    if matching.get("status") != "matched":

        return None

    if not course_id:

        return None

    return course_index.get(course_id)



# ==========================================
# Create Transcript Table
# ==========================================

def get_transcript_table(
    transcript: dict,
    knowledge_base_courses: list | None = None,
    commonality_map: dict | None = None,
    major_family_map: dict | None = None
) -> list:

    special_course_ids = get_excluded_course_ids(
        purpose="semantic_matching"
    )

    courses = transcript.get("courses", [])

    course_index = build_course_index(
        knowledge_base_courses
    )

    if commonality_map is None:
        commonality_map = {}

    if major_family_map is None:
        major_family_map = {}

    table = []

    for course in courses:

        course_id = course.get("course_id")

        matching = course.get("matching", {})

        classification = course.get(
            "classification",
            {}
        )

        knowledge_course = get_linked_course(
            transcript_course=course,
            course_index=course_index
        )

        has_linked_course = (
            knowledge_course is not None
        )

        reference_missing = (
            knowledge_base_courses is not None
            and matching.get("status") == "matched"
            and not has_linked_course
        )

        knowledge_course = knowledge_course or {}

        category = classification.get(
            "course_category"
        )

        major_families = (
            major_family_map.get(course_id, [])
            if has_linked_course
            else []
        )

        commonality = (
            commonality_map.get(course_id)
            if has_linked_course
            else None
        )

        # ----------------------------------
        # Build Course Table Row
        # ----------------------------------

        row = {

            "Course No.": course.get("course_no"),

            "Course Name": course.get("course_name"),

            "Grade": (
                str(course["grade"])
                if course.get("grade") is not None
                else ""
            ),

            "Course ID": course_id or "",

            "Matching Status": (
                "reference_missing"
                if reference_missing
                else matching.get("status", "pending")
            ),

            "Matching Method": (
                matching.get("method") or ""
            ),

            "Classification Status": (
                classification.get("status", "pending")
            ),

            "Classification Method": (
                classification.get(
                    "classification_method"
                ) or ""
            ),

            "Course Category": format_course_category(
                category
            ),

            "Course Tags": format_list(
                knowledge_course.get("course_tags")
            ),

            "Major Families": format_list(
                major_families
            ),

            "Knowledge Domain": format_list(
                knowledge_course.get("knowledge_domains")
            ),

            "Course Commonality": format_commonality(
                commonality
            ),

            "Course Introduction": (
                knowledge_course.get(
                    "course_introduction"
                ) or ""
            ),

            "Mind Map": (
                "Available"
                if knowledge_course.get("mind_map")
                else ""
            )
        }

        # ----------------------------------
        # Special Course Display
        # ----------------------------------

        if (
            has_linked_course
            and course_id in special_course_ids
        ):

            row.update({
                "Course Tags": "-",
                "Major Families": "-",
                "Knowledge Domain": "-",
                "Course Commonality": "-",
                "Mind Map": "-"
            })

        # ----------------------------------
        # Append Course Row
        # ----------------------------------

        table.append(row)

    return table


# ==========================================
# Calculate Transcript Statistics
# ==========================================

def get_transcript_statistics(
    transcript: dict,
    knowledge_base_courses: list | None = None
) -> dict:

    courses = transcript.get("courses", [])

    course_index = build_course_index(
        knowledge_base_courses
    )

    total_courses = len(courses)

    matching_distribution = {
        "pending": 0,
        "matched": 0,
        "review_required": 0,
        "unmatched": 0
    }

    classification_distribution = {
        "pending": 0,
        "classified": 0,
        "review_required": 0
    }

    category_distribution = {}

    missing_reference_courses = 0

    review_required_courses = 0

    for course in courses:

        matching = course.get("matching", {})

        classification = course.get(
            "classification",
            {}
        )

        matching_status = matching.get(
            "status",
            "pending"
        )

        classification_status = classification.get(
            "status",
            "pending"
        )

        if matching_status in matching_distribution:

            matching_distribution[matching_status] += 1

        if classification_status in classification_distribution:

            classification_distribution[
                classification_status
            ] += 1

        reference_missing = (
            knowledge_base_courses is not None
            and matching_status == "matched"
            and course.get("course_id") not in course_index
        )

        if reference_missing:

            missing_reference_courses += 1

        if (
            matching_status in (
                "review_required",
                "unmatched"
            )
            or classification_status == "review_required"
            or reference_missing
        ):

            review_required_courses += 1

        if classification_status == "classified":

            category = classification.get(
                "course_category",
                {}
            )

            primary = category.get("primary")

            if primary:

                category_distribution[primary] = (
                    category_distribution.get(primary, 0)
                    + 1
                )

    matched_courses = (
        matching_distribution["matched"]
        - missing_reference_courses
    )

    classified_courses = (
        classification_distribution["classified"]
    )

    matching_progress = (
        matched_courses / total_courses
        if total_courses > 0
        else 0
    )

    classification_progress = (
        classified_courses / total_courses
        if total_courses > 0
        else 0
    )

    return {

        "total_courses": total_courses,

        "matched_courses": matched_courses,

        "classified_courses": classified_courses,

        "unmatched_courses": (
            matching_distribution["unmatched"]
        ),

        "pending_matching_courses": (
            matching_distribution["pending"]
        ),

        "pending_classification_courses": (
            classification_distribution["pending"]
        ),

        "matching_review_required": (
            matching_distribution["review_required"]
        ),

        "classification_review_required": (
            classification_distribution["review_required"]
        ),

        "review_required_courses": (
            review_required_courses
        ),

        "missing_reference_courses": (
            missing_reference_courses
        ),

        "matching_progress": matching_progress,

        "classification_progress": (
            classification_progress
        ),

        "matching_distribution": (
            matching_distribution
        ),

        "classification_distribution": (
            classification_distribution
        ),

        "category_distribution": (
            category_distribution
        )
    }


# ==========================================
# Synchronize Transcript Student Context
# ==========================================

def synchronize_transcript_context(
    transcript: dict,
    student: dict
) -> dict:

    if transcript.get("student_id") != student["student_id"]:

        raise ValueError(
            "Transcript student ID does not match."
        )

    updated_transcript = deepcopy(transcript)

    original_major = updated_transcript.get("major")

    current_major = student["major"]

    updated_transcript["student_code"] = (
        student["student_code"]
    )

    updated_transcript["major"] = current_major

    # Reset classification if the student's major changes

    if original_major != current_major:

        for course in updated_transcript.get(
            "courses",
            []
        ):

            course["classification"] = (
                create_empty_classification()
            )

    validate_transcript(updated_transcript)

    return updated_transcript


# ==========================================
# Update Transcript Courses
# ==========================================

def update_transcript_courses(
    transcript: dict,
    edited_rows: list,
    student: dict | None = None
) -> dict:

    validate_transcript(transcript)

    original_courses = {

        course["course_no"]: course

        for course in transcript.get(
            "courses",
            []
        )
    }

    updated_courses = []

    used_original_numbers = set()

    for row in edited_rows:

        raw_name = row.get("Course Name")

        course_name = (
            str(raw_name).strip()
            if raw_name is not None
            else ""
        )

        grade = normalize_grade(
            row.get("Grade")
        )

        # Ignore completely empty rows

        if not course_name and grade is None:

            continue

        if not course_name:

            raise ValueError(
                "课程名称不能为空。"
            )

        original_no = row.get("Course No.")

        original_course = original_courses.get(
            original_no
        )

        # Prevent one original course from being reused

        if original_course is not None:

            if original_no in used_original_numbers:

                raise ValueError(
                    f"Duplicate course number: {original_no}"
                )

            used_original_numbers.add(
                original_no
            )

        # Preserve analysis when the name is unchanged

        if (
            original_course is not None
            and original_course["course_name"] == course_name
        ):

            course = deepcopy(original_course)

            course["grade"] = grade

        else:

            # Initialize new or renamed courses

            course = create_transcript_course(
                course_no=len(updated_courses) + 1,
                course_name=course_name,
                grade=grade
            )

        # Regenerate continuous course numbers

        course["course_no"] = (
            len(updated_courses) + 1
        )

        updated_courses.append(course)

    updated_transcript = deepcopy(transcript)

    updated_transcript["schema_version"] = (
        TRANSCRIPT_SCHEMA_VERSION
    )

    updated_transcript["courses"] = updated_courses

    updated_transcript["course_count"] = len(
        updated_courses
    )

    # Synchronize student information.

    if student is not None:

        updated_transcript = (
            synchronize_transcript_context(
                updated_transcript,
                student
            )
        )

    validate_transcript(updated_transcript)

    return updated_transcript

# ==========================================
# Check Transcript Statistical Eligibility
# ==========================================

def get_transcript_statistical_eligibility(
    transcript: dict,
    knowledge_base_courses: list
) -> dict:

    validate_transcript(transcript)

    reasons = []

    courses = transcript["courses"]

    major = transcript.get("major")

    if (
        not isinstance(major, str)
        or not major.strip()
        or major.strip() == "未记录"
    ):

        reasons.append("missing_major")

    if not courses:

        reasons.append("empty_transcript")

    valid_course_ids = {
        course["course_id"]
        for course in knowledge_base_courses
    }

    unmatched_count = 0

    missing_reference_count = 0

    for course in courses:

        matching = course["matching"]

        course_id = course["course_id"]

        if (
            matching["status"] != "matched"
            or not course_id
        ):

            unmatched_count += 1

            continue

        if course_id not in valid_course_ids:

            missing_reference_count += 1

    if unmatched_count:

        reasons.append("unmatched_courses")

    if missing_reference_count:

        reasons.append("missing_course_references")

    return {
        "eligible": not reasons,
        "reasons": reasons,
        "course_count": len(courses),
        "unmatched_count": unmatched_count,
        "missing_reference_count": (
            missing_reference_count
        )
    }