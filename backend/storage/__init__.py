"""Saves the data. Two versions with the same methods: memory (tests) and Firebase."""
from typing import Optional, Protocol


class Store(Protocol):
    """Records are plain dicts. Expert requests and feedback use the diagnosis id as their id,
    so each diagnosis has at most one of each.
    """

    # users
    def get_user(self, uid: str) -> Optional[dict]: ...
    def save_user(self, uid: str, changes: dict) -> None: ...
    def list_experts(self) -> list: ...
    def delete_account_data(self, uid: str) -> None:
        """Delete the profile, diagnoses, photos, expert requests and feedback of one user."""

    # diagnoses
    def add_diagnosis(self, record: dict) -> None: ...
    def get_diagnosis(self, id: str) -> Optional[dict]: ...
    def list_diagnoses(self, uid: str, limit: int) -> list: ...
    def delete_diagnosis(self, record: dict) -> None:
        """Also delete its photo, expert request and feedback."""

    # photos
    can_save_photos: bool
    def save_photo(self, uid: str, diagnosis_id: str, jpeg: bytes) -> None: ...
    def get_photo(self, uid: str, diagnosis_id: str) -> Optional[bytes]: ...
    def delete_photo(self, uid: str, diagnosis_id: str) -> None: ...

    def delete_photos(self, uid: str) -> None:
        """Delete all photos of one user, but keep the results."""

    # expert requests
    def add_request(self, record: dict) -> bool:
        """Return False if this diagnosis already has a request."""
    def get_request(self, id: str) -> Optional[dict]: ...
    def list_requests(self, limit: int, uid: str = None, expert_id: str = None) -> list: ...
    def assign_request(self, id: str, expert_id: str) -> Optional[dict]:
        """Return the new record, or None if it is missing or already answered."""
    def reply_request(self, id: str, expert_id: str, reply: dict) -> Optional[dict]:
        """Return the new record, or None if it is not an open case of this expert."""
    def open_cases(self) -> list:
        """The expert id of every open case. An expert with two cases is in the list twice."""
    def release_expert(self, expert_id: str) -> list:
        """Take all cases away from an expert. Return the open ones, which now wait."""

    # feedback
    def save_feedback(self, record: dict) -> None: ...


def photo_path(uid, diagnosis_id):
    return f"photos/{uid}/{diagnosis_id}.jpg"
