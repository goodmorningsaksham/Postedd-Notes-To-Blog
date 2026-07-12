"""FastAPI application entrypoint for Postedd backend."""

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.api.health import router as health_router
from app.api.v1 import router as v1_router
from app.middleware.rate_limit import RateLimitMiddleware
from app.models.database import engine, Base
from app.models.project import Project  # noqa: F401 - ensure table is registered
from app.models.pipeline_run import PipelineRun  # noqa: F401 - ensure table is registered
from app.models.user_connection import UserConnection  # noqa: F401 - ensure table is registered


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan: initialize DB and storage on startup."""
    # Create storage directory
    os.makedirs(settings.STORAGE_PATH, exist_ok=True)

    # Create database tables (for development; use alembic in production)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    yield

    # Shutdown: dispose engine
    await engine.dispose()


app = FastAPI(
    title="Postedd API",
    description="Backend API for Postedd - intelligent document processing pipeline",
    version="0.1.0",
    lifespan=lifespan,
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Rate limiting middleware
app.add_middleware(RateLimitMiddleware)

# Routers
app.include_router(health_router)
app.include_router(v1_router, prefix="/api/v1")
