import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    String,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ApiKey(Base):
    """An API credential. Only a SHA-256 hash of the secret is stored.

    admin keys are global; write and read keys are limited to one project.
    """

    __tablename__ = "api_keys"

    __table_args__ = (
        CheckConstraint(
            "role IN ('admin', 'write', 'read')",
            name="ck_api_key_role",
        ),
        CheckConstraint(
            "(role = 'admin' AND project_id IS NULL) "
            "OR (role <> 'admin' AND project_id IS NOT NULL)",
            name="ck_api_key_scope",
        ),
        CheckConstraint(
            "char_length(key_hash) = 64",
            name="ck_api_key_hash_length",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    name: Mapped[str] = mapped_column(String(150), nullable=False)

    # First characters of the key, safe to display for identification.
    key_prefix: Mapped[str] = mapped_column(String(16), nullable=False)

    key_hash: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        unique=True,
    )

    role: Mapped[str] = mapped_column(String(10), nullable=False)

    project_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    last_used_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
