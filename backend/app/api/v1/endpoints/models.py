import uuid

from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    status,
)

from sqlalchemy.orm import Session

from app.db.session import get_db

from app.services.llm_model_service import (
    LLMModelService,
)

from app.schemas.llm_model import (
    LLMModelCreate,
    LLMModelUpdate,
    LLMModelResponse,
    LLMModelListResponse,
    LLMModelTestRequest,
    LLMProvider,
)

from app.llm.types import LLMResponse

from app.llm.exceptions import (
    LLMError,
    LLMConfigurationError,
    LLMAuthenticationError,
    LLMRateLimitError,
    LLMTimeoutError,
    LLMConnectionError,
    LLMServiceUnavailableError,
    LLMModelNotFoundError,
)


router = APIRouter(
    prefix="/models",
    tags=["Model Registry"],
)


def get_model_service(
    db: Session = Depends(get_db),
) -> LLMModelService:

    return LLMModelService(db)


ServiceDependency = Annotated[
    LLMModelService,
    Depends(get_model_service),
]


# Register model

@router.post(
    "",
    response_model=LLMModelResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_model(
    data: LLMModelCreate,
    service: ServiceDependency,
):

    return service.create_model(data)


# List registered models

@router.get(
    "",
    response_model=LLMModelListResponse,
)
def list_models(
    service: ServiceDependency,
    limit: int = Query(
        default=10,
        ge=1,
        le=100,
    ),
    offset: int = Query(
        default=0,
        ge=0,
    ),
    provider: LLMProvider | None = None,
    is_active: bool | None = None,
):

    return service.list_models(
        limit=limit,
        offset=offset,
        provider=provider,
        is_active=is_active,
    )


# Retrieve model

@router.get(
    "/{model_id}",
    response_model=LLMModelResponse,
)
def get_model(
    model_id: uuid.UUID,
    service: ServiceDependency,
):

    return service.get_model(model_id)


# Update model configuration

@router.patch(
    "/{model_id}",
    response_model=LLMModelResponse,
)
def update_model(
    model_id: uuid.UUID,
    data: LLMModelUpdate,
    service: ServiceDependency,
):

    return service.update_model(
        model_id=model_id,
        data=data,
    )


# Activate model

@router.post(
    "/{model_id}/activate",
    response_model=LLMModelResponse,
)
def activate_model(
    model_id: uuid.UUID,
    service: ServiceDependency,
):

    return service.activate_model(model_id)


# Deactivate model

@router.post(
    "/{model_id}/deactivate",
    response_model=LLMModelResponse,
)
def deactivate_model(
    model_id: uuid.UUID,
    service: ServiceDependency,
):

    return service.deactivate_model(model_id)


# Execute test inference

@router.post(
    "/{model_id}/test",
    response_model=LLMResponse,
)
def test_model(
    model_id: uuid.UUID,
    data: LLMModelTestRequest,
    service: ServiceDependency,
):

    model = service.get_model(model_id)

    max_tokens = (
        data.max_tokens
        if data.max_tokens is not None
        else model.default_max_tokens
    )

    timeout_seconds = (
        data.timeout_seconds
        if data.timeout_seconds is not None
        else model.timeout_seconds
    )

    if max_tokens > 8192:

        raise HTTPException(
            status_code=422,
            detail="Test inference supports at most 8192 output tokens",
        )

    if timeout_seconds > 120:

        raise HTTPException(
            status_code=422,
            detail="Test inference timeout cannot exceed 120 seconds",
        )

    try:

        return service.generate(
            model_id=model_id,
            prompt=data.prompt,
            system_prompt=data.system_prompt,
            temperature=data.temperature,
            max_tokens=max_tokens,
            timeout_seconds=timeout_seconds,
        )

    except LLMConfigurationError as exc:

        raise HTTPException(
            status_code=503,
            detail="Model provider configuration is unavailable",
        ) from exc

    except LLMAuthenticationError as exc:

        raise HTTPException(
            status_code=502,
            detail="Upstream provider authentication failed",
        ) from exc

    except LLMRateLimitError as exc:

        raise HTTPException(
            status_code=429,
            detail="Model provider rate limit exceeded",
        ) from exc

    except LLMTimeoutError as exc:

        raise HTTPException(
            status_code=504,
            detail="Model provider request timed out",
        ) from exc

    except (
        LLMConnectionError,
        LLMServiceUnavailableError,
    ) as exc:

        raise HTTPException(
            status_code=503,
            detail="Model provider is unavailable",
        ) from exc

    except LLMModelNotFoundError as exc:

        raise HTTPException(
            status_code=502,
            detail="Registered model is unavailable at its provider",
        ) from exc

    except LLMError as exc:

        raise HTTPException(
            status_code=502,
            detail="Model provider inference failed",
        ) from exc