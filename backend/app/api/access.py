"""Optional access key for the API, for when the backend is reachable from outside this PC (a tunnel).

With PRICEE_ACCESS_KEY set, every /api request must send it in the X-Pricee-Key header, except requests
made directly on this PC (the local web app and scripts). Requests that come through a Cloudflare tunnel
also arrive from 127.0.0.1, but Cloudflare always adds a CF-Connecting-IP / CF-Ray header to them, so
they are treated as remote.
"""

import hmac
from collections.abc import Awaitable, Callable

from fastapi import Request, Response
from fastapi.responses import JSONResponse

HEADER = "x-pricee-key"
LOOPBACK = {"127.0.0.1", "::1", "localhost"}
TUNNEL_HEADERS = ("cf-connecting-ip", "cf-ray", "x-forwarded-for")
MESSAGE = "This Pricee server needs an access key. Add it in the app's Settings."


def is_direct_local(request: Request) -> bool:
    host = request.client.host if request.client else ""
    return host in LOOPBACK and not any(h in request.headers for h in TUNNEL_HEADERS)


CallNext = Callable[[Request], Awaitable[Response]]


def access_key_middleware(key: str) -> Callable[[Request, CallNext], Awaitable[Response]]:
    async def check(request: Request, call_next: CallNext) -> Response:
        if not key or request.method == "OPTIONS" or not request.url.path.startswith("/api"):
            return await call_next(request)
        supplied = request.headers.get(HEADER, "")
        if is_direct_local(request) or hmac.compare_digest(supplied.encode(), key.encode()):
            return await call_next(request)
        return JSONResponse({"detail": MESSAGE}, status_code=401)

    return check
