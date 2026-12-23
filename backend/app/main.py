
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException

from backend.app.routes.products import router as products_router
from backend.app.routes.matching import router as matching_router
from backend.app.routes.basket import router as basket_router

from backend.app.services.ml_service import initialize_ml_engine
from backend.app.database.connection import client, db


@asynccontextmanager
async def lifespan(app: FastAPI):
    print("Starting CartWise ML engine...")

    initialize_ml_engine()

    print("CartWise API is ready!")

    yield

    print("Shutting down CartWise API...")
    client.close()


app = FastAPI(
    title="CartWise API",
    description="AI-powered multi-platform shopping comparison and basket optimization",
    version="1.0.0",
    lifespan=lifespan
)

app.include_router(products_router)
app.include_router(matching_router)
app.include_router(basket_router)


@app.get("/")
def root():
    return {
        "message": "Welcome to CartWise API",
        "status": "running"
    }


@app.get("/health")
def health_check():
    try:
        client.admin.command("ping")

        return {
            "status": "healthy",
            "api": "running",
            "database": "connected",
            "database_name": db.name
        }

    except Exception:
        raise HTTPException(
            status_code=503,
            detail={
                "status": "unhealthy",
                "database": "disconnected"
            }
        )
