"""Keeps everything in memory. For tests and your own computer: a restart deletes all data."""
import threading
from copy import deepcopy

from backend.storage import photo_path


class MemoryStore:
    can_save_photos = True

    def __init__(self):
        self.users, self.diagnoses, self.requests, self.feedback = {}, {}, {}, {}
        self.photos = {}
        self._lock = threading.RLock()

    # users
    def get_user(self, uid):
        return deepcopy(self.users.get(uid))

    def save_user(self, uid, changes):
        with self._lock:
            self.users.setdefault(uid, {}).update(deepcopy(changes))

    def list_experts(self):
        with self._lock:
            return [{"uid": uid, **u} for uid, u in self.users.items() if u.get("role") == "expert"]

    def delete_account_data(self, uid):
        with self._lock:
            for path in [p for p in self.photos if p.startswith(f"photos/{uid}/")]:
                del self.photos[path]
            for table in (self.diagnoses, self.requests, self.feedback):
                for id in [id for id, r in table.items() if r["uid"] == uid]:
                    del table[id]
            self.users.pop(uid, None)

    # diagnoses
    def add_diagnosis(self, record):
        with self._lock:
            self.diagnoses[record["id"]] = deepcopy(record)

    def get_diagnosis(self, id):
        return deepcopy(self.diagnoses.get(id))

    def list_diagnoses(self, uid, limit):
        return self._newest(self.diagnoses, limit, uid=uid)

    def delete_diagnosis(self, record):
        with self._lock:
            self.delete_photo(record["uid"], record["id"])
            for table in (self.requests, self.feedback, self.diagnoses):
                table.pop(record["id"], None)

    # photos
    def save_photo(self, uid, diagnosis_id, jpeg):
        with self._lock:
            self.photos[photo_path(uid, diagnosis_id)] = jpeg

    def get_photo(self, uid, diagnosis_id):
        return self.photos.get(photo_path(uid, diagnosis_id))

    def delete_photo(self, uid, diagnosis_id):
        with self._lock:
            self.photos.pop(photo_path(uid, diagnosis_id), None)

    def delete_photos(self, uid):
        with self._lock:
            for path in [p for p in self.photos if p.startswith(f"photos/{uid}/")]:
                del self.photos[path]
            for record in self.diagnoses.values():
                if record["uid"] == uid:
                    record["photo_saved"] = False

    # expert requests
    def add_request(self, record):
        with self._lock:
            if record["id"] in self.requests:
                return False
            self.requests[record["id"]] = deepcopy(record)
            return True

    def get_request(self, id):
        return deepcopy(self.requests.get(id))

    def list_requests(self, limit, uid=None, expert_id=None):
        filters = {"uid": uid, "expert_id": expert_id}
        return self._newest(self.requests, limit, **{k: v for k, v in filters.items() if v})

    def assign_request(self, id, expert_id):
        with self._lock:
            request = self.requests.get(id)
            if request is None or request["status"] == "answered":
                return None
            request.update(status="assigned", expert_id=expert_id)
            return deepcopy(request)

    def reply_request(self, id, expert_id, reply):
        with self._lock:
            request = self.requests.get(id)
            if (request is None or request["status"] != "assigned"
                    or request["expert_id"] != expert_id):
                return None
            request.update(status="answered", **reply)
            return deepcopy(request)

    def open_cases(self):
        with self._lock:
            return [r["expert_id"] for r in self.requests.values() if r["status"] == "assigned"]

    def release_expert(self, expert_id):
        with self._lock:
            mine = [r for r in self.requests.values() if r["expert_id"] == expert_id]
            still_open = [r for r in mine if r["status"] == "assigned"]
            for request in mine:
                request["expert_id"] = None
            for request in still_open:
                request["status"] = "waiting"
            return deepcopy(still_open)

    # feedback
    def save_feedback(self, record):
        with self._lock:
            self.feedback[record["id"]] = deepcopy(record)

    def _newest(self, table, limit, **filters):
        with self._lock:
            found = [r for r in table.values() if all(r[k] == v for k, v in filters.items())]
            return deepcopy(sorted(found, key=lambda r: r["created_at"], reverse=True)[:limit])
