import hashlib
import json

from app.schemas.test_case import TestCaseCreate


def generate_dataset_checksum(
    test_cases: list[TestCaseCreate],
) -> str:

    normalized_records = [
        test_case.model_dump(mode="json")
        for test_case in test_cases
    ]

    canonical_data = json.dumps(
        normalized_records,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )

    checksum = hashlib.sha256(
        canonical_data.encode("utf-8")
    ).hexdigest()

    return checksum