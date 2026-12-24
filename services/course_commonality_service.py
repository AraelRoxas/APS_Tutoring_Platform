
from collections import Counter
from datetime import datetime, timezone

from models.course_commonality import (
    create_empty_commonality_statistics,
    calculate_commonality,
    validate_commonality_statistics
)

from repositories.student_repository import (
    load_all_students
)

from repositories.transcript_repository import (
    load_transcript_analysis
)

from repositories.course_repository import (
    load_all_courses
)

from repositories.statistics_repository import (
    load_commonality_statistics,
    save_commonality_statistics
)

from services.transcript_service import (
    synchronize_transcript_context,
    get_transcript_statistical_eligibility
)

from services.special_course_service import (
    get_excluded_course_ids
)

# ==========================================
# Get Unique Course IDs
# ==========================================

def get_unique_course_ids(
    transcript: dict
) -> set:

    return {
        course["course_id"]

        for course in transcript["courses"]

        if (
            course["matching"]["status"] == "matched"
            and course.get("course_id")
        )
    }


# ==========================================
# Build Commonality Statistics
# ==========================================

def build_commonality_statistics(
    students: list,
    transcripts: dict,
    knowledge_base_courses: list
) -> dict:

    excluded_course_ids = get_excluded_course_ids(
        purpose="commonality"
    )

    statistics = (
        create_empty_commonality_statistics()
    )

    major_sample_counts = Counter()

    major_course_counts = {}

    processed_student_ids = set()

    total_students = 0

    # --------------------------------------
    # Process Students
    # --------------------------------------

    for student in students:

        student_id = student["student_id"]

        # Exclude deleted students

        if student.get("status") == "deleted":

            continue

        # Prevent duplicate student counting

        if student_id in processed_student_ids:

            continue

        processed_student_ids.add(
            student_id
        )

        total_students += 1

        # ----------------------------------
        # Get Student Major
        # ----------------------------------

        major = student.get("major")

        if (
            not isinstance(major, str)
            or not major.strip()
            or major.strip() == "未记录"
        ):

            continue

        major = major.strip()

        # ----------------------------------
        # Get Student Transcript
        # ----------------------------------

        transcript = transcripts.get(
            student_id
        )

        if transcript is None:

            continue

        # Synchronize current student context

        transcript = synchronize_transcript_context(
            transcript=transcript,
            student=student
        )

        # ----------------------------------
        # Check Statistical Eligibility
        # ----------------------------------

        eligibility = (
            get_transcript_statistical_eligibility(
                transcript=transcript,
                knowledge_base_courses=(
                    knowledge_base_courses
                )
            )
        )

        if not eligibility["eligible"]:

            continue

        # ----------------------------------
        # Count Valid Student Sample
        # ----------------------------------

        major_sample_counts[major] += 1

        if major not in major_course_counts:

            major_course_counts[major] = Counter()

        # ----------------------------------
        # Count Unique Courses
        # ----------------------------------

        unique_course_ids = (
            get_unique_course_ids(transcript)
            - excluded_course_ids
        )

        major_course_counts[major].update(
            unique_course_ids
        )

    # --------------------------------------
    # Build Major Statistics
    # --------------------------------------

    major_statistics = {}

    for major in sorted(major_sample_counts):

        sample_size = major_sample_counts[major]

        course_counts = major_course_counts[major]

        courses = {}

        for course_id in sorted(course_counts):

            student_count = course_counts[course_id]

            courses[course_id] = {

                "student_count": student_count,

                "commonality": calculate_commonality(
                    student_count=student_count,
                    sample_size=sample_size
                )
            }

        major_statistics[major] = {

            "sample_size": sample_size,

            "courses": courses
        }

    # --------------------------------------
    # Build Global Statistics
    # --------------------------------------

    statistics["total_students"] = total_students

    statistics["valid_students"] = sum(
        major_sample_counts.values()
    )

    statistics["major_count"] = len(
        major_statistics
    )

    statistics["major_statistics"] = (
        major_statistics
    )

    statistics["generated_at"] = (
        datetime.now(timezone.utc)
        .isoformat(timespec="seconds")
        .replace("+00:00", "Z")
    )

    # --------------------------------------
    # Validate Final Statistics
    # --------------------------------------

    validate_commonality_statistics(
        statistics
    )

    return statistics


# ==========================================
# Generate Commonality Statistics
# ==========================================

def generate_commonality_statistics() -> dict:

    # Load students and knowledge base once

    students = load_all_students()

    knowledge_base_courses = load_all_courses()

    transcripts = {}

    # --------------------------------------
    # Load Student Transcripts
    # --------------------------------------

    for student in students:

        if student.get("status") == "deleted":

            continue

        student_id = student["student_id"]

        if student_id in transcripts:

            continue

        try:

            transcript = load_transcript_analysis(
                student
            )

        except (ValueError, OSError) as error:

            raise ValueError(
                f"Failed to load transcript "
                f"for student {student_id}: {error}"
            ) from error

        transcripts[student_id] = transcript

    # --------------------------------------
    # Generate Statistics
    # --------------------------------------

    return build_commonality_statistics(
        students=students,
        transcripts=transcripts,
        knowledge_base_courses=knowledge_base_courses
    )


