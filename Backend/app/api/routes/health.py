from fastapi import APIRouter, HTTPException, status

from app.core import database

router = APIRouter(tags=["health"])


@router.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "healthy", "service": "FoodPilot AI API"}


@router.get("/health/db")
def health_check_db() -> dict[str, str]:
    try:
        database.verify_connection()
    except database.DatabaseUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    return {"status": "healthy", "database": "connected", "service": "FoodPilot AI API"}
