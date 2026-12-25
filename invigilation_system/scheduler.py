import random

import data_store
from graph import Graph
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


def build_supervisor_busy_dates():
    """Return a dict mapping each supervisor teacher ID to the set of exam dates they supervise."""
    supervisor_busy_dates = {}
    for slot in data_store.slots.values():
        supervisor_id = slot.get("supervisor_id", "")
        exam_date = slot.get("exam_date", "")
        if supervisor_id != "" and exam_date != "":
            if supervisor_id not in supervisor_busy_dates:
                supervisor_busy_dates[supervisor_id] = set()
            supervisor_busy_dates[supervisor_id].add(exam_date)
    return supervisor_busy_dates


def build_conflict_graph():
    """Return an undirected Graph linking teachers who teach the same subject."""
    conflict_graph = Graph()
    for teacher_id in data_store.teachers:
        conflict_graph.add_node(teacher_id)
    subject_map = build_subject_exclusion_map()
    for teacher_set in subject_map.values():
        teacher_list = list(teacher_set)
        for index_a in range(len(teacher_list)):
            for index_b in range(index_a + 1, len(teacher_list)):
                conflict_graph.add_edge(teacher_list[index_a], teacher_list[index_b])
    return conflict_graph


def build_collaboration_graph():
    """Return an undirected Graph linking teachers assigned together in the same room and slot."""
    collaboration_graph = Graph()
    for teacher_id in data_store.teachers:
        collaboration_graph.add_node(teacher_id)
    for assignment in data_store.assignments:
        teacher_ids = assignment.get("teacher_ids", [])
        for index_a in range(len(teacher_ids)):
            for index_b in range(index_a + 1, len(teacher_ids)):
                collaboration_graph.add_edge(teacher_ids[index_a], teacher_ids[index_b])
    return collaboration_graph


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


def find_eligible_teachers(
    slot_id,
    subject,
    assigned_this_slot,
    duties,
    max_caps,
    subject_map,
    supervisor_busy_dates=None,
):
    """Return teacher IDs eligible for an assignment in the given slot and subject."""
    if supervisor_busy_dates is None:
        supervisor_busy_dates = build_supervisor_busy_dates()
    slot = data_store.slots[slot_id]
    slot_exam_date = slot.get("exam_date", "")
    eligible = []
    for teacher_id in data_store.teachers:
        if teacher_id in assigned_this_slot:
            continue
        if teacher_id in subject_map.get(subject, set()):
            continue
        if duties[teacher_id] >= max_caps[teacher_id]:
            continue
        if teacher_id in supervisor_busy_dates and slot_exam_date != "" and slot_exam_date in supervisor_busy_dates[teacher_id]:
            continue
        if not data_store.teacher_available_in_slot(teacher_id, slot_id):
            continue
        eligible.append(teacher_id)
    return eligible


def _slot_sort_key(slot_id):
    slot = data_store.slots[slot_id]
    exam_date = slot.get("exam_date", "")
    if exam_date != "":
        return (exam_date, slot["time"], int(slot_id))
    return (slot["day"], slot["time"], int(slot_id))


def run_assignment(randomize=False):
    """Assign two invigilators per room across all exam slots using Queue, MinHeap, and Stack."""
    data_store.assignments.clear()
    data_store.history.clear()

    subject_map = build_subject_exclusion_map()
    supervisor_busy_dates = build_supervisor_busy_dates()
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
                supervisor_busy_dates,
            )

            candidate_heap = MinHeap()
            for teacher_id in eligible_teachers:
                if randomize:
                    priority_key = (
                        duties[teacher_id] / max_caps[teacher_id],
                        duties[teacher_id],
                        random.random(),
                        teacher_id,
                    )
                else:
                    priority_key = (
                        duties[teacher_id] / max_caps[teacher_id],
                        duties[teacher_id],
                        teacher_id,
                    )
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

    assigned_this_slot = set()
    for assignment in data_store.assignments:
        if assignment["slot_id"] == slot_id:
            for assigned_teacher_id in assignment["teacher_ids"]:
                assigned_this_slot.add(assigned_teacher_id)

    duties = get_current_duties()
    duties[teacher_id] = duties[teacher_id] - 1

    max_caps = {}
    for candidate_id in data_store.teachers:
        max_caps[candidate_id] = data_store.teachers[candidate_id]["max_cap"]

    subject_map = build_subject_exclusion_map()
    supervisor_busy_dates = build_supervisor_busy_dates()
    slot = data_store.slots[slot_id]
    eligible_teachers = find_eligible_teachers(
        slot_id,
        slot["subject"],
        assigned_this_slot,
        duties,
        max_caps,
        subject_map,
        supervisor_busy_dates,
    )

    replacement_heap = MinHeap()
    for candidate_id in eligible_teachers:
        priority_key = (duties[candidate_id] / max_caps[candidate_id], duties[candidate_id], candidate_id)
        replacement_heap.push(candidate_id, priority_key)

    if replacement_heap.is_empty():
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

    get_current_duties()
    return {"success": True, "message": "undid last action"}


def verify_schedule():
    """Run all six schedule integrity checks and return a list of check results."""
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
            if not data_store.teacher_available_in_slot(teacher_id, slot_id):
                unavailable_assigned.append(teacher_id)

    supervisor_busy_dates = build_supervisor_busy_dates()
    supervisor_conflicts = []
    for assignment in data_store.assignments:
        slot_id = assignment["slot_id"]
        if slot_id not in data_store.slots:
            continue
        slot_exam_date = data_store.slots[slot_id].get("exam_date", "")
        if slot_exam_date == "":
            continue
        for teacher_id in assignment["teacher_ids"]:
            if teacher_id in supervisor_busy_dates and slot_exam_date in supervisor_busy_dates[teacher_id]:
                supervisor_conflicts.append(slot_id + ":" + teacher_id)

    conflict_graph = build_conflict_graph()
    slot_teachers = {}
    for assignment in data_store.assignments:
        slot_id = assignment["slot_id"]
        if slot_id not in slot_teachers:
            slot_teachers[slot_id] = []
        for teacher_id in assignment["teacher_ids"]:
            if teacher_id not in slot_teachers[slot_id]:
                slot_teachers[slot_id].append(teacher_id)
    shared_slot_conflicts = []
    for slot_id in slot_teachers:
        teacher_list = slot_teachers[slot_id]
        for index_a in range(len(teacher_list)):
            for index_b in range(index_a + 1, len(teacher_list)):
                first_id = teacher_list[index_a]
                second_id = teacher_list[index_b]
                if conflict_graph.has_edge(first_id, second_id):
                    shared_slot_conflicts.append(slot_id + ":" + first_id + "-" + second_id)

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
        {
            "name": "No supervisor invigilates on their paper's day",
            "passed": len(supervisor_conflicts) == 0,
            "detail": "ok" if len(supervisor_conflicts) == 0 else ", ".join(supervisor_conflicts),
        },
        {
            "name": "No conflicting teachers share a slot",
            "passed": len(shared_slot_conflicts) == 0,
            "detail": "ok" if len(shared_slot_conflicts) == 0 else ", ".join(shared_slot_conflicts),
        },
    ]
    return checks