# ==========================================
# Update Commonality Statistics
# ==========================================

def update_commonality_statistics() -> dict:

    statistics = (
        generate_commonality_statistics()
    )

    save_commonality_statistics(
        statistics
    )

    return statistics


# ==========================================
# Get Course Commonality
# ==========================================

def get_course_commonality(
    statistics: dict | None,
    major: str,
    course_id: str
) -> dict:

    result = {

        "major": major,

        "course_id": course_id,

        "sample_size": 0,

        "student_count": None,

        "commonality": None,

        "status": "not_generated"
    }

    if statistics is None:

        return result

    # --------------------------------------
    # Find Major Statistics
    # --------------------------------------

    major_data = statistics[
        "major_statistics"
    ].get(major.strip())

    if major_data is None:

        result["status"] = "no_sample"

        return result

    result["sample_size"] = (
        major_data["sample_size"]
    )

    # --------------------------------------
    # Find Course Statistics
    # --------------------------------------

    course_data = major_data[
        "courses"
    ].get(course_id)

    if course_data is None:

        result["student_count"] = 0

        result["commonality"] = 0.0

    else:

        result["student_count"] = (
            course_data["student_count"]
        )

        result["commonality"] = (
            course_data["commonality"]
        )

    result["status"] = "available"

    return result


# ==========================================
# Get Major Commonality Map
# ==========================================

def get_major_commonality_map(
    statistics: dict | None,
    major: str
) -> dict:

    if statistics is None:

        return {}

    major_data = statistics[
        "major_statistics"
    ].get(major.strip())

    if major_data is None:

        return {}

    return {

        course_id: course_data["commonality"]

        for course_id, course_data

        in major_data["courses"].items()
    }


# ==========================================
# Get Commonality Summary
# ==========================================

def get_commonality_summary(
    statistics: dict | None
) -> dict:

    if statistics is None:

        return {

            "status": "not_generated",

            "generated_at": None,

            "total_students": 0,

            "valid_students": 0,

            "excluded_students": 0,

            "major_count": 0,

            "course_count": 0,

            "valid_student_ratio": None
        }

    # --------------------------------------
    # Count Unique Courses Across Majors
    # --------------------------------------

    unique_course_ids = set()

    for major_data in statistics[
        "major_statistics"
    ].values():

        unique_course_ids.update(
            major_data["courses"].keys()
        )

    total_students = statistics["total_students"]

    valid_students = statistics["valid_students"]

    return {

        "status": "available",

        "generated_at": statistics["generated_at"],

        "total_students": total_students,

        "valid_students": valid_students,

        "excluded_students": (
            total_students - valid_students
        ),

        "major_count": statistics["major_count"],

        "course_count": len(unique_course_ids),

        "valid_student_ratio": (
            valid_students / total_students
            if total_students > 0
            else None
        )
    }


# ==========================================
# Load Saved Commonality Summary
# ==========================================

def load_commonality_summary() -> dict:

    statistics = load_commonality_statistics()

    return get_commonality_summary(
        statistics
    )

# ==========================================
# Build Transcript Commonality Map
# ==========================================

def build_transcript_commonality_map(
    transcript: dict,
    statistics: dict | None,
    knowledge_base_courses: list
) -> dict:

    excluded_course_ids = get_excluded_course_ids(
        purpose="commonality"
    )

    major = transcript.get("major")

    valid_course_ids = {
        course["course_id"]
        for course in knowledge_base_courses
    }

    commonality_map = {}

    for course in transcript.get("courses", []):

        course_id = course.get("course_id")

        matching = course.get("matching", {})

        if course_id in excluded_course_ids:

            commonality_map[course_id] = "-"

            continue

        # Ignore unmatched courses

        if matching.get("status") != "matched":

            continue

        # Ignore invalid course references

        if course_id not in valid_course_ids:

            continue

        # Prevent duplicate queries

        if course_id in commonality_map:

            continue

        if course_id in get_excluded_course_ids(
            purpose="commonality"
        ):
            result["status"] = "excluded"
            return result

        # Statistics not generated

        if statistics is None:

            commonality_map[course_id] = (
                "Not Generated"
            )

            continue

        # Missing student major

        if (
            not isinstance(major, str)
            or not major.strip()
            or major.strip() == "未记录"
        ):

            commonality_map[course_id] = "N/A"

            continue

        # Query course commonality

        result = get_course_commonality(
            statistics=statistics,
            major=major,
            course_id=course_id
        )

        if result["status"] == "available":

            commonality_map[course_id] = (
                result["commonality"]
            )

        else:

            commonality_map[course_id] = "N/A"

    return commonality_map