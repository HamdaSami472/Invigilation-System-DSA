import json

teachers = {}
rooms = {}
slots = {}
availability = {}
assignments = []
history = []
next_id = {"teacher": 1, "room": 1, "slot": 1}


def clear_all():
    """Reset every in-memory collection and ID counter."""
    teachers.clear()
    rooms.clear()
    slots.clear()
    availability.clear()
    assignments.clear()
    history.clear()
    next_id["teacher"] = 1
    next_id["room"] = 1
    next_id["slot"] = 1


def save_to_json(path="data.json"):
    """Serialize in-memory state to JSON, converting availability sets to lists."""
    availability_lists = {}
    for teacher_id in availability:
        availability_lists[teacher_id] = sorted(list(availability[teacher_id]))

    payload = {
        "teachers": teachers,
        "rooms": rooms,
        "slots": slots,
        "availability": availability_lists,
        "assignments": assignments,
        "history": history,
        "next_id": next_id,
    }
    with open(path, "w", encoding="utf-8") as output_file:
        json.dump(payload, output_file, indent=2)


def load_from_json(path="data.json"):
    """Load state from JSON and restore availability lists back to sets."""
    with open(path, "r", encoding="utf-8") as input_file:
        payload = json.load(input_file)

    clear_all()
    teachers.update(payload.get("teachers", {}))
    rooms.update(payload.get("rooms", {}))
    slots.update(payload.get("slots", {}))

    raw_availability = payload.get("availability", {})
    for teacher_id in raw_availability:
        availability[teacher_id] = set(raw_availability[teacher_id])

    for teacher_id in teachers:
        if teacher_id not in availability:
            availability[teacher_id] = set()

    assignments.extend(payload.get("assignments", []))
    history.extend(payload.get("history", []))

    loaded_next_id = payload.get("next_id", {})
    next_id["teacher"] = loaded_next_id.get("teacher", 1)
    next_id["room"] = loaded_next_id.get("room", 1)
    next_id["slot"] = loaded_next_id.get("slot", 1)
