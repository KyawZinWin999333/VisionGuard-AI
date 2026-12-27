"""Browser safeguards for the single-user, loopback-only VisionGuard service.

These checks do not authenticate callers. Keep Uvicorn bound to 127.0.0.1.
"""
from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import PlainTextResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

LOCAL_HOSTS = frozenset({"127.0.0.1", "localhost"})
LOCAL_ORIGINS = frozenset(
    f"http://{host}:{port}" for host in LOCAL_HOSTS for port in (5173, 8000)
)


class LocalBrowserGuard:
    def __init__(self, app: ASGIApp, *, origins: tuple[str, ...], prefix: str):
        self.app = app
        self.prefix = prefix.rstrip("/")
        self.origins = LOCAL_ORIGINS.intersection(origins)

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = Headers(scope=scope)
        hosts = headers.getlist("host")
        host = hosts[0].lower() if len(hosts) == 1 else ""
        name, sep, port = host.partition(":")
        # Starlette's in-process test client uses a virtual host and client.
        test_client = name == "testserver" and (scope.get("client") or ("",))[0] == "testclient"
        if (name not in LOCAL_HOSTS and not test_client) or (
            sep and not (port.isascii() and port.isdigit() and len(port) <= 5 and 0 < int(port) <= 65535)
        ):
            await PlainTextResponse("Invalid host", status_code=400)(scope, receive, send)
            return

        api = scope["path"] == self.prefix or scope["path"].startswith(self.prefix + "/")
        if api:
            origins = headers.getlist("origin")
            site = headers.get("sec-fetch-site", "").lower()
            if origins:
                allowed = len(origins) == 1 and (
                    origins[0] in self.origins or origins[0] == f'{scope["scheme"]}://{host}'
                )
            else:
                # PowerShell and local command-line tools may omit Origin.
                allowed = site not in {"cross-site", "same-site"}
            if not allowed:
                is_preflight = scope["method"] == "OPTIONS" and "access-control-request-method" in headers
                await PlainTextResponse(
                    "Origin not allowed", status_code=400 if is_preflight else 403,
                    headers={"Cache-Control": "no-store"},
                )(scope, receive, send)
                return

        async def protect(message: Message):
            if message["type"] == "http.response.start":
                response = MutableHeaders(scope=message)
                response["X-Content-Type-Options"] = "nosniff"
                response["X-Frame-Options"] = "DENY"
                response["Referrer-Policy"] = "no-referrer"
                if api:
                    response["Cache-Control"] = "no-store"
                    response["Cross-Origin-Resource-Policy"] = "same-origin"
            await send(message)

        await self.app(scope, receive, protect)
