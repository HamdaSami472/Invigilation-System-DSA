import data_store
from structures import MinHeap, Queue, Stack


def build_subject_exclusion_map():
    """Return a dict mapping each subject to the set of teacher IDs who teach it."""
    subject_map = {}
    for teacher_id in data_store.teachers:
        teacher = data_store.teachers[teacher_id]
        for subject in teacher["subjects"]:
            if subject not in subject_map:
                subject_map[subject] = set()
            subject_map[subject].add(teacher_id)
    return subject_map


def get_current_duties():
    """Count current assigned duties per teacher ID from data_store.assignments."""
    duties = {}
    for teacher_id in data_store.teachers:
        duties[teacher_id] = 0
    for assignment in data_store.assignments:
        for teacher_id in assignment["teacher_ids"]:
            if teacher_id in duties:
                duties[teacher_id] = duties[teacher_id] + 1
    return duties


def find_eligible_teachers(slot_id, subject, assigned_this_slot, duties, max_caps, subject_map):
    """Return teacher IDs eligible for an assignment in the given slot and subject."""
    excluded_teachers = subject_map.get(subject, set())
    eligible_teachers = []
    for teacher_id in data_store.teachers:
        available_slots = data_store.availability.get(teacher_id, set())
        if slot_id not in available_slots:
            continue
        if teacher_id in excluded_teachers:
            continue
        if teacher_id in assigned_this_slot:
            continue
        if duties[teacher_id] >= max_caps[teacher_id]:
            continue
        eligible_teachers.append(teacher_id)
    return eligible_teachers


def _slot_sort_key(slot_id):
    slot = data_store.slots[slot_id]
    return (slot["day"], slot["time"], int(slot_id))


def run_assignment():
    """Assign two invigilators per room across all exam slots using Queue, MinHeap, and Stack."""
    data_store.assignments.clear()
    data_store.history.clear()

    subject_map = build_subject_exclusion_map()
    duties = get_current_duties()
    max_caps = {}
    for teacher_id in data_store.teachers:
        max_caps[teacher_id] = data_store.teachers[teacher_id]["max_cap"]

    slot_queue = Queue()
    sorted_slot_ids = sorted(list(data_store.slots.keys()), key=_slot_sort_key)
    for slot_id in sorted_slot_ids:
        slot_queue.enqueue(slot_id)

    history_stack = Stack()
    warnings = []

    while not slot_queue.is_empty():
        slot_id = slot_queue.dequeue()
        slot = data_store.slots[slot_id]
        assigned_this_slot = set()

        for room_id in slot["room_ids"]:
            if room_id not in data_store.rooms:
                continue
            eligible_teachers = find_eligible_teachers(
                slot_id,
                slot["subject"],
                assigned_this_slot,
                duties,
                max_caps,
                subject_map,
            )

            candidate_heap = MinHeap()
            for teacher_id in eligible_teachers:
                priority_key = (duties[teacher_id] / max_caps[teacher_id], duties[teacher_id], teacher_id)
                candidate_heap.push(teacher_id, priority_key)

            if candidate_heap.size() < 2:
                room_name = data_store.rooms[room_id]["name"]
                warnings.append(
                    "Not enough eligible teachers for slot " + slot_id + " in " + room_name
                )
                continue

            first_pair = candidate_heap.pop_min()
            second_pair = candidate_heap.pop_min()
            first_teacher_id = first_pair[1]
            second_teacher_id = second_pair[1]

            duties[first_teacher_id] = duties[first_teacher_id] + 1
            duties[second_teacher_id] = duties[second_teacher_id] + 1
            assigned_this_slot.add(first_teacher_id)
            assigned_this_slot.add(second_teacher_id)

            record = {
                "slot_id": slot_id,
                "room_id": room_id,
                "teacher_ids": [first_teacher_id, second_teacher_id],
            }
            data_store.assignments.append(record)
            history_stack.push(
                {
                    "type": "assignment",
                    "slot_id": slot_id,
                    "room_id": room_id,
                    "teacher_ids": [first_teacher_id, second_teacher_id],
                }
            )

    for entry in history_stack.items:
        data_store.history.append(entry)

    return {"warnings": warnings}


