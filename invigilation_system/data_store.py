import json

teachers = {}
rooms = {}
slots = {}
teacher_windows = {}
assignments = []
history = []
pings = []
next_id = {"teacher": 1, "room": 1, "slot": 1, "ping": 1}


def clear_all():
    """Reset every in-memory collection and ID counter."""
    teachers.clear()
    rooms.clear()
    slots.clear()
    teacher_windows.clear()
    assignments.clear()
    history.clear()
    pings.clear()
    next_id["teacher"] = 1
    next_id["room"] = 1
    next_id["slot"] = 1
    next_id["ping"] = 1


def _is_valid_hhmm(value):
    if len(value) != 5 or value[2] != ":":
        return False
    hours_part = value[0:2]
    minutes_part = value[3:5]
    if not hours_part.isdigit() or not minutes_part.isdigit():
        return False
    hours_num = int(hours_part)
    minutes_num = int(minutes_part)
    if hours_num < 0 or hours_num > 23 or minutes_num < 0 or minutes_num > 59:
        return False
    return True


def teacher_available_in_slot(teacher_id, slot_id):
    """Return True if teacher_id has no windows or any window covers slot_id's day and time."""
    if slot_id not in slots:
        return False
    windows = teacher_windows.get(teacher_id)
    if not windows:
        return True
    slot = slots[slot_id]
    slot_time = slot.get("time", "")
    parts = slot_time.split("-")
    if len(parts) != 2:
        return False
    slot_start = parts[0].strip()
    slot_end = parts[1].strip()
    if not _is_valid_hhmm(slot_start) or not _is_valid_hhmm(slot_end):
        return False
    if slot_start > slot_end:
        return False
    for window in windows:
        if window.get("day") == slot.get("day"):
            window_start = window.get("start", "").strip()
            window_end = window.get("end", "").strip()
            if _is_valid_hhmm(window_start) and _is_valid_hhmm(window_end):
                if slot_start >= window_start and slot_end <= window_end:
                    return True
    return False


def save_to_json(path="data.json"):
    """Serialize in-memory state to JSON."""
    payload = {
        "teachers": teachers,
        "rooms": rooms,
        "slots": slots,
        "teacher_windows": teacher_windows,
        "assignments": assignments,
        "history": history,
        "pings": pings,
        "next_id": next_id,
    }
    with open(path, "w", encoding="utf-8") as output_file:
        json.dump(payload, output_file, indent=2)


def load_from_json(path="data.json"):
    """Load state from JSON into the in-memory collections."""
    with open(path, "r", encoding="utf-8") as input_file:
        payload = json.load(input_file)

    clear_all()
    teachers.update(payload.get("teachers", {}))
    rooms.update(payload.get("rooms", {}))
    slots.update(payload.get("slots", {}))
    teacher_windows.update(payload.get("teacher_windows", {}))

    for teacher_id in teachers:
        if teacher_id not in teacher_windows:
            teacher_windows[teacher_id] = []

    assignments.extend(payload.get("assignments", []))
    history.extend(payload.get("history", []))
    pings.extend(payload.get("pings", []))

    loaded_next_id = payload.get("next_id", {})
    next_id["teacher"] = loaded_next_id.get("teacher", 1)
    next_id["room"] = loaded_next_id.get("room", 1)
    next_id["slot"] = loaded_next_id.get("slot", 1)
    next_id["ping"] = loaded_next_id.get("ping", 1)
