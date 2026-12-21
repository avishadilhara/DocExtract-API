import logging

from fastapi import FastAPI

from docextract.app.api.routes import router as api_router
from docextract.app.config import Settings
from docextract.app.middleware import (
    JsonLogFormatter,
    RequestBodyLimitMiddleware,
    RequestContextMiddleware,
)
from docextract.app.rate_limit import InMemoryRateLimiter

api_app = FastAPI(
    title="DocExtract API",
    description="API for extracting text from png,jpg,pdf files.",
    version="1.0.0",
)

api_app.add_middleware(
    RequestBodyLimitMiddleware,
    max_body_size=Settings().max_request_size_bytes,
)
api_app.state.rate_limiter = InMemoryRateLimiter()
api_app.include_router(api_router)


@api_app.get("/health", tags=["Health"])
def health():
    """
    Health check endpoint to verify if the API is running.
    """
    return {"status": "healthy"}


request_logger = logging.getLogger("docextract.request")
if not request_logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonLogFormatter())
    request_logger.addHandler(handler)
request_logger.setLevel(logging.INFO)
request_logger.propagate = False

app = RequestContextMiddleware(api_app, request_logger)
