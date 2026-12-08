import uuid

from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    String,
    Float,
    Integer,
    Numeric,
    DateTime,
    ForeignKey,
    UniqueConstraint,
    CheckConstraint,
    func,
)

from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ExperimentModel(Base):

    __tablename__ = "experiment_models"

    __table_args__ = (
        UniqueConstraint(
            "experiment_id",
            "llm_model_id",
            name="uq_experiment_llm_model",
        ),
        # Target of the evaluation_jobs composite foreign key.
        UniqueConstraint(
            "id",
            "experiment_id",
            name="uq_experiment_model_id_experiment",
        ),
        CheckConstraint(
            "provider IN ('gemini', 'groq', 'ollama')",
            name="ck_experiment_model_provider",
        ),
        CheckConstraint(
            "temperature >= 0 AND temperature <= 2",
            name="ck_experiment_model_temperature",
        ),
        CheckConstraint(
            "max_tokens > 0",
            name="ck_experiment_model_max_tokens",
        ),
        CheckConstraint(
            "timeout_seconds BETWEEN 1 AND 600",
            name="ck_experiment_model_timeout",
        ),
        CheckConstraint(
            "input_cost_per_million >= 0",
            name="ck_experiment_model_input_cost",
        ),
        CheckConstraint(
            "output_cost_per_million >= 0",
            name="ck_experiment_model_output_cost",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    experiment_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("experiments.id", ondelete="CASCADE"),
        nullable=False,
    )

    llm_model_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("llm_models.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    model_name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    provider: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    model_identifier: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    temperature: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )

    max_tokens: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    timeout_seconds: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    input_cost_per_million: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 6),
        nullable=True,
    )

    output_cost_per_million: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 6),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )