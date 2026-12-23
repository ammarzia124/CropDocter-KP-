"""Stops an upload as soon as it is too big, without reading the rest."""
from core import config

from backend.errors import ApiError

UPLOAD_PATH = "/diagnose"
MAX_UPLOAD = config.MAX_FILE_MB * 1024 * 1024 + 64 * 1024  # the photo plus the form text
MAX_JSON = 64 * 1024


class BodyLimit:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        limit = MAX_UPLOAD if scope["path"] == UPLOAD_PATH else MAX_JSON
        declared = dict(scope["headers"]).get(b"content-length", b"")
        too_large = declared.isdigit() and int(declared) > limit
        received = 0

        async def limited_receive():
            nonlocal received
            if too_large:  # the sender already told us the size, so read nothing
                raise ApiError(422, "too_large", "The file is too large")
            message = await receive()
            received += len(message.get("body", b""))
            if received > limit:
                raise ApiError(422, "too_large", "The file is too large")
            return message

        await self.app(scope, limited_receive, send)
