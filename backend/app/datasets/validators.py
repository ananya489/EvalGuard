import json

from typing import Any

from pydantic import ValidationError

from app.core.exceptions import DatasetValidationError
from app.schemas.test_case import TestCaseCreate


MAX_TEST_CASES = 10000
MAX_FILE_SIZE = 10 * 1024 * 1024


def validate_file_size(content: bytes) -> None:

    if len(content) > MAX_FILE_SIZE:
        raise DatasetValidationError(
            "Dataset file size must not exceed 10 MB."
        )


def validate_test_case_count(
    records: list[dict[str, Any]],
) -> None:

    if not records:
        raise DatasetValidationError(
            "Dataset must contain at least one test case."
        )

    if len(records) > MAX_TEST_CASES:
        raise DatasetValidationError(
            f"Dataset cannot contain more than "
            f"{MAX_TEST_CASES} test cases."
        )


def validate_test_cases(
    records: list[dict[str, Any]],
) -> list[TestCaseCreate]:

    validate_test_case_count(records)

    validated_cases = []

    for position, record in enumerate(records, start=1):

        try:
            test_case = TestCaseCreate.model_validate(record)

        except ValidationError as exc:

            errors = []

            for error in exc.errors():

                field = ".".join(
                    str(part) for part in error["loc"]
                )

                errors.append(
                    f"{field}: {error['msg']}"
                )

            raise DatasetValidationError(
                f"Test case {position}: "
                + "; ".join(errors)
            ) from exc

        try:
            serialized = json.dumps(
                test_case.model_dump(mode="python"),
                ensure_ascii=False,
                allow_nan=False,
            )

            serialized.encode("utf-8")

            if "\x00" in serialized or "\\u0000" in serialized:
                # Check actual decoded values below.
                validate_text_values(
                    test_case.model_dump(mode="python")
                )

        except (
            ValueError,
            TypeError,
            UnicodeError,
            RecursionError,
        ) as exc:

            raise DatasetValidationError(
                f"Test case {position} contains "
                "invalid JSON or text values."
            ) from exc

        validated_cases.append(test_case)

    return validated_cases


def validate_text_values(value: Any) -> None:

    if isinstance(value, str):
        if "\x00" in value:
            raise ValueError("Null characters are not allowed.")

    elif isinstance(value, dict):
        for key, item in value.items():
            validate_text_values(key)
            validate_text_values(item)

    elif isinstance(value, list):
        for item in value:
            validate_text_values(item)