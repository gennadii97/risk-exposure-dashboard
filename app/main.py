import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import get_settings
from app.redis_client import get_redis
from app.services.price_simulator import run_price_simulator

settings = get_settings()
logging.basicConfig(level=settings.log_level)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting Risk Exposure Dashboard...")
    logger.info("Environment: %s", settings.app_env)

    # Запускаем симулятор цен как фоновую задачу
    # create_task — не блокирует запуск приложения
    redis = get_redis()
    simulator_task = asyncio.create_task(run_price_simulator(redis))
    logger.info("Price simulator scheduled (every %ds)", settings.price_update_interval_seconds)

    yield  # приложение работает

    # Остановка — отменяем задачу gracefully
    simulator_task.cancel()
    try:
        await simulator_task
    except asyncio.CancelledError:
        pass
    await redis.aclose()
    logger.info("Shutdown complete")


app = FastAPI(
    title="Risk Exposure Dashboard",
    description="Real-time risk exposure aggregation for trading desks",
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# Подключаем роуты
from app.api.v1.router import router as api_v1_router  # noqa: E402
app.include_router(api_v1_router, prefix="/api/v1")


@app.get("/health", tags=["System"])
async def health_check():
    return {"status": "ok", "env": settings.app_env}