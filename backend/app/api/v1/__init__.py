"""V1 API router aggregation."""

from fastapi import APIRouter

from app.api.v1.upload import router as upload_router
from app.api.v1.pipeline import router as pipeline_router
from app.api.v1.questionnaire import router as questionnaire_router
from app.api.v1.events import router as events_router
from app.api.v1.review import router as review_router
from app.api.v1.auth import router as auth_router
from app.api.v1.onenote import router as onenote_router
from app.api.v1.projects import router as projects_router
from app.api.v1.export import router as export_router

router = APIRouter()
router.include_router(upload_router, tags=["Upload"])
router.include_router(pipeline_router, tags=["Pipeline"])
router.include_router(questionnaire_router, tags=["Questionnaire"])
router.include_router(events_router, tags=["Events"])
router.include_router(review_router, tags=["Review"])
router.include_router(auth_router, tags=["Auth"])
router.include_router(onenote_router, tags=["OneNote"])
router.include_router(projects_router, tags=["Projects"])
router.include_router(export_router, tags=["Export"])