def transfer_duty(slot_id, teacher_id):
    """Reassign a teacher's duty in slot_id to the best eligible replacement."""
    target_assignment = None
    for assignment in data_store.assignments:
        if assignment["slot_id"] == slot_id and teacher_id in assignment["teacher_ids"]:
            target_assignment = assignment
            break

    if target_assignment is None:
        return {"success": False, "message": "assignment not found for selected slot and teacher"}

    if teacher_id not in data_store.availability:
        data_store.availability[teacher_id] = set()
    was_available = slot_id in data_store.availability[teacher_id]
    if was_available:
        data_store.availability[teacher_id].remove(slot_id)

    assigned_this_slot = set()
    for assignment in data_store.assignments:
        if assignment["slot_id"] == slot_id:
            for assigned_teacher_id in assignment["teacher_ids"]:
                if assigned_teacher_id != teacher_id:
                    assigned_this_slot.add(assigned_teacher_id)

    duties = get_current_duties()
    duties[teacher_id] = duties[teacher_id] - 1

    max_caps = {}
    for candidate_id in data_store.teachers:
        max_caps[candidate_id] = data_store.teachers[candidate_id]["max_cap"]

    subject_map = build_subject_exclusion_map()
    slot = data_store.slots[slot_id]
    eligible_teachers = find_eligible_teachers(
        slot_id,
        slot["subject"],
        assigned_this_slot,
        duties,
        max_caps,
        subject_map,
    )

    replacement_heap = MinHeap()
    for candidate_id in eligible_teachers:
        priority_key = (duties[candidate_id] / max_caps[candidate_id], duties[candidate_id], candidate_id)
        replacement_heap.push(candidate_id, priority_key)

    if replacement_heap.is_empty():
        if was_available:
            data_store.availability[teacher_id].add(slot_id)
        return {"success": False, "message": "no eligible replacement"}

    best_pair = replacement_heap.pop_min()
    new_teacher_id = best_pair[1]

    updated_teachers = []
    for assigned_teacher_id in target_assignment["teacher_ids"]:
        if assigned_teacher_id == teacher_id:
            updated_teachers.append(new_teacher_id)
        else:
            updated_teachers.append(assigned_teacher_id)
    target_assignment["teacher_ids"] = updated_teachers
    duties[new_teacher_id] = duties[new_teacher_id] + 1

    data_store.history.append(
        {
            "type": "transfer",
            "slot_id": slot_id,
            "room_id": target_assignment["room_id"],
            "old_teacher": teacher_id,
            "new_teacher": new_teacher_id,
        }
    )
    return {"success": True, "message": "transferred"}


def undo_last():
    """Undo the most recent assignment or transfer recorded in data_store.history."""
    if len(data_store.history) == 0:
        return {"success": False, "message": "nothing to undo"}

    history_stack = Stack()
    for entry in data_store.history:
        history_stack.push(entry)

    last_entry = history_stack.pop()
    data_store.history.clear()
    for remaining_entry in history_stack.items:
        data_store.history.append(remaining_entry)

    if last_entry["type"] == "assignment":
        updated_assignments = []
        removed = False
        for assignment in data_store.assignments:
            same_slot = assignment["slot_id"] == last_entry["slot_id"]
            same_room = assignment["room_id"] == last_entry["room_id"]
            same_teachers = assignment["teacher_ids"] == last_entry["teacher_ids"]
            if not removed and same_slot and same_room and same_teachers:
                removed = True
                continue
            updated_assignments.append(assignment)
        data_store.assignments.clear()
        for assignment in updated_assignments:
            data_store.assignments.append(assignment)

    elif last_entry["type"] == "transfer":
        for assignment in data_store.assignments:
            if assignment["slot_id"] == last_entry["slot_id"] and assignment["room_id"] == last_entry["room_id"]:
                restored_teachers = []
                for assigned_teacher_id in assignment["teacher_ids"]:
                    if assigned_teacher_id == last_entry["new_teacher"]:
                        restored_teachers.append(last_entry["old_teacher"])
                    else:
                        restored_teachers.append(assigned_teacher_id)
                assignment["teacher_ids"] = restored_teachers
                break
        old_teacher_id = last_entry["old_teacher"]
        if old_teacher_id not in data_store.availability:
            data_store.availability[old_teacher_id] = set()
        data_store.availability[old_teacher_id].add(last_entry["slot_id"])

    get_current_duties()
    return {"success": True, "message": "undid last action"}


def verify_schedule():
    """Run all five schedule integrity checks and return a list of check results."""
    assignment_by_slot_room = {}
    for assignment in data_store.assignments:
        pair_key = assignment["slot_id"] + ":" + assignment["room_id"]
        assignment_by_slot_room[pair_key] = assignment["teacher_ids"]

    bad_room_counts = []
    for slot_id in data_store.slots:
        slot = data_store.slots[slot_id]
        for room_id in slot["room_ids"]:
            pair_key = slot_id + ":" + room_id
            assigned_list = assignment_by_slot_room.get(pair_key, [])
            if len(assigned_list) != 2:
                bad_room_counts.append(pair_key)

    duplicate_in_slot = []
    seen_by_slot = {}
    for assignment in data_store.assignments:
        slot_id = assignment["slot_id"]
        if slot_id not in seen_by_slot:
            seen_by_slot[slot_id] = set()
        for teacher_id in assignment["teacher_ids"]:
            if teacher_id in seen_by_slot[slot_id]:
                duplicate_in_slot.append(slot_id + ":" + teacher_id)
            else:
                seen_by_slot[slot_id].add(teacher_id)

    own_subject_conflicts = []
    for assignment in data_store.assignments:
        slot_id = assignment["slot_id"]
        if slot_id not in data_store.slots:
            continue
        slot_subject = data_store.slots[slot_id]["subject"]
        for teacher_id in assignment["teacher_ids"]:
            if teacher_id in data_store.teachers:
                if slot_subject in data_store.teachers[teacher_id]["subjects"]:
                    own_subject_conflicts.append(slot_id + ":" + teacher_id)

    duties = get_current_duties()
    over_cap_teachers = []
    for teacher_id in data_store.teachers:
        if duties[teacher_id] > data_store.teachers[teacher_id]["max_cap"]:
            over_cap_teachers.append(teacher_id)

    unavailable_assigned = []
    for assignment in data_store.assignments:
        slot_id = assignment["slot_id"]
        for teacher_id in assignment["teacher_ids"]:
            available_slots = data_store.availability.get(teacher_id, set())
            if slot_id not in available_slots:
                unavailable_assigned.append(slot_id + ":" + teacher_id)

    checks = [
        {
            "name": "Every room has exactly two invigilators",
            "passed": len(bad_room_counts) == 0,
            "detail": "ok" if len(bad_room_counts) == 0 else ", ".join(bad_room_counts),
        },
        {
            "name": "No teacher appears twice in the same slot",
            "passed": len(duplicate_in_slot) == 0,
            "detail": "ok" if len(duplicate_in_slot) == 0 else ", ".join(duplicate_in_slot),
        },
        {
            "name": "No teacher invigilates their own subject",
            "passed": len(own_subject_conflicts) == 0,
            "detail": "ok" if len(own_subject_conflicts) == 0 else ", ".join(own_subject_conflicts),
        },
        {
            "name": "No teacher over their cadre cap",
            "passed": len(over_cap_teachers) == 0,
            "detail": "ok" if len(over_cap_teachers) == 0 else ", ".join(over_cap_teachers),
        },
        {
            "name": "No unavailable teacher assigned",
            "passed": len(unavailable_assigned) == 0,
            "detail": "ok" if len(unavailable_assigned) == 0 else ", ".join(unavailable_assigned),
        },
    ]
    return checks
