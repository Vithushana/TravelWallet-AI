from fastapi import APIRouter, HTTPException
from pymongo.errors import PyMongoError

from app.config.settings import get_settings
from app.database.mongo import check_database_connection
from app.schemas.health import DatabaseHealthResponse, HealthResponse

router = APIRouter(prefix="/health", tags=["health"])


@router.get("", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok", service="travelwallet-ai-api")


@router.get("/database", response_model=DatabaseHealthResponse)
def database_health() -> DatabaseHealthResponse:
    settings = get_settings()
    try:
        check_database_connection()
    except PyMongoError as error:
        raise HTTPException(
            status_code=503,
            detail={
                "status": "unavailable",
                "database": settings.mongodb_database,
                "connected": False,
            },
        ) from error

    return DatabaseHealthResponse(
        status="ok",
        database=settings.mongodb_database,
        connected=True,
    )
