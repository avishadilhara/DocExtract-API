import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from docextract.app.api.routes import router as api_router
from docextract.app.config import Settings
from docextract.app.middleware import (
    JsonLogFormatter,
    RequestBodyLimitMiddleware,
    RequestContextMiddleware,
)
from docextract.app.rate_limit import InMemoryRateLimiter

request_logger = logging.getLogger("docextract.request")
if not request_logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonLogFormatter())
    request_logger.addHandler(handler)
request_logger.setLevel(logging.INFO)
request_logger.propagate = False


def create_api_app(settings: Settings | None = None) -> FastAPI:
    configured_settings = settings or Settings()
    application = FastAPI(
        title="DocExtract API",
        description="API for extracting text from documents.",
        version="1.0.0",
    )

    application.add_middleware(
        RequestBodyLimitMiddleware,
        max_body_size=configured_settings.max_request_size_bytes,
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=configured_settings.demo_allowed_origins,
        allow_methods=["POST"],
        allow_headers=["Content-Type"],
        expose_headers=["X-Demo-Remaining", "Retry-After", "X-Request-ID"],
    )
    application.add_middleware(
        RequestContextMiddleware,
        logger=request_logger,
    )
    application.state.rate_limiter = InMemoryRateLimiter()
    application.include_router(api_router)

    @application.get("/health", tags=["Health"])
    def health():
        return {"status": "healthy"}

    return application


app = create_api_app()
api_app = app
