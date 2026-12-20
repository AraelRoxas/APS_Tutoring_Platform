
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
            value for value in [primary, secondary]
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
        return ""

    return f"{value:.1%}"


# ==========================================
# Create Transcript Table
# ==========================================

def get_transcript_table(transcript: dict) -> list:

    courses = transcript.get("courses", [])

    table = []

    for course in courses:

        table.append({

            "Course No.": course.get("course_no"),

            "Course Name": course.get("course_name"),

            "Grade": (
                str(course["grade"])
                if course.get("grade") is not None
                else ""
            ),

            "Course Category": format_course_category(
                course.get("course_category")
            ),

            "Course Tags": format_list(
                course.get("course_tags")
            ),

            "Knowledge Domain": format_list(
                course.get("knowledge_domains")
            ),

            "Course Commonality": format_commonality(
                course.get("course_commonality")
            ),

            "Course Introduction": (
                course.get("course_introduction") or ""
            ),

            "Mind Map": (
                "Available"
                if course.get("mind_map")
                else ""
            )
        })

    return table


# ==========================================
# Calculate Transcript Statistics
# ==========================================

def get_transcript_statistics(transcript: dict) -> dict:

    courses = transcript.get("courses", [])

    total_courses = len(courses)

    classified_courses = sum(
        1 for course in courses
        if course.get("course_category")
    )

    classification_progress = (
        classified_courses / total_courses
        if total_courses > 0
        else 0
    )

    return {
        "total_courses": total_courses,
        "classified_courses": classified_courses,
        "classification_progress": classification_progress
    }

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

# ==========================================
# Create Standard Course Object
# ==========================================

def create_course(
    course_no: int,
    course_name: str,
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