from fastapi import APIRouter

from app.api.v1.analytics import router as analytics_router
from app.api.v1.auth import router as auth_router
from app.api.v1.processes import router as processes_router
from app.api.v1.progress import router as progress_router
from app.api.v1.stages import router as stages_router
from app.api.v1.subjects import router as subjects_router

api_router = APIRouter(prefix="/api/v1")

api_router.include_router(auth_router)
api_router.include_router(processes_router)
api_router.include_router(stages_router)
api_router.include_router(subjects_router)
api_router.include_router(progress_router)
api_router.include_router(analytics_router)
