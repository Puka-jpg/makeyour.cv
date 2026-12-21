from fastapi import HTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from settings import settings
from utils.constants import JSON_MAX_BYTES

# multipart overhead on top of the file itself
_UPLOAD_LIMIT = settings.UPLOAD_MAX_BYTES + 64 * 1024


class BodyLimitMiddleware:
    """Caps request bodies as they stream in.

    Content-Length alone is not enough, a chunked request has none.
    Every section is rendered on each preview, so megabytes of text stall a render slot.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        is_upload = scope["path"].startswith("/api/cv_parser")
        limit = _UPLOAD_LIMIT if is_upload else JSON_MAX_BYTES
        detail = (
            f"File is larger than {settings.UPLOAD_MAX_BYTES // (1024 * 1024)}MB"
            if is_upload
            else "This is too long to save."
        )
        seen = 0

        async def limited_receive() -> Message:
            nonlocal seen
            message = await receive()
            if message["type"] == "http.request":
                seen += len(message.get("body", b""))
                if seen > limit:
                    # fastapi passes HTTPException through body parsing untouched
                    raise HTTPException(413, detail)
            return message

        await self.app(scope, limited_receive, send)
