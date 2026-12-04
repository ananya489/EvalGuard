import csv
import io
import json

from pathlib import Path
from typing import Any, Literal

from app.core.exceptions import DatasetParsingError


SUPPORTED_FORMATS = {".csv", ".json"}

REQUIRED_FIELDS = {
    "input",
    "expected_output",
}

OPTIONAL_FIELDS = {
    "context",
    "category",
    "metadata",
}

ALLOWED_FIELDS = REQUIRED_FIELDS | OPTIONAL_FIELDS


def detect_file_format(
    filename: str,
) -> Literal["csv", "json"]:

    extension = Path(filename).suffix.lower()

    if extension not in SUPPORTED_FORMATS:
        raise DatasetParsingError(
            "Unsupported file format. "
            "Only CSV and JSON files are allowed."
        )

    return "csv" if extension == ".csv" else "json"


def decode_file(content: bytes) -> str:

    if not content:
        raise DatasetParsingError(
            "Uploaded file is empty."
        )

    try:
        text = content.decode("utf-8-sig")

    except UnicodeDecodeError as exc:
        raise DatasetParsingError(
            "File must use UTF-8 encoding."
        ) from exc

    if not text.strip():
        raise DatasetParsingError(
            "Uploaded file is empty."
        )

    return text


def reject_json_constant(value: str):

    raise DatasetParsingError(
        f"Invalid JSON constant: {value}"
    )


def reject_duplicate_keys(pairs):

    result = {}

    for key, value in pairs:

        if key in result:
            raise DatasetParsingError(
                f"Duplicate JSON key: {key}"
            )

        result[key] = value

    return result


def parse_json_value(text: str) -> Any:

    return json.loads(
        text,
        parse_constant=reject_json_constant,
        object_pairs_hook=reject_duplicate_keys,
    )


def parse_json(
    text: str,
) -> list[dict[str, Any]]:

    try:
        data = parse_json_value(text)

    except (json.JSONDecodeError, RecursionError) as exc:
        raise DatasetParsingError(
            "Invalid JSON file."
        ) from exc

    if not isinstance(data, list):
        raise DatasetParsingError(
            "JSON dataset must contain a list of objects."
        )

    if not data:
        raise DatasetParsingError(
            "Dataset contains no test cases."
        )

    for position, record in enumerate(data, start=1):

        if not isinstance(record, dict):
            raise DatasetParsingError(
                f"Test case {position} must be an object."
            )

    return data


def parse_csv(
    text: str,
) -> list[dict[str, Any]]:

    try:
        reader = csv.DictReader(
            io.StringIO(text, newline=""),
            strict=True,
        )

        if not reader.fieldnames:
            raise DatasetParsingError(
                "CSV file has no headers."
            )

        headers = [
            field.strip()
            for field in reader.fieldnames
        ]

        if len(headers) != len(set(headers)):
            raise DatasetParsingError(
                "CSV contains duplicate column names."
            )

        missing_fields = REQUIRED_FIELDS - set(headers)

        if missing_fields:
            raise DatasetParsingError(
                "Missing required CSV columns: "
                + ", ".join(sorted(missing_fields))
            )

        unknown_fields = set(headers) - ALLOWED_FIELDS

        if unknown_fields:
            raise DatasetParsingError(
                "Unknown CSV columns: "
                + ", ".join(sorted(unknown_fields))
            )

        reader.fieldnames = headers

        records = []

        for position, row in enumerate(reader, start=1):

            if None in row or any(
                value is None for value in row.values()
            ):
                raise DatasetParsingError(
                    f"Incorrect column count in record {position}."
                )

            record = dict(row)

            for field in OPTIONAL_FIELDS:

                if field in record and not record[field].strip():
                    record[field] = None

            if record.get("metadata") is not None:

                try:
                    record["metadata"] = parse_json_value(
                        record["metadata"]
                    )

                except (
                    json.JSONDecodeError,
                    RecursionError,
                    DatasetParsingError,
                ) as exc:
                    raise DatasetParsingError(
                        f"Invalid metadata JSON in record {position}."
                    ) from exc

            records.append(record)

        if not records:
            raise DatasetParsingError(
                "Dataset contains no test cases."
            )

        return records

    except csv.Error as exc:
        raise DatasetParsingError(
            "Invalid CSV file."
        ) from exc


def parse_dataset(
    filename: str,
    content: bytes,
) -> tuple[
    Literal["csv", "json"],
    list[dict[str, Any]],
]:

    source_format = detect_file_format(filename)

    text = decode_file(content)

    if source_format == "csv":
        records = parse_csv(text)

    else:
        records = parse_json(text)

    return source_format, records