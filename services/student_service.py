
from models.student import create_student


def add_student(
    students: list,
    name: str,
    major: str,
    source: str
) -> dict:

    student = create_student(
        name=name,
        major=major,
        source=source
    )

    students.append(student)

    return student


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


def update_student(
    students: list,
    student_id: str,
    name: str,
    major: str,
    status: str
) -> dict:

    # Normalize input
    name = name.strip()
    major = major.strip()

    # Validate input
    if not name:
        raise ValueError("学生姓名不能为空。")

    if not major:
        raise ValueError("学生专业不能为空。")

    if status not in ["in_progress", "completed"]:
        raise ValueError("无效的辅导状态。")

    # Find student
    student = get_student_by_id(
        students,
        student_id
    )

    if student is None:
        raise ValueError("未找到指定学生。")

    # Update editable fields
    student["name"] = name
    student["major"] = major
    student["status"] = status

    return student


def delete_student(
    students: list,
    student_id: str
) -> None:

    # Find student
    student = get_student_by_id(
        students,
        student_id
    )

    if student is None:
        raise ValueError("未找到指定学生。")

    # Remove student profile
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