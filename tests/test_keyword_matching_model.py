
import pytest

from models.transcript import (
    create_transcript_course,
    validate_transcript_course,
    MATCHING_METHODS
)


def create_test_course():

    return create_transcript_course(
        course_no=1,
        course_name="篮球运动基础",
        grade=85
    )


# ==========================================
# Keyword Rule Method
# ==========================================

def test_keyword_rule_method_exists():

    assert "keyword_rule" in MATCHING_METHODS


# ==========================================
# Keyword Rule Review Required
# ==========================================

def test_keyword_rule_review_required():

    course = create_test_course()

    course["matching"] = {
        "status": "review_required",
        "method": "keyword_rule"
    }

    course["course_id"] = None

    validate_transcript_course(course)


# ==========================================
# Keyword Rule Automatically Matched
# ==========================================

def test_keyword_rule_matched():

    course = create_test_course()

    course["course_id"] = "C000100"

    course["matching"] = {
        "status": "matched",
        "method": "keyword_rule"
    }

    validate_transcript_course(course)


# ==========================================
# Matched Without Course ID
# ==========================================

def test_keyword_rule_matched_without_id():

    course = create_test_course()

    course["matching"] = {
        "status": "matched",
        "method": "keyword_rule"
    }

    with pytest.raises(ValueError):

        validate_transcript_course(course)


# ==========================================
# Review Required With Course ID
# ==========================================

def test_keyword_rule_review_with_id():

    course = create_test_course()

    course["course_id"] = "C000100"

    course["matching"] = {
        "status": "review_required",
        "method": "keyword_rule"
    }

    with pytest.raises(ValueError):

        validate_transcript_course(course)


# ==========================================
# Unmatched With Keyword Rule Method
# ==========================================

def test_unmatched_with_keyword_rule():

    course = create_test_course()

    course["matching"] = {
        "status": "unmatched",
        "method": "keyword_rule"
    }

    with pytest.raises(ValueError):

        validate_transcript_course(course)


# ==========================================
# Existing Matching Methods Compatibility
# ==========================================

@pytest.mark.parametrize(
    "method",
    [
        "canonical",
        "verified_alias",
        "sequence_cleaned",
        "manual"
    ]
)
def test_existing_matching_methods(method):

    course = create_test_course()

    course["course_id"] = "C000100"

    course["matching"] = {
        "status": "matched",
        "method": method
    }

    validate_transcript_course(course)


# ==========================================
# Original Course Information
# ==========================================

def test_original_course_information():

    course = create_test_course()

    course["course_id"] = "C000100"

    course["matching"] = {
        "status": "matched",
        "method": "keyword_rule"
    }

    validate_transcript_course(course)

    assert course["course_no"] == 1
    assert course["course_name"] == "篮球运动基础"
    assert course["grade"] == 85
