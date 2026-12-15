import random

import data_store

CADRE_CAPS = {
    "Professor": 3,
    "Assistant Professor": 4,
    "Lecturer": 5,
    "Assistant Lecturer": 6,
    "Teaching Fellow": 6,
    "Teaching Assistant": 7,
}


def seed_data():
    """Populate the in-memory store with 12 teachers, 3 rooms, 4 slots, and availability."""
    data_store.clear_all()

    teacher_roster = [
        ("Sir Nazeef", "Professor", ["Data Structures", "Algorithms"]),
        ("Sir tehseen-ul-haq", "Professor", ["Operating Systems", "Database Systems"]),
        ("Maam Ayesha Altaf", "Professor", ["Computer Networks"]),
        ("Sir tauqeer", "Assistant Professor", ["Software Engineering", "Operating Systems"]),
        ("Sir Samyan", "Lecturer", ["Database Systems"]),
        ("Sir waqas", "Lecturer", ["Discrete Mathematics", "Data Structures"]),
        ("Maam Maidah", "Assistant Lecturer", ["Programming Fundamentals"]),
        ("Maam Tazeem", "Teaching Fellow", ["Computer Architecture", "Digital Logic"]),
        ("Sir Nasim", "Teaching Assistant", ["Linear Algebra"]),
    ]

    for name, cadre, subjects in teacher_roster:
        teacher_id = str(data_store.next_id["teacher"])
        data_store.next_id["teacher"] = data_store.next_id["teacher"] + 1
        data_store.teachers[teacher_id] = {
            "name": name,
            "cadre": cadre,
            "subjects": list(subjects),
            "max_cap": CADRE_CAPS[cadre],
        }
        data_store.availability[teacher_id] = set()

    room_roster = [
        ("N6", 120, "Lecture Theater"),
        ("N10", 80, "Lecture Theater"),
        ("Lab 2", 45, "CS department"),
    ]

    for name, capacity, building in room_roster:
        room_id = str(data_store.next_id["room"])
        data_store.next_id["room"] = data_store.next_id["room"] + 1
        data_store.rooms[room_id] = {
            "name": name,
            "capacity": capacity,
            "building": building,
        }

    slot_roster = [
        ("Monday", "09:00-11:00", "Data Structures", ["1", "2"]),
        ("Monday", "14:00-16:00", "Operating Systems", ["1", "2", "3"]),
        ("Tuesday", "09:00-11:00", "Database Systems", ["2", "3"]),
        ("Tuesday", "14:00-16:00", "Computer Networks", ["1", "3"]),
    ]

    for day, time, subject, room_ids in slot_roster:
        slot_id = str(data_store.next_id["slot"])
        data_store.next_id["slot"] = data_store.next_id["slot"] + 1
        data_store.slots[slot_id] = {
            "day": day,
            "time": time,
            "subject": subject,
            "room_ids": list(room_ids),
        }

    random.seed(42)
    for teacher_id in data_store.teachers:
        for slot_id in data_store.slots:
            if random.random() < 0.65:
                data_store.availability[teacher_id].add(slot_id)
