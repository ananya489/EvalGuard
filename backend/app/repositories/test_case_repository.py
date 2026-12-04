import uuid

from sqlalchemy import select, func, insert
from sqlalchemy.orm import Session

from app.models.test_case import TestCase
from app.schemas.test_case import TestCaseCreate


class TestCaseRepository:

    def __init__(self, db: Session):
        self.db = db

    def bulk_create(
        self,
        dataset_version_id: uuid.UUID,
        test_cases: list[TestCaseCreate],
    ) -> int:

        records = []

        for position, test_case in enumerate(
            test_cases,
            start=1,
        ):

            records.append({
                "id": uuid.uuid4(),
                "dataset_version_id": dataset_version_id,
                "input": test_case.input,
                "expected_output": test_case.expected_output,
                "context": test_case.context,
                "category": test_case.category,
                "metadata_": test_case.metadata,
                "position": position,
            })

        if not records:
            return 0

        self.db.execute(
            insert(TestCase),
            records,
        )

        self.db.flush()

        return len(records)

    def get_by_id(
        self,
        test_case_id: uuid.UUID,
    ) -> TestCase | None:

        return self.db.get(
            TestCase,
            test_case_id,
        )

    def get_all_by_version(
        self,
        dataset_version_id: uuid.UUID,
        limit: int = 100,
        offset: int = 0,
    ) -> list[TestCase]:

        statement = (
            select(TestCase)
            .where(
                TestCase.dataset_version_id
                == dataset_version_id
            )
            .order_by(
                TestCase.position.asc(),
                TestCase.id.asc(),
            )
            .offset(offset)
            .limit(limit)
        )

        return list(
            self.db.scalars(statement).all()
        )

    def count_by_version(
        self,
        dataset_version_id: uuid.UUID,
    ) -> int:

        statement = (
            select(func.count())
            .select_from(TestCase)
            .where(
                TestCase.dataset_version_id
                == dataset_version_id
            )
        )

        return self.db.scalar(statement) or 0