import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import (
    addresses,
    agent,
    auth,
    cart,
    dishes,
    eval_token,
    favorites,
    health,
    location,
    offers,
    orders,
    payments,
    profile,
    restaurants,
    tracking,
)
from app.core import database
from app.core.config import settings
from app.core.database import DatabaseUnavailableError

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    logger.info("Starting %s (%s)", settings.app_name, settings.app_env)
    try:
        database.verify_connection()
    except DatabaseUnavailableError as exc:
        logger.error("Database connection failed: %s", exc)
    except Exception as exc:
        logger.error("Database connection check failed: %s", type(exc).__name__)
    else:
        logger.info("Database connected successfully (Supabase PostgreSQL)")
    manager = agent.get_provider()
    names = [p.label for p in manager.chain()]
    if names:
        logger.info("AI providers in priority order: %s", ", ".join(names))
    else:
        logger.warning("No AI provider is configured; the agent is disabled")
    yield
    logger.info("Shutting down %s", settings.app_name)


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        description="AI-powered food ordering platform backend.",
        version="0.1.0",
        debug=settings.debug,
        lifespan=lifespan,
    )

    # Registered before CORS so CORS wraps it: a crash then reaches the browser
    # as a readable 500 instead of looking like the server is unreachable.
    @app.middleware("http")
    async def unhandled_errors(request: Request, call_next):
        try:
            return await call_next(request)
        except Exception:
            logger.exception("Unhandled error on %s %s", request.method, request.url.path)
            return JSONResponse(status_code=500, content={"detail": "Internal Server Error"})

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.frontend_url],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health.router)
    app.include_router(location.router)
    app.include_router(auth.router)
    app.include_router(profile.router)
    app.include_router(eval_token.router)
    app.include_router(restaurants.router)
    app.include_router(dishes.router)
    app.include_router(cart.router)
    app.include_router(orders.router)
<<<<<<< Updated upstream
    app.include_router(tracking.router)
=======
>>>>>>> Stashed changes
    app.include_router(payments.router)
    app.include_router(favorites.router)
    app.include_router(addresses.router)
    app.include_router(offers.router)
    app.include_router(agent.router)

    @app.get("/", tags=["root"])
    def root() -> dict[str, str]:
        return {"message": "Welcome to FoodPilot AI", "status": "running"}

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={"detail": jsonable_encoder(exc.errors())},
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(
        request: Request, exc: Exception
    ) -> JSONResponse:
        logger.exception("Unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error"},
        )

    return app


app = create_app()
