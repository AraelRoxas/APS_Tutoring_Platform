
from uuid import uuid4


def create_student(
    name: str,
    major: str,
    source: str
) -> dict:

    # Normalize input
    name = name.strip()
    major = major.strip()

    # Validate input
    if not name:
        raise ValueError("学生姓名不能为空。")

    if not major:
        raise ValueError("学生专业不能为空。")

    if source not in ["headquarters", "branch"]:
        raise ValueError("无效的学生来源。")

    # Initialize student profile
    student = {
        "student_id": str(uuid4()),
        "student_code": None,
        "name": name,
        "major": major,
        "source": source,
        "status": "in_progress",
        "completed_stage": None,
        "tutoring_records": [],
        "documents": {
            "transcript": None,
            "tutoring_feedback": [],
            "summary_report": None
        }
    }

    return student
