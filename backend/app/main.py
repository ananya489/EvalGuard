from contextlib import asynccontextmanager
from time import perf_counter

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.logging import setup_logging, get_logger
from app.core.exceptions import register_exception_handlers
from app.db.session import engine
from app.core.request_context import request_id_var, resolve_request_id


setup_logging(settings.LOG_LEVEL, settings.LOG_FORMAT)

logger = get_logger(__name__)
access_logger = get_logger("app.access")


@asynccontextmanager
async def lifespan(app: FastAPI):

    logger.info("Starting EvalGuard API")
    logger.info("Environment: %s", settings.APP_ENV)
    logger.info("Version: %s", settings.APP_VERSION)

    try:
        yield

    finally:
        engine.dispose()
        logger.info("Database engine disposed")
        logger.info("EvalGuard API stopped")


app = FastAPI(
    title=settings.APP_NAME,
    description=(
        "Multi-Model LLM Evaluation "
        "and Regression Testing Platform"
    ),
    version=settings.APP_VERSION,
    debug=settings.DEBUG,
    lifespan=lifespan
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)


register_exception_handlers(app)


@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    """Tag each request with an id (reusing a valid X-Request-ID), echo it
    in the response and log one access line with status and duration."""

    request_id = resolve_request_id(request.headers.get("x-request-id"))
    # Each request runs in its own context, so the id cannot leak between
    # requests. It is not reset on errors, so the outer 500 handler can still
    # include it in the error body.
    token = request_id_var.set(request_id)
    started = perf_counter()

    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id

    access_logger.info(
        "%s %s %s %.1fms",
        request.method,
        request.url.path,
        response.status_code,
        (perf_counter() - started) * 1000,
    )

    request_id_var.reset(token)

    return response


app.include_router(
    api_router,
    prefix=settings.API_V1_PREFIX
)


@app.get("/", tags=["Root"])
def root():

    return {
        "message": "Welcome to EvalGuard API",
        "version": settings.APP_VERSION,
        "environment": settings.APP_ENV,
        "documentation": "/docs"
    }