"""Finds out who is calling. The role is decided here on the server, never by the app."""
import re
from dataclasses import dataclass
from typing import Protocol

import firebase_admin.auth
from firebase_admin import exceptions

from backend.errors import ApiError

ROLES = ("farmer", "expert", "admin")


@dataclass(frozen=True)
class User:
    uid: str
    role: str = "farmer"
    phone: str = ""

    @property
    def is_staff(self):
        return self.role in ("expert", "admin")


def unauthenticated():
    return ApiError(401, "unauthenticated", "Please sign in", {"WWW-Authenticate": "Bearer"})


class Auth(Protocol):
    def verify(self, token: str, strict: bool) -> User:
        """Return the user or raise "unauthenticated".

        strict = also ask Firebase if the login was deleted, disabled or signed out.
        """

    def delete_login(self, uid: str) -> None: ...


class FirebaseAuth:
    def __init__(self, app):
        self._app = app

    def verify(self, token, strict):
        user = self._verify(token, strict)
        # Experts and admins can see other people's data, so always do the strict check.
        if user.is_staff and not strict:
            user = self._verify(token, True)
        return user

    def _verify(self, token, strict):
        try:
            claims = firebase_admin.auth.verify_id_token(
                token, app=self._app, check_revoked=strict, clock_skew_seconds=5)
        except firebase_admin.auth.CertificateFetchError as exc:
            raise ApiError(503, "service", "Login check is not available") from exc
        except (ValueError, exceptions.InvalidArgumentError, exceptions.NotFoundError) as exc:
            # A wrong, expired or revoked token, or a disabled or deleted user.
            raise unauthenticated() from exc
        except exceptions.FirebaseError as exc:
            raise ApiError(503, "service", "Login check is not available") from exc
        role = claims.get("role")
        return User(claims["uid"], role if role in ROLES else "farmer",
                    claims.get("phone_number") or "")

    def delete_login(self, uid):
        try:
            firebase_admin.auth.delete_user(uid, app=self._app)
        except firebase_admin.auth.UserNotFoundError:
            pass  # already deleted


class DevAuth:
    """Fake login for your own computer. The token is "dev:<uid>:<role>", e.g. dev:ali:farmer.

    settings.py refuses to start this together with the real database.
    """
    TOKEN = re.compile(r"dev:([A-Za-z0-9_-]{1,64}):(farmer|expert|admin)")

    def verify(self, token, strict):
        match = self.TOKEN.fullmatch(token)
        if not match:
            raise unauthenticated()
        return User(match[1], match[2])

    def delete_login(self, uid):
        pass
