from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from sqlalchemy import text
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.api.enterprise import router as enterprise_router
from app.security import SecurityMiddleware, validate_security_config
from app.telemetry import TelemetryMiddleware, metrics_response, setup_tracing
from app.config import settings
from app.database import SessionLocal, init_db
from app.seed import seed


@asynccontextmanager
async def lifespan(_: FastAPI):
    validate_security_config()
    await init_db()
    if settings.demo_seed:
        async with SessionLocal() as db:
            await seed(db)
    yield


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(SecurityMiddleware)
app.add_middleware(TelemetryMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)
app.include_router(enterprise_router)
app.add_api_route('/metrics', metrics_response, methods=['GET'], include_in_schema=False)
setup_tracing(app)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/ready")
async def ready() -> dict[str, str]:
    try:
        async with SessionLocal() as db:
            await db.execute(text("SELECT 1"))
    except Exception:
        raise HTTPException(status_code=503, detail="Database unavailable")
    return {"status": "ready"}
