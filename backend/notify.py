"""Tells the farmer's phone that an expert has replied. Best effort: a failure is only logged."""
import json
import logging
from pathlib import Path
from typing import Protocol

from firebase_admin import exceptions, messaging

log = logging.getLogger(__name__)
TEXTS = json.loads((Path(__file__).parent / "messages.json").read_text(encoding="utf-8"))


class Notifier(Protocol):
    def expert_replied(self, fcm_token: str, request_id: str, lang: str) -> bool:
        """Return False when the phone's token does not work any more."""


class NoNotifier:
    """Used on your own computer."""

    def expert_replied(self, fcm_token, request_id, lang):
        return True


class FirebaseNotifier:
    def __init__(self, app):
        self._app = app

    def expert_replied(self, fcm_token, request_id, lang):
        # The reply itself is not sent: other people can see the phone's lock screen.
        message = messaging.Message(
            token=fcm_token,
            notification=messaging.Notification(
                title=TEXTS["expert_reply_title"][lang], body=TEXTS["expert_reply_body"][lang]),
            data={"type": "expert_reply", "expert_request_id": request_id},
        )
        try:
            messaging.send(message, app=self._app)
        except (messaging.UnregisteredError, messaging.SenderIdMismatchError):
            return False
        except exceptions.FirebaseError as exc:
            log.warning("Notification not sent: %s", type(exc).__name__)
        return True


def notify_farmer(store, notifier, request):
    """Runs after the answer is sent to the expert."""
    try:
        farmer = store.get_user(request["uid"]) or {}
        token = farmer.get("fcm_token")
        if token and not notifier.expert_replied(token, request["id"], farmer.get("language", "en")):
            store.save_user(request["uid"], {"fcm_token": ""})
    except Exception as exc:  # the reply is already saved, so never fail because of this
        log.warning("Notification failed: %s", type(exc).__name__)
