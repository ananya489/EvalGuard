import pytest

from app.datasets.parsers import parse_dataset
from app.core.exceptions import DatasetParsingError


def test_valid_csv_dataset():

    content = (
        b"input,expected_output\n"
        b"What is TCP?,Transmission Control Protocol\n"
    )

    source_format, records = parse_dataset(
        "dataset.csv", content
    )

    assert source_format == "csv"
    assert len(records) == 1
    assert records[0]["input"] == "What is TCP?"


def test_valid_json_dataset():

    content = b"""
    [
        {
            "input": "What is TCP?",
            "expected_output": "Transmission Control Protocol"
        }
    ]
    """

    source_format, records = parse_dataset(
        "dataset.json", content
    )

    assert source_format == "json"
    assert len(records) == 1


@pytest.mark.parametrize(
    "filename,content",
    [
        ("dataset.pdf", b"invalid"),
        ("dataset.csv", b""),
        ("dataset.json", b""),
        ("dataset.json", b"{invalid json}"),
        ("dataset.json", b"[]"),
        ("dataset.json", b"{}"),
        ("dataset.json", b"[123]"),
        ("dataset.csv", b"input\nQuestion"),
        ("dataset.csv", b"input,expected_output\n"),
        (
            "dataset.csv",
            b"input,input,expected_output\nA,B,C"
        ),
        (
            "dataset.csv",
            b"input,expected_output,unknown\nA,B,C"
        ),
        (
            "dataset.csv",
            b"input,expected_output\nA,B,C"
        ),
        (
            "dataset.json",
            b'[{"input":"A","input":"B"}]'
        ),
        ("dataset.json", b"\xff\xfe"),
    ],
)
def test_invalid_dataset(filename, content):

    with pytest.raises(DatasetParsingError):

        parse_dataset(filename, content)


def test_csv_json_equivalence():

    csv_content = (
        b"input,expected_output\n"
        b"Question,Answer\n"
    )

    json_content = (
        b'[{"input":"Question",'
        b'"expected_output":"Answer"}]'
    )

    _, csv_records = parse_dataset(
        "dataset.csv", csv_content
    )

    _, json_records = parse_dataset(
        "dataset.json", json_content
    )

    assert csv_records == json_records