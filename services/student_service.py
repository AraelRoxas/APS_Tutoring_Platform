
from models.student import create_student
from repositories.student_repository import (
    save_student,
    delete_student_directory
)
from repositories.student_repository import (
    create_student_directory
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

# ==========================================
# Create Empty Transcript
# ==========================================

def create_empty_transcript(student: dict) -> dict:

    return {
        "schema_version": "1.0",
        "student_id": student["student_id"],
        "student_code": student["student_code"],
        "major": student["major"],
        "course_count": 0,
        "courses": []
    }

# ==========================================
# Create Course Object
# ==========================================

def create_course(
    course_no,
    course_name,
    grade
) -> dict:

    return {
        "course_no": course_no,
        "course_name": course_name,
        "grade": grade,
        "course_category": None,
        "course_tags": [],
        "knowledge_domains": [],
        "course_commonality": None,
        "course_introduction": None,
        "mind_map": []
    }

# ==========================================
# Update Transcript Courses
# ==========================================

def update_transcript_courses(
    transcript: dict,
    edited_rows: list
) -> dict:

    original_courses = {
        course["course_no"]: course
        for course in transcript.get("courses", [])
    }

    updated_courses = []

    for row in edited_rows:

        raw_name = row.get("Course Name")

        course_name = (
            str(raw_name).strip()
            if raw_name is not None
            else ""
        )

        raw_grade = row.get("Grade")

        grade = (
            str(raw_grade).strip()
            if raw_grade is not None
            else ""
        )

        # Ignore completely empty rows
        if not course_name and not grade:
            continue

        if not course_name:

            raise ValueError(
                "课程名称不能为空。"
            )

        # Normalize grade
        if not grade:

            grade = None

        else:

            try:

                numeric_grade = float(grade)

                if numeric_grade.is_integer():
                    grade = int(numeric_grade)
                elif grade.lower() not in (
                    "nan", "inf", "-inf",
                    "infinity", "-infinity"
                ):
                    grade = numeric_grade

            except ValueError:

                pass

        # Find the original course
        original_no = row.get("Course No.")

        original_course = original_courses.get(
            original_no
        )

        # Preserve existing analysis if the name is unchanged
        if (
            original_course
            and original_course["course_name"] == course_name
        ):

            course = original_course.copy()

            course["grade"] = grade

        else:

            # Initialize new or renamed courses
            course = create_course(
                course_no=0,
                course_name=course_name,
                grade=grade
            )

        # Regenerate continuous course numbers
        course["course_no"] = len(updated_courses) + 1

        updated_courses.append(course)

    updated_transcript = transcript.copy()

    updated_transcript["courses"] = updated_courses

    updated_transcript["course_count"] = len(
        updated_courses
    )

    return updated_transcript