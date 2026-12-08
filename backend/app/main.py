from contextlib import asynccontextmanager
import logging
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pymongo.errors import PyMongoError

from app.config.settings import get_settings
from app.database.mongo import close_mongo_client, ensure_indexes
from app.routes.auth import router as auth_router
from app.routes.ai import router as ai_router
from app.routes.health import router as health_router
from app.routes.planning import router as planning_router
from app.routes.notifications import router as notifications_router
from app.routes.receipts import router as receipts_router
from app.routes.reports import router as reports_router
from app.routes.settings import router as settings_router
from app.routes.transactions import router as transactions_router
from app.routes.users import router as users_router

settings = get_settings()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    try:
        ensure_indexes()
    except PyMongoError as error:
        logger.warning("MongoDB index initialization failed (%s).", type(error).__name__)
    yield
    close_mongo_client()


app = FastAPI(
    title=settings.app_name,
    description="User-scoped finance and travel services for the TravelWallet AI application.",
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health_router, prefix="/api/v1")
app.include_router(auth_router, prefix="/api/v1")
app.include_router(users_router, prefix="/api/v1")
app.include_router(transactions_router, prefix="/api/v1")
app.include_router(planning_router, prefix="/api/v1")
app.include_router(ai_router, prefix="/api/v1")
app.include_router(receipts_router, prefix="/api/v1")
app.include_router(notifications_router, prefix="/api/v1")
app.include_router(reports_router, prefix="/api/v1")
app.include_router(settings_router, prefix="/api/v1")


@app.exception_handler(PyMongoError)
async def handle_database_error(_, error: PyMongoError) -> JSONResponse:
    logger.error("MongoDB request failed (%s).", type(error).__name__)
    return JSONResponse(
        status_code=503,
        content={"detail": "Database service is unavailable. Check MongoDB configuration and connectivity."},
    )
