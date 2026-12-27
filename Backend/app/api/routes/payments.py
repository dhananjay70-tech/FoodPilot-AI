"""Payment method availability."""

from fastapi import APIRouter

from app.services import payment_service

router = APIRouter(prefix="/api/v1/payments", tags=["payments"])


@router.get("/methods")
def payment_methods():
    methods = payment_service.list_methods()
    return {
        "methods": methods,
        "online_payments_available": any(
            m["available"] and m["id"] != "cod" for m in methods),
    }
