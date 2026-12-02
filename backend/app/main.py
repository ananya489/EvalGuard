from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.logging import setup_logging, get_logger
from app.core.exceptions import register_exception_handlers
from app.db.session import engine


setup_logging(settings.LOG_LEVEL)

logger = get_logger(__name__)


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