import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    true,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class LLMModel(Base):

    __tablename__ = "llm_models"

    __table_args__ = (
        UniqueConstraint(
            "provider",
            "model_identifier",
            name="uq_llm_model_provider_identifier",
        ),
        CheckConstraint(
            "provider IN ('gemini', 'groq', 'ollama')",
            name="ck_llm_model_provider",
        ),
        CheckConstraint(
            "default_temperature >= 0 "
            "AND default_temperature <= 2",
            name="ck_llm_model_temperature",
        ),
        CheckConstraint(
            "default_max_tokens > 0",
            name="ck_llm_model_max_tokens",
        ),
        CheckConstraint(
            "timeout_seconds > 0",
            name="ck_llm_model_timeout",
        ),
        CheckConstraint(
            "input_cost_per_million >= 0",
            name="ck_llm_model_input_cost",
        ),
        CheckConstraint(
            "output_cost_per_million >= 0",
            name="ck_llm_model_output_cost",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    name: Mapped[str] = mapped_column(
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

    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    default_temperature: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        default=0.2,
        server_default="0.2",
    )

    default_max_tokens: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1024,
        server_default="1024",
    )

    timeout_seconds: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=60,
        server_default="60",
    )

    input_cost_per_million: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 6),
        nullable=True,
    )

    output_cost_per_million: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 6),
        nullable=True,
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=true(),
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )