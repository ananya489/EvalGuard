from app.datasets.parsers import parse_dataset

from app.datasets.validators import validate_test_cases

from app.datasets.checksum import generate_dataset_checksum


def checksum(records):

    return generate_dataset_checksum(
        validate_test_cases(records)
    )


def test_checksum_length():

    result = checksum([
        {
            "input": "Question",
            "expected_output": "Answer",
        }
    ])

    assert len(result) == 64
    assert all(c in "0123456789abcdef" for c in result)


def test_deterministic_checksum():

    records = [
        {
            "input": "Question",
            "expected_output": "Answer",
        }
    ]

    assert checksum(records) == checksum(records)


def test_changed_content_changes_checksum():

    original = [
        {
            "input": "Question",
            "expected_output": "Answer",
        }
    ]

    modified = [
        {
            "input": "Question",
            "expected_output": "Different answer",
        }
    ]

    assert checksum(original) != checksum(modified)


def test_dictionary_key_order():

    first = [
        {
            "input": "Question",
            "expected_output": "Answer",
        }
    ]

    second = [
        {
            "expected_output": "Answer",
            "input": "Question",
        }
    ]

    assert checksum(first) == checksum(second)


def test_record_order_changes_checksum():

    records = [
        {"input": "Q1", "expected_output": "A1"},
        {"input": "Q2", "expected_output": "A2"},
    ]

    assert checksum(records) != checksum(
        list(reversed(records))
    )


def test_csv_json_checksum_equivalence():

    _, csv_records = parse_dataset(
        "dataset.csv",
        b"input,expected_output\nQuestion,Answer\n",
    )

    _, json_records = parse_dataset(
        "dataset.json",
        b'[{"input":"Question","expected_output":"Answer"}]',
    )

    assert checksum(csv_records) == checksum(json_records)


def test_metadata_changes_checksum():

    original = [
        {
            "input": "Question",
            "expected_output": "Answer",
        }
    ]

    modified = [
        {
            "input": "Question",
            "expected_output": "Answer",
            "metadata": {"difficulty": "easy"},
        }
    ]

    assert checksum(original) != checksum(modified)