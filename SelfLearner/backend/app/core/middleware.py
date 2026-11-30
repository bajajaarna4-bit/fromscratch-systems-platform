import time
import uuid
from typing import Callable
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from app.core.logging import correlation_id_ctx, get_logger

logger = get_logger("selflearner.access")


class RequestContextMiddleware(BaseHTTPMiddleware):
    """Middleware attaching a unique Correlation ID to each request and logging request metrics."""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        # Extract or generate unique correlation ID
        correlation_id = request.headers.get("X-Correlation-ID") or str(uuid.uuid4())
        token = correlation_id_ctx.set(correlation_id)

        start_time = time.perf_counter()
        status_code = 500

        try:
            response = await call_next(request)
            status_code = response.status_code
            response.headers["X-Correlation-ID"] = correlation_id
            return response
        except Exception as exc:
            logger.error(
                f"Unhandled exception processing {request.method} {request.url.path}: {exc}",
                exc_info=True,
                extra={"method": request.method, "path": request.url.path},
            )
            raise
        finally:
            duration_ms = round((time.perf_counter() - start_time) * 1000, 2)
            # Log structured access metrics
            logger.info(
                f"{request.method} {request.url.path} -> {status_code} ({duration_ms}ms)",
                extra={
                    "method": request.method,
                    "path": request.url.path,
                    "status_code": status_code,
                    "duration_ms": duration_ms,
                    "client_ip": request.client.host if request.client else "unknown",
                },
            )
            correlation_id_ctx.reset(token)
