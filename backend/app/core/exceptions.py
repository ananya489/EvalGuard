from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.core.logging import get_logger
from app.core.request_context import current_request_id


logger = get_logger(__name__)


class AppException(Exception):

    def __init__(
        self,
        message: str,
        status_code: int = 400,
        code: str = "APPLICATION_ERROR"
    ):
        super().__init__(message)

        self.message = message
        self.status_code = status_code
        self.code = code


class ResourceNotFoundError(AppException):

    def __init__(self, message: str):

        super().__init__(
            message=message,
            status_code=404,
            code="RESOURCE_NOT_FOUND"
        )


class ConflictError(AppException):

    def __init__(self, message: str):

        super().__init__(
            message=message,
            status_code=409,
            code="RESOURCE_CONFLICT"
        )


class JobLeaseLostError(AppException):
    """The caller no longer holds the lease for this job attempt.

    Raised when a lease token is stale: the job was recovered after its
    lease expired, cancelled, or already reported by this worker.
    """

    def __init__(self, message: str = "Job lease is no longer held"):
        super().__init__(
            message=message,
            status_code=409,
            code="JOB_LEASE_LOST",
        )


class DatasetParsingError(AppException):

    def __init__(self, message: str):

        super().__init__(
            message=message,
            status_code=400,
            code="DATASET_PARSING_ERROR",
        )


class DatasetValidationError(AppException):

    def __init__(self, message: str):

        super().__init__(
            message=message,
            status_code=422,
            code="DATASET_VALIDATION_ERROR",
        )


def register_exception_handlers(app: FastAPI) -> None:

    @app.exception_handler(AppException)
    async def app_exception_handler(
        request: Request,
        exc: AppException
    ):

        logger.warning(
            "%s: %s",
            exc.code,
            request.url.path
        )

        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": exc.code,
                    "message": exc.message,
                    "request_id": current_request_id(),
                }
            }
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request,
        exc: RequestValidationError
    ):

        details = [
            {
                "field": ".".join(
                    str(part) for part in error["loc"]
                ),
                "message": error["msg"],
                "type": error["type"]
            }
            for error in exc.errors()
        ]

        return JSONResponse(
            status_code=422,
            content={
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": "Request validation failed",
                    "details": details,
                    "request_id": current_request_id(),
                }
            }
        )

    @app.exception_handler(Exception)
    async def unexpected_exception_handler(
        request: Request,
        exc: Exception
    ):

        logger.error(
            "Unexpected error at %s",
            request.url.path,
            exc_info=exc
        )

        return JSONResponse(
            status_code=500,
            content={
                "error": {
                    "code": "INTERNAL_SERVER_ERROR",
                    "message": "An unexpected error occurred",
                    "request_id": current_request_id(),
                }
            }
        )