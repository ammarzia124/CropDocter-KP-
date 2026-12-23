"""Small helpers that the routers share: who is calling, the limits and the services."""
from typing import Annotated, Literal

from fastapi import Depends, Path, Query, Request

from backend.auth import User, unauthenticated
from backend.errors import ApiError

Lang = Literal["en", "ur", "ps"]
LangQuery = Annotated[Lang, Query()]
ItemId = Annotated[str, Path(pattern=r"^[0-9a-f]{32}$")]


def client_ip(request: Request):
    """The caller's address. Each trusted proxy adds one address at the END of the header;
    anything before that was written by the caller and can be fake.
    """
    proxies = request.app.state.settings.trusted_proxies
    forwarded = ",".join(request.headers.getlist("x-forwarded-for")).split(",")
    if proxies and len(forwarded) >= proxies and forwarded[-proxies].strip():
        return forwarded[-proxies].strip()
    return request.client.host if request.client else "unknown"


def limit_public(request: Request):
    state = request.app.state
    state.limiter.check(f"ip:{client_ip(request)}", state.settings.requests_per_minute)


def _token(request: Request) -> str:
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise unauthenticated()
    return token.strip()


def recheck_login(request: Request):
    """Raise "unauthenticated" if the login was deleted since the request started."""
    request.app.state.auth.verify(_token(request), strict=True)


def current_user(request: Request) -> User:
    state = request.app.state
    # Before any change, also check that the login still exists. Plain reads skip this
    # slower check for farmers.
    user = state.auth.verify(_token(request), strict=request.method != "GET")
    state.limiter.check(f"user:{user.uid}", state.settings.requests_per_minute)
    return user


CurrentUser = Annotated[User, Depends(current_user)]


def require_role(role):
    def check(user: CurrentUser) -> User:
        if user.role != role:
            raise ApiError(403, "forbidden", f"Only for the role: {role}")
        return user
    return Depends(check)


def get_store(request: Request):
    return request.app.state.store


StoreDep = Annotated[object, Depends(get_store)]
