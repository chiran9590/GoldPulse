
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.routes.market import router as market_router
from app.routes.economic import router as economic_router
from app.routes.news import router as news_router
from app.routes.predictions import router as predictions_router
from app.routes.training import router as training_router
from app.routes.patterns import router as patterns_router
from app.routes.xauusd import router as xauusd_router

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Gold and US Dollar Market Intelligence API"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.FRONTEND_URL],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(market_router)
app.include_router(economic_router)
app.include_router(news_router)
app.include_router(predictions_router)
app.include_router(training_router)
app.include_router(patterns_router)
app.include_router(xauusd_router)


@app.get("/")
def home():
    return {
        "message": "Welcome to GoldPulse API",
        "status": "running"
    }


@app.get("/api/health")
def health_check():
    return {
        "status": "healthy",
        "application": "GoldPulse"
    }
