from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core import database
from app.core.config import get_settings

settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    # The API remains available for non-database features when the dedicated
    # least-privilege app role has not yet been provisioned.
    if settings.SAGE_APP_DATABASE_URL:
        database.initialize_database()
    try:
        yield
    finally:
        database.close_database()


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="SAGE AI-powered educational platform",
    lifespan=lifespan,
)

allowed_origins = [
    origin.strip().rstrip("/")
    for origin in settings.FRONTEND_ORIGINS.split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    # Browser requests use JSON and a Supabase bearer token. Let Starlette
    # reflect the requested headers/methods for trusted origins so additional
    # browser/client headers do not make the preflight fail.
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/", tags=["system"])
def root():
    return {
        "name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "status": "running",
        "docs": "/docs",
    }


@app.get("/health", tags=["system"])
def health_check():
    return {
        "status": "healthy",
        "application": settings.APP_NAME,
        "version": settings.APP_VERSION,
    }


@app.get("/health/ready", tags=["system"])
def readiness_check():
    database_configured = bool(settings.SAGE_APP_DATABASE_URL)
    database_connected = (
        database.check_database_connection() if database_configured else False
    )
    checks = {
        "supabase_auth_configured": bool(settings.SUPABASE_URL),
        "application_database_configured": database_configured,
        "application_database_connected": database_connected,
        "gemini_configured": bool(settings.GEMINI_API_KEY),
    }

    ready = (
        checks["supabase_auth_configured"]
        and checks["application_database_configured"]
        and checks["application_database_connected"]
    )

    if not ready:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"status": "not_ready", "checks": checks},
        )

    return {"status": "ready", "checks": checks}


app.include_router(api_router, prefix="/api/v1")
