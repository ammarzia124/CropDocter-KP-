"""Saves records in Cloud Firestore and photos in Cloud Storage."""
from firebase_admin import firestore, storage
from google.api_core.exceptions import AlreadyExists, NotFound
from google.cloud.firestore_v1.base_query import FieldFilter

from backend.storage import photo_path

BATCH_SIZE = 400  # Firestore allows 500 changes in one batch


def _where(query, field, value):
    return query.where(filter=FieldFilter(field, "==", value))


class FirebaseStore:
    def __init__(self, app, bucket_name=""):
        self._db = firestore.client(app)
        self._bucket = storage.bucket(bucket_name, app) if bucket_name else None
        self.can_save_photos = self._bucket is not None
        self._users = self._db.collection("users")
        self._diagnoses = self._db.collection("diagnoses")
        self._requests = self._db.collection("expert_requests")
        self._feedback = self._db.collection("feedback")

    # users
    def get_user(self, uid):
        return self._users.document(uid).get().to_dict()

    def save_user(self, uid, changes):
        self._users.document(uid).set(changes, merge=True)

    def list_experts(self):
        return [{"uid": d.id, **d.to_dict()}
                for d in _where(self._users, "role", "expert").stream()]

    def delete_account_data(self, uid):
        if self._bucket:  # photos first: if this fails, the user can simply try again
            for blob in self._bucket.list_blobs(prefix=f"photos/{uid}/"):
                self._delete_blob(blob)
        for table in (self._requests, self._feedback, self._diagnoses):
            while docs := _where(table, "uid", uid).limit(BATCH_SIZE).get():
                batch = self._db.batch()
                for doc in docs:
                    batch.delete(doc.reference)
                batch.commit()
        self._users.document(uid).delete()

    # diagnoses
    def add_diagnosis(self, record):
        self._diagnoses.document(record["id"]).set(record)

    def get_diagnosis(self, id):
        return self._diagnoses.document(id).get().to_dict()

    def list_diagnoses(self, uid, limit):
        return self._newest(_where(self._diagnoses, "uid", uid), limit)

    def delete_diagnosis(self, record):
        self.delete_photo(record["uid"], record["id"])
        batch = self._db.batch()
        for table in (self._requests, self._feedback, self._diagnoses):
            batch.delete(table.document(record["id"]))
        batch.commit()

    # photos
    def save_photo(self, uid, diagnosis_id, jpeg):
        self._bucket.blob(photo_path(uid, diagnosis_id)).upload_from_string(
            jpeg, content_type="image/jpeg")

    def get_photo(self, uid, diagnosis_id):
        if not self._bucket:
            return None
        try:
            return self._bucket.blob(photo_path(uid, diagnosis_id)).download_as_bytes()
        except NotFound:
            return None

    def delete_photo(self, uid, diagnosis_id):
        if self._bucket:
            self._delete_blob(self._bucket.blob(photo_path(uid, diagnosis_id)))

    def delete_photos(self, uid):
        if self._bucket:
            for blob in self._bucket.list_blobs(prefix=f"photos/{uid}/"):
                self._delete_blob(blob)
        writer = self._db.bulk_writer()
        for doc in _where(self._diagnoses, "uid", uid).select(["photo_saved"]).stream():
            if doc.to_dict().get("photo_saved"):
                writer.update(doc.reference, {"photo_saved": False})
        writer.close()

    @staticmethod
    def _delete_blob(blob):
        try:
            blob.delete()
        except NotFound:
            pass  # already deleted

    # expert requests
    def add_request(self, record):
        try:
            self._requests.document(record["id"]).create(record)
            return True
        except AlreadyExists:
            return False

    def get_request(self, id):
        return self._requests.document(id).get().to_dict()

    def list_requests(self, limit, uid=None, expert_id=None):
        query = self._requests
        if uid:
            query = _where(query, "uid", uid)
        if expert_id:
            query = _where(query, "expert_id", expert_id)
        return self._newest(query, limit)

    def assign_request(self, id, expert_id):
        return self._change_request(
            id, lambda r: r["status"] != "answered", {"status": "assigned", "expert_id": expert_id})

    def reply_request(self, id, expert_id, reply):
        return self._change_request(
            id, lambda r: r["status"] == "assigned" and r["expert_id"] == expert_id,
            {"status": "answered", **reply})

    def _change_request(self, id, allowed, changes):
        """Check and change in one transaction, so two people cannot answer the same case."""
        ref = self._requests.document(id)

        @firestore.transactional
        def run(transaction):
            record = ref.get(transaction=transaction).to_dict()
            if record is None or not allowed(record):
                return None
            transaction.update(ref, changes)
            return {**record, **changes}

        return run(self._db.transaction())

    def open_cases(self):
        query = _where(self._requests, "status", "assigned").select(["expert_id"])
        return [d.to_dict()["expert_id"] for d in query.stream()]

    def release_expert(self, expert_id):
        still_open = []
        while docs := _where(self._requests, "expert_id", expert_id).limit(BATCH_SIZE).get():
            batch = self._db.batch()
            for doc in docs:
                record, changes = doc.to_dict(), {"expert_id": None}
                if record["status"] == "assigned":
                    changes["status"] = "waiting"
                    still_open.append({**record, **changes})
                batch.update(doc.reference, changes)
            batch.commit()
        return still_open

    # feedback
    def save_feedback(self, record):
        self._feedback.document(record["id"]).set(record)

    @staticmethod
    def _newest(query, limit):
        query = query.order_by("created_at", direction=firestore.Query.DESCENDING).limit(limit)
        return [d.to_dict() for d in query.stream()]
