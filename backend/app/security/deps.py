"""FastAPI dependencies: authenticate the caller, then authorize the route.

Rules for non-admin keys (admin keys may do everything):
  * /api-keys, POST /projects, DELETE /projects/{id} and model registry
    changes are admin-only.
  * Global reads (project list, model registry, activity, baselines,
    quality gates, /auth/me) are allowed; list endpoints filter to the
    key's project.
  * Everything else is resolved to a project from its path (project,
    dataset, experiment or gate id) and must match the key's project.
  * read keys cannot change anything (gate checks are allowed).
"""

import uuid

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import AppException
from app.db.session import get_db
from app.models.dataset import Dataset
from app.models.experiment import Experiment
from app.models.project import Project
from app.models.quality import QualityGate
from app.security.keys import DEV_PRINCIPAL, ApiKeyService, Principal


class AuthenticationError(AppException):
    def __init__(self, message: str = "A valid API key is required"):
        super().__init__(message=message, status_code=401, code="AUTHENTICATION_REQUIRED")


class PermissionDeniedError(AppException):
    def __init__(self, message: str = "This API key is not allowed to perform this action"):
        super().__init__(message=message, status_code=403, code="PERMISSION_DENIED")


ADMIN_ONLY = {("POST", "/projects"), ("DELETE", "/projects/{project_id}")}
GLOBAL_READS = {
    "/projects", "/models", "/models/{model_id}", "/activity",
    "/baselines", "/quality-gates", "/auth/me", "/datasets", "/experiments",
}
READ_KEY_POSTS = {"/experiments/{experiment_id}/gate-check"}
READ_METHODS = {"GET", "HEAD", "OPTIONS"}

# Path parameter -> (model, attribute holding the project id)
RESOLVERS = [
    ("project_id", Project, "id"),
    ("dataset_id", Dataset, "project_id"),
    ("experiment_id", Experiment, "project_id"),
    ("gate_id", QualityGate, "project_id"),
]


def _extract_key(request: Request) -> str | None:

    header = request.headers.get("authorization", "")

    if header.lower().startswith("bearer "):
        return header[7:].strip() or None

    return request.headers.get("x-api-key") or None


def get_principal(request: Request, db: Session = Depends(get_db)) -> Principal:

    if not settings.AUTH_ENABLED:
        return DEV_PRINCIPAL

    key = _extract_key(request)

    if not key:
        raise AuthenticationError()

    principal = ApiKeyService(db).authenticate(key)

    if principal is None:
        raise AuthenticationError("API key is invalid, expired or revoked")

    return principal


def _route_template(request: Request) -> str:

    route = request.scope.get("route")
    path = getattr(route, "path", request.url.path)

    return path.removeprefix(settings.API_V1_PREFIX)


def _resolve_project(request: Request, db: Session) -> uuid.UUID | None:

    for param, model, attribute in RESOLVERS:

        raw = request.path_params.get(param)

        if raw is None:
            continue

        try:
            row = db.get(model, uuid.UUID(str(raw)))
        except ValueError:
            return None  # the endpoint rejects the malformed id with 422

        return getattr(row, attribute) if row is not None else None

    baseline = request.query_params.get("baseline_id")

    if baseline:
        try:
            row = db.get(Experiment, uuid.UUID(baseline))
        except ValueError:
            return None
        return row.project_id if row is not None else None

    return None


def authorize_request(
    request: Request,
    principal: Principal = Depends(get_principal),
    db: Session = Depends(get_db),
) -> Principal:

    if principal.is_admin:
        return principal

    method = request.method
    template = _route_template(request)
    is_read = method in READ_METHODS

    admin_only = (
        template.startswith("/api-keys")
        or (method, template) in ADMIN_ONLY
        or (template.startswith("/models") and not is_read)
    )

    if admin_only:
        raise PermissionDeniedError("This action requires an admin API key")

    if is_read and template in GLOBAL_READS:
        return principal

    project_id = _resolve_project(request, db)

    # A missing resource falls through so the endpoint can return 404.
    if project_id is not None and project_id != principal.project_id:
        raise PermissionDeniedError("This API key does not have access to that project")

    if project_id is None and not request.path_params and template != "/regressions/compare":
        raise PermissionDeniedError()

    if not is_read and principal.role == "read" and template not in READ_KEY_POSTS:
        raise PermissionDeniedError("Read-only API keys cannot change data")

    return principal


def project_scope(principal: Principal, requested: uuid.UUID | None) -> uuid.UUID | None:
    """Project filter for list endpoints: non-admin keys only see their project."""

    if principal.is_admin:
        return requested

    if requested is not None and requested != principal.project_id:
        raise PermissionDeniedError("This API key does not have access to that project")

    return principal.project_id
