import hmac

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from settings import settings

# render's health check and the keepalive ping come straight to the api
_OPEN_PATHS = {"/healthz"}


class ProxySecretMiddleware:
    """Only the frontend proxy may call the api.

    Called directly, a client could forge X-Forwarded-For and dodge the per-ip limits.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        secret = settings.PROXY_SECRET
        if scope["type"] != "http" or not secret or scope["path"] in _OPEN_PATHS:
            await self.app(scope, receive, send)
            return
        sent = dict(scope["headers"]).get(b"x-proxy-secret", b"")
        if not hmac.compare_digest(sent, secret.encode()):
            await JSONResponse({"detail": "Forbidden"}, status_code=403)(
                scope, receive, send
            )
            return
        await self.app(scope, receive, send)
