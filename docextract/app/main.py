import logging

from fastapi import FastAPI, Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from docextract.app.api.routes import router as api_router
from docextract.app.config import Settings
from docextract.app.middleware import (
    JsonLogFormatter,
    RequestBodyLimitMiddleware,
    RequestContextMiddleware,
)
from docextract.app.pages import render_page, wants_html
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

    @application.exception_handler(StarletteHTTPException)
    async def custom_http_exception_handler(
        request: Request,
        exc: StarletteHTTPException,
    ):
        if exc.status_code in {404, 405} and wants_html(
            request.headers.get("accept", "")
        ):
            if exc.status_code == 405:
                html = render_page(
                    title="Method Not Allowed",
                    badge="POST Only",
                    badge_tone="warn",
                    heading="This endpoint accepts API requests only",
                    message=(
                        "Direct browser access is not supported for this route. "
                        "Use the interactive demo on AviDev-Labs to run extractions."
                    ),
                    meta=[
                        ("Path", request.url.path),
                        ("Method", request.method),
                        ("Access", "AviDev-Labs server proxy"),
                    ],
                )
            else:
                html = render_page(
                    title="Not Found",
                    badge="404",
                    badge_tone="warn",
                    heading="Page not found",
                    message=(
                        "The requested route does not exist on the DocExtract API. "
                        "Visit AviDev-Labs for the live demo and project overview."
                    ),
                    meta=[
                        ("Path", request.url.path),
                        ("Service", "DocExtract API v1.0.0"),
                    ],
                )
            return HTMLResponse(
                content=html,
                status_code=exc.status_code,
                headers=exc.headers,
            )
        return await http_exception_handler(request, exc)

    @application.get("/", include_in_schema=False)
    def root(request: Request):
        if wants_html(request.headers.get("accept", "")):
            return HTMLResponse(
                content=render_page(
                    title="Service Overview",
                    badge="Operational",
                    badge_tone="success",
                    heading="DocExtract API backend",
                    message=(
                        "This is a private API backend powering the DocExtract demo on "
                        "AviDev-Labs. Extraction endpoints require server-side authentication."
                    ),
                    meta=[
                        ("Status", "healthy"),
                        ("Version", application.version),
                        ("Frontend", "avidev-labs.vercel.app"),
                    ],
                )
            )
        return {
            "service": application.title,
            "version": application.version,
            "status": "healthy",
        }

    @application.get("/health", tags=["Health"])
    def health(request: Request):
        if wants_html(request.headers.get("accept", "")):
            return HTMLResponse(
                content=render_page(
                    title="Health Status",
                    badge="Healthy",
                    badge_tone="success",
                    heading="All systems operational",
                    message=(
                        "The DocExtract API backend is running and responding to requests."
                    ),
                    meta=[
                        ("Status", "healthy"),
                        ("Version", application.version),
                    ],
                )
            )
        return {"status": "healthy"}

    return application


app = create_api_app()
api_app = app
