import logging
from app.api.v1.endpoints.projects import router as projects_router
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from app.api.v1.endpoints import models
from app.db.session import get_db
from app.security.deps import authorize_request
from app.api.v1.endpoints.auth import router as auth_router
from app.api.v1.endpoints.catalog import router as catalog_router
from app.api.v1.endpoints.datasets import (
    router as datasets_router,
)
from app.api.v1.endpoints.experiments import (
    router as experiments_router,
)
from app.api.v1.endpoints.results import (
    router as results_router,
)
from app.api.v1.endpoints.activity import (
    router as activity_router,
)
from app.api.v1.endpoints.quality import (
    router as quality_router,
)
logger = logging.getLogger(__name__)

api_router = APIRouter()

# Every resource router requires an authorized API key; health checks stay public.
PROTECTED = [Depends(authorize_request)]

api_router.include_router(projects_router, dependencies=PROTECTED)
api_router.include_router(datasets_router, dependencies=PROTECTED)
api_router.include_router(models.router, dependencies=PROTECTED)
api_router.include_router(experiments_router, dependencies=PROTECTED)
api_router.include_router(results_router, dependencies=PROTECTED)
api_router.include_router(activity_router, dependencies=PROTECTED)
api_router.include_router(quality_router, dependencies=PROTECTED)
api_router.include_router(auth_router, dependencies=PROTECTED)
api_router.include_router(catalog_router, dependencies=PROTECTED)
@api_router.get("/health", tags=["Health"])
def health_check():

    return {
        "status": "healthy",
        "service": "EvalGuard API"
    }


@api_router.get("/ready", tags=["Health"])
def readiness_check(
    db: Session = Depends(get_db)
):

    try:

        db.execute(text("SELECT 1"))

        return {
            "status": "ready",
            "service": "EvalGuard API",
            "database": "connected"
        }

    except SQLAlchemyError:

        logger.exception("Database readiness check failed")

        raise HTTPException(
            status_code=503,
            detail={
                "status": "not_ready",
                "database": "unavailable"
            }
        )