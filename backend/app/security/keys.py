"""API key generation, hashing and lifecycle.

Keys are 256-bit random tokens, so a fast SHA-256 hash is sufficient for
storage (unlike passwords, they cannot be guessed from a dictionary).
The plaintext key is returned exactly once, at creation.
"""

import hashlib
import secrets
import uuid

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, ResourceNotFoundError
from app.models.api_key import ApiKey
from app.models.project import Project
from app.services.activity import record_event


KEY_PREFIX = "eg_"
DISPLAY_PREFIX_LENGTH = 11
TOUCH_INTERVAL = timedelta(seconds=60)

Role = str  # 'admin' | 'write' | 'read'


def generate_key() -> str:
    return KEY_PREFIX + secrets.token_urlsafe(32)


def hash_key(key: str) -> str:
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Principal:
    """The caller behind a request."""

    key_id: uuid.UUID | None
    name: str
    role: Role
    project_id: uuid.UUID | None

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"

    def can_access(self, project_id: uuid.UUID) -> bool:
        return self.is_admin or self.project_id == project_id


# Used when AUTH_ENABLED=false (local development only).
DEV_PRINCIPAL = Principal(key_id=None, name="auth-disabled", role="admin", project_id=None)


class ApiKeyCreate(BaseModel):

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str = Field(min_length=3, max_length=150)
    role: str = Field(pattern="^(admin|write|read)$")
    project_id: uuid.UUID | None = None
    expires_in_days: int | None = Field(default=None, ge=1, le=3650)

    @model_validator(mode="after")
    def scope(self) -> "ApiKeyCreate":
        if self.role == "admin" and self.project_id is not None:
            raise ValueError("admin keys are global and cannot have a project")
        if self.role != "admin" and self.project_id is None:
            raise ValueError("write and read keys require a project_id")
        return self


class ApiKeyResponse(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    key_prefix: str
    role: str
    project_id: uuid.UUID | None
    created_at: datetime
    expires_at: datetime | None
    last_used_at: datetime | None
    revoked_at: datetime | None


class ApiKeyCreated(ApiKeyResponse):
    """Creation response: the only time the plaintext key is returned."""

    key: str


class ApiKeyService:

    def __init__(self, db: Session) -> None:
        self.db = db

    def create(self, data: ApiKeyCreate, actor: Principal | None = None) -> ApiKeyCreated:

        try:
            if data.project_id is not None and self.db.get(Project, data.project_id) is None:
                raise ResourceNotFoundError("Project not found")

            key = generate_key()
            row = ApiKey(
                name=data.name,
                key_prefix=key[:DISPLAY_PREFIX_LENGTH],
                key_hash=hash_key(key),
                role=data.role,
                project_id=data.project_id,
                expires_at=(
                    datetime.now(timezone.utc) + timedelta(days=data.expires_in_days)
                    if data.expires_in_days else None
                ),
            )
            self.db.add(row)
            self.db.flush()
            self.db.refresh(row)

            record_event(
                self.db, event_type="auth", action="api_key_created",
                resource_type="api_key", resource_id=row.id, project_id=row.project_id,
                message=f'API key "{row.name}" ({row.role}) created',
                details={"key_prefix": row.key_prefix, "created_by": actor.name if actor else "cli"},
            )

            self.db.commit()

            return ApiKeyCreated(**ApiKeyResponse.model_validate(row).model_dump(), key=key)

        except Exception:
            self.db.rollback()
            raise

    def list(self, project_id: uuid.UUID | None = None) -> list[ApiKeyResponse]:

        statement = select(ApiKey).order_by(ApiKey.created_at, ApiKey.id)

        if project_id is not None:
            statement = statement.where(ApiKey.project_id == project_id)

        return [ApiKeyResponse.model_validate(row) for row in self.db.scalars(statement)]

    def revoke(self, key_id: uuid.UUID, actor: Principal) -> ApiKeyResponse:

        try:
            row = self.db.get(ApiKey, key_id)

            if row is None:
                raise ResourceNotFoundError("API key not found")

            if row.id == actor.key_id:
                raise ConflictError("A key cannot revoke itself")

            if row.revoked_at is None:
                row.revoked_at = datetime.now(timezone.utc)
                record_event(
                    self.db, event_type="auth", action="api_key_revoked",
                    severity="warning", resource_type="api_key", resource_id=row.id,
                    project_id=row.project_id,
                    message=f'API key "{row.name}" revoked',
                    details={"key_prefix": row.key_prefix, "revoked_by": actor.name},
                )

            self.db.flush()
            self.db.refresh(row)
            self.db.commit()

            return ApiKeyResponse.model_validate(row)

        except Exception:
            self.db.rollback()
            raise

    def authenticate(self, key: str) -> Principal | None:
        """Return the principal for a valid, unrevoked, unexpired key."""

        row = self.db.scalars(
            select(ApiKey).where(ApiKey.key_hash == hash_key(key))
        ).one_or_none()

        now = datetime.now(timezone.utc)

        if row is None or row.revoked_at is not None:
            return None
        if row.expires_at is not None and row.expires_at <= now:
            return None

        if row.last_used_at is None or now - row.last_used_at >= TOUCH_INTERVAL:
            self.db.execute(
                update(ApiKey).where(ApiKey.id == row.id).values(last_used_at=now)
            )
            self.db.commit()

        return Principal(key_id=row.id, name=row.name, role=row.role, project_id=row.project_id)
