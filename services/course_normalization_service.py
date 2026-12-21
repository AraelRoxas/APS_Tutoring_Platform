
import re
import unicodedata


# ==========================================
# Character Translation Rules
# ==========================================

CHARACTER_TRANSLATION = str.maketrans({

    # Normalize brackets
    "（": "(",
    "）": ")",

    # Normalize hyphens
    "‐": "-",
    "‑": "-",
    "–": "-",
    "—": "-",

    # Normalize slash
    "／": "/",

    # Remove invisible formatting characters
    "\u200b": None,
    "\u200c": None,
    "\u200d": None,
    "\u2060": None,
    "\ufeff": None
})


# ==========================================
# Normalize Course Name
# ==========================================

def normalize_course_name(
    course_name: str | None
) -> str:

    """
    Normalize a course name for readable display.

    Preserve semantic information, including
    course sequences, technical versions,
    punctuation and course attributes.
    """

    if course_name is None:

        return ""

    if not isinstance(course_name, str):

        raise TypeError(
            "Course name must be a string."
        )

    # Step 1: Unicode normalization
    normalized_name = unicodedata.normalize(
        "NFKC",
        course_name
    )

    # Step 2: Character normalization
    normalized_name = normalized_name.translate(
        CHARACTER_TRANSLATION
    )

    # Step 3: Normalize whitespace
    normalized_name = re.sub(
        r"\s+",
        " ",
        normalized_name
    )

    # Step 4: Remove leading and trailing spaces
    normalized_name = normalized_name.strip()

    return normalized_name


# ==========================================
# Generate Course Matching Key
# ==========================================

def generate_matching_key(
    course_name: str | None
) -> str:

    """
    Generate a case-insensitive and
    whitespace-independent matching key.
    """

    normalized_name = normalize_course_name(
        course_name
    )

    # Normalize letter case
    matching_key = normalized_name.casefold()

    # Remove whitespace for matching
    matching_key = re.sub(
        r"\s+",
        "",
        matching_key
    )

    return matching_key


# ==========================================
# Analyze Course Normalization
# ==========================================

def analyze_course_normalization(
    course_name: str | None
) -> dict:

    """
    Return structured normalization results.
    """

    normalized_name = normalize_course_name(
        course_name
    )

    matching_key = generate_matching_key(
        normalized_name
    )

    return {

        "original_name": course_name,

        "normalized_name": normalized_name,

        "matching_key": matching_key,

        "is_changed": (
            course_name != normalized_name
        )
    }


# ==========================================
# Batch Course Normalization
# ==========================================

def normalize_course_names(
    course_names: list[str]
) -> list[dict]:

    """
    Normalize a list of course names.
    """

    if not isinstance(course_names, list):

        raise TypeError(
            "Course names must be provided as a list."
        )

    return [

        analyze_course_normalization(course_name)

        for course_name in course_names
    ]
