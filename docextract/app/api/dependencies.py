import ipaddress
import secrets
from typing import Annotated

from fastapi import Depends, HTTPException, Request
from fastapi.security import APIKeyHeader

from docextract.app.config import Settings

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def get_settings() -> Settings:
    return Settings()


def require_api_key(
    provided_key: Annotated[str | None, Depends(api_key_header)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> None:
    if settings.api_key is None or not settings.api_key.get_secret_value():
        raise HTTPException(
            status_code=503,
            detail="API key authentication is not configured.",
        )

    expected_key = settings.api_key.get_secret_value()
    if provided_key is None or not secrets.compare_digest(
        provided_key.encode("utf-8"),
        expected_key.encode("utf-8"),
    ):
        raise HTTPException(
            status_code=401,
            detail="Missing or invalid API key.",
            headers={"WWW-Authenticate": "API-Key"},
        )


def get_client_ip(request: Request, settings: Settings) -> str:
    client_ip = request.client.host if request.client else "unknown"
    if settings.trust_cloudflare_ip_header:
        cloudflare_ip = request.headers.get("cf-connecting-ip")
        if cloudflare_ip:
            try:
                client_ip = str(ipaddress.ip_address(cloudflare_ip))
            except ValueError:
                pass
    return client_ip


def get_demo_client_ip(request: Request, settings: Settings) -> str:
    forwarded_client_ip = request.headers.get("x-forwarded-client-ip")
    if forwarded_client_ip:
        try:
            return str(ipaddress.ip_address(forwarded_client_ip.strip()))
        except ValueError:
            pass
    return get_client_ip(request, settings)


def enforce_rate_limit(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
) -> None:
    retry_after = request.app.state.rate_limiter.check(
        get_client_ip(request, settings),
        settings.rate_limit_requests,
        settings.rate_limit_window_seconds,
    )
    if retry_after is not None:
        raise HTTPException(
            status_code=429,
            detail="Rate limit exceeded.",
            headers={"Retry-After": str(retry_after)},
        )
