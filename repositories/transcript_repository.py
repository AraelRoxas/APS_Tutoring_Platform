
import json

from pathlib import Path
from repositories.student_repository import (
    write_student_json
)


TRANSCRIPT_FILENAME = "transcript_analysis.json"


# ==========================================
# Get Transcript File Path
# ==========================================

def get_transcript_path(student: dict) -> Path:

    folder_path = student.get("folder_path")

    if not folder_path:

        raise ValueError(
            "Student folder path is missing."
        )

    student_dir = Path(folder_path)

    if not student_dir.is_dir():

        raise FileNotFoundError(
            "Student directory does not exist."
        )

    return student_dir / TRANSCRIPT_FILENAME


# ==========================================
# Load Transcript Analysis
# ==========================================

def load_transcript_analysis(student: dict) -> dict | None:

    transcript_path = get_transcript_path(student)

    # Return None if no transcript exists
    if not transcript_path.is_file():

        return None

    with transcript_path.open(
        "r",
        encoding="utf-8"
    ) as file:

        transcript = json.load(file)

    # Validate transcript structure
    if not isinstance(transcript, dict):

        raise ValueError(
            "Invalid transcript data."
        )

    # Validate student identity
    if transcript.get("student_id") != student["student_id"]:

        raise ValueError(
            "Transcript student ID does not match."
        )

    if not isinstance(transcript.get("courses"), list):

        raise ValueError(
            "Invalid course list."
        )

    return transcript

# ==========================================
# Save Transcript Analysis
# ==========================================

def save_transcript_analysis(
    student: dict,
    transcript: dict
) -> None:

    transcript_path = get_transcript_path(student)

    # Validate student identity
    if transcript.get("student_id") != student["student_id"]:

        raise ValueError(
            "Transcript student ID does not match."
        )

    # Validate course list
    if not isinstance(transcript.get("courses"), list):

        raise ValueError("Invalid course list.")

    # Save transcript data atomically
    write_student_json(
        transcript_path,
        transcript
    )