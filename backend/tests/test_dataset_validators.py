import pytest

from app.core.exceptions import DatasetValidationError

from app.datasets.validators import (
    validate_test_cases,
    validate_file_size,
    MAX_FILE_SIZE,
    MAX_TEST_CASES,
)


def test_valid_test_case():

    records = [
        {
            "input": "What is SQL?",
            "expected_output": "Structured Query Language",
        }
    ]

    cases = validate_test_cases(records)

    assert len(cases) == 1
    assert cases[0].context is None
    assert cases[0].metadata is None


def test_whitespace_normalization():

    cases = validate_test_cases([
        {
            "input": "  Question  ",
            "expected_output": "  Answer  ",
        }
    ])

    assert cases[0].input == "Question"
    assert cases[0].expected_output == "Answer"


def test_valid_metadata():

    cases = validate_test_cases([
        {
            "input": "Question",
            "expected_output": "Answer",
            "metadata": {
                "difficulty": "easy",
                "score": 1,
            },
        }
    ])

    assert cases[0].metadata["difficulty"] == "easy"


@pytest.mark.parametrize(
    "record",
    [
        {},
        {"input": "Question"},
        {"input": "", "expected_output": "Answer"},
        {"input": "   ", "expected_output": "Answer"},
        {"input": "Question", "expected_output": ""},
        {
            "input": "Question",
            "expected_output": "Answer",
            "metadata": "invalid",
        },
        {
            "input": "Question",
            "expected_output": "Answer",
            "unknown_field": True,
        },
        {
            "input": "x" * 20001,
            "expected_output": "Answer",
        },
        {
            "input": "Question",
            "expected_output": "Answer",
            "category": "x" * 101,
        },
        {
            "input": "Question\x00",
            "expected_output": "Answer",
        },
        {
            "input": "Question",
            "expected_output": "Answer",
            "metadata": {"score": float("nan")},
        },
    ],
)
def test_invalid_test_case(record):

    with pytest.raises(DatasetValidationError):

        validate_test_cases([record])


def test_empty_dataset():

    with pytest.raises(DatasetValidationError):

        validate_test_cases([])


def test_file_size_limit():

    with pytest.raises(DatasetValidationError):

        validate_file_size(
            b"x" * (MAX_FILE_SIZE + 1)
        )


def test_valid_file_size():

    validate_file_size(b"valid content")


def test_test_case_count_limit():

    with pytest.raises(DatasetValidationError):

        validate_test_cases(
            [{}] * (MAX_TEST_CASES + 1)
        )