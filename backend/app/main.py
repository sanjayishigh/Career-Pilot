from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

from app.api.applications import router as applications_router
from app.api.emails import router as emails_router
from app.api.health import router as health_router
from app.api.interview_prep import router as prep_router
from app.api.jobs import router as jobs_router
from app.api.outreach import router as outreach_router
from app.api.profile import router as profile_router
from app.api.resumes import router as resumes_router
from app.core.config import settings
from app.core.logging import logger

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="Backend API for CareerPilot AI career management platform",
    openapi_url=f"{settings.API_V1_PREFIX}/openapi.json",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for router in (
    health_router,
    profile_router,
    resumes_router,
    jobs_router,
    applications_router,
    emails_router,
    outreach_router,
    prep_router,
):
    app.include_router(router, prefix=settings.API_V1_PREFIX)

logger.info(
    "CareerPilot AI API initialized (storage=%s, supabase=%s, gemini=%s)",
    settings.active_storage_backend,
    settings.is_supabase_configured,
    settings.is_gemini_configured,
)


@app.get("/", tags=["Root"])
async def root() -> dict[str, str]:
    """Root information endpoint."""
    return {
        "message": f"Welcome to {settings.PROJECT_NAME}",
        "version": settings.VERSION,
        "docs": "/docs",
        "health": f"{settings.API_V1_PREFIX}/health",
    }


if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=True,
    )
