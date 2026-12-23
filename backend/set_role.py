"""Make somebody an expert or admin. Run from the repo root:

    python -m backend.set_role --phone +923001234567 --role expert
    python -m backend.set_role --uid abc123 --role expert --pause    (no new cases for now)
"""
import argparse

from firebase_admin import auth

from backend.auth import ROLES
from backend.experts import hand_over_cases
from backend.factory import start_firebase
from backend.settings import load_settings
from backend.storage.firebase import FirebaseStore


def set_role(app, store, uid, role, active=True):
    claims = auth.get_user(uid, app=app).custom_claims or {}
    auth.set_custom_user_claims(uid, {**claims, "role": role}, app=app)
    # Old logins stop working, so a removed expert loses access now, not one hour later.
    auth.revoke_refresh_tokens(uid, app=app)
    store.save_user(uid, {"role": role, "active": active})
    if role != "expert":
        hand_over_cases(store, uid)


def main():
    parser = argparse.ArgumentParser(description="Set the role of a user")
    who = parser.add_mutually_exclusive_group(required=True)
    who.add_argument("--uid")
    who.add_argument("--phone", help="with country code, for example +923001234567")
    parser.add_argument("--role", required=True, choices=ROLES)
    parser.add_argument("--pause", action="store_true", help="give this expert no new cases")
    args = parser.parse_args()

    settings = load_settings()
    app = start_firebase(settings)
    uid = args.uid or auth.get_user_by_phone_number(args.phone, app=app).uid
    set_role(app, FirebaseStore(app, settings.storage_bucket), uid, args.role, not args.pause)
    print(f"Done. {uid} is now: {args.role}. The user must sign in again.")


if __name__ == "__main__":
    main()
