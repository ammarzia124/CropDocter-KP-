"""Decides which expert gets a case."""
from collections import Counter


def choose_expert(store, not_this_uid):
    """Return the active expert with the fewest open cases, or None."""
    experts = [e["uid"] for e in store.list_experts()
               if e.get("active", True) and e["uid"] != not_this_uid]
    if not experts:
        return None
    open_cases = Counter(store.open_cases())
    return min(experts, key=lambda uid: open_cases[uid])


def hand_over_cases(store, expert_id):
    """An expert leaves: give the open cases to other experts. Call it after the role is gone."""
    for request in store.release_expert(expert_id):
        new_expert = choose_expert(store, request["uid"])
        if new_expert:
            store.assign_request(request["id"], new_expert)
