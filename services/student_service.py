
from models.student import create_student
from repositories.student_repository import (
    save_student,
    delete_student_directory
)
from repositories.student_repository import (
    create_student_directory
)

from repositories.student_repository import (
    load_all_students,
)

from repositories.transcript_repository import (
    load_transcript_analysis,
)

from repositories.course_repository import (
    load_all_courses,
)

# ==========================================
# Add New Student
# ==========================================

def add_student(
    students: list,
    name: str,
    major: str,
    source: str
) -> dict:

    # Create student data model
    student = create_student(
        name=name,
        major=major,
        source=source
    )

    # Create persistent student directory
    saved_student = create_student_directory(
        student
    )

    # Update session data after successful creation
    students.append(saved_student)

    return saved_student


def filter_students(
    students: list,
    status: str,
    search_name: str = ""
) -> list:

    # Normalize search keyword
    search_name = search_name.strip().casefold()

    # Filter by status and student name
    return [
        student
        for student in students
        if student.get("status", "in_progress") == status
        and search_name in student["name"].casefold()
    ]


def get_student_list(students: list) -> list:

    return [
        {
            "姓名": student["name"],
            "专业": student["major"],
            "辅导次数": len(student["tutoring_records"]),
            "成绩单": (
                "已上传"
                if student["documents"]["transcript"]
                else "未上传"
            ),
            "student_code": student.get("student_code"),
            "source": student.get("source"),
        }
        for student in students
    ]


def get_student_by_id(
    students: list,
    student_id: str
) -> dict | None:

    for student in students:

        if student["student_id"] == student_id:

            return student

    return None



# ==========================================
# Update Student Information
# ==========================================

def update_student(
    students: list,
    student_id: str,
    name: str,
    major: str,
    status: str
) -> dict:

    name = name.strip()
    major = major.strip()

    # Validate input
    if not name:
        raise ValueError("学生姓名不能为空。")

    if not major:
        raise ValueError("学生专业不能为空。")

    if status not in [
        "analysing",
        "in_progress",
        "completed"
    ]:
        raise ValueError("无效的辅导状态。")
    # Find student
    student = get_student_by_id(
        students,
        student_id
    )

    if student is None:
        raise ValueError("未找到指定学生。")

    # Prevent manual transitions involving analysing
    if status != student["status"]:

        if (
            student["status"] == "analysing"
            or status == "analysing"
        ):

            raise ValueError(
                "成绩单分析状态只能通过指定业务流程转换。"
            )

    # Prepare updated data
    updated_student = student.copy()

    updated_student["name"] = name
    updated_student["major"] = major
    updated_student["status"] = status

    # Update persistent data
    saved_student = save_student(
        updated_student
    )

    # Update session data after successful save
    student.update(saved_student)

    return student


# ==========================================
# Complete Student Analysis
# ==========================================

def complete_student_analysis(
    students: list,
    student_id: str,
    expected_transcript: dict,
) -> dict:

    # Load latest persistent student data
    student = get_student_by_id(
        load_all_students(),
        student_id
    )

    if student is None:
        raise ValueError("未找到指定学生。")

    # Validate current student status
    if student["status"] != "analysing":
        raise ValueError("只有待分析学生可以执行此操作。")

    # Load saved transcript
    transcript = load_transcript_analysis(
        student
    )

    if transcript is None:
        raise ValueError("请先保存学生成绩单。")

    if transcript != expected_transcript:
        raise ValueError(
            "成绩单内容已发生变化，请刷新页面后重新确认。"
        )

    courses = transcript.get("courses", [])

    if not courses:
        raise ValueError("成绩单中没有课程。")

    # Validate course matching
    unmatched_courses = [
        course
        for course in courses
        if (
            course.get("matching", {}).get("status")
            != "matched"
            or not course.get("course_id")
        )
    ]

    if unmatched_courses:
        raise ValueError(
            f"仍有 {len(unmatched_courses)} 门课程尚未完成匹配。"
        )

    # Validate course classification
    unclassified_courses = [
        course
        for course in courses
        if (
            course.get("classification", {}).get("status")
            != "classified"
        )
    ]

    if unclassified_courses:
        raise ValueError(
            f"仍有 {len(unclassified_courses)} 门课程尚未完成分类。"
        )

    # Validate knowledge base references
    valid_course_ids = {
        course["course_id"]
        for course in load_all_courses()
    }

    missing_references = [
        course
        for course in courses
        if course["course_id"] not in valid_course_ids
    ]

    if missing_references:
        raise ValueError(
            f"存在 {len(missing_references)} 门无效的知识库课程引用。"
        )

    # Prepare status transition
    updated_student = student.copy()

    updated_student["status"] = "in_progress"

    # Save student and move persistent directory
    saved_student = save_student(
        updated_student
    )

    # Update session data
    cached_student = get_student_by_id(
        students,
        student_id
    )

    if cached_student is not None:

        cached_student.update(saved_student)

    else:

        students.append(saved_student)

    return saved_student


# ==========================================
# Delete Student
# ==========================================

def delete_student(
    students: list,
    student_id: str
) -> None:

    student = get_student_by_id(
        students,
        student_id
    )

    if student is None:
        raise ValueError("未找到指定学生。")

    # Move persistent data to deleted directory
    delete_student_directory(student)

    # Remove student from session data
    students.remove(student)


def get_student_overview(student: dict) -> dict:

    records = student.get(
        "tutoring_records",
        []
    )

    # Calculate tutoring count
    tutoring_count = len(records)

    # Extract valid tutoring dates
    tutoring_dates = [
        record["date"]
        for record in records
        if record.get("date")
    ]

    # Get latest tutoring date
    latest_date = (
        max(tutoring_dates)
        if tutoring_dates
        else "—"
    )

    # Get completed stage
    completed_stage = student.get(
        "completed_stage"
    )

    if completed_stage is None:

        completed_stage = (
            "未开始"
            if not records
            else "未记录"
        )

    # Return student overview
    return {
        "student_id": student["student_id"],
        "name": student["name"],
        "major": student["major"],
        "tutoring_count": tutoring_count,
        "latest_tutoring_date": latest_date,
        "completed_stage": completed_stage
    }

# ==========================================
# Sort Students by Latest Tutoring Date
# ==========================================

def sort_students_by_latest_date(students: list) -> list:

    def get_latest_date(student):

        records = student.get("tutoring_records", [])

        dates = [
            record["date"]
            for record in records
            if record.get("date")
        ]

        return max(dates, default="")

    return sorted(
        students,
        key=get_latest_date,
        reverse=True
    )

