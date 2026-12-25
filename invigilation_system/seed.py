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

TIME_WINDOWS = ["09:00-11:00", "11:00-13:00", "14:00-16:00"]

SUBJECTS = [
    "Data Structures",
    "Algorithms",
    "Operating Systems",
    "Database Systems",
    "Computer Networks",
    "Software Engineering",
    "Discrete Mathematics",
    "Programming Fundamentals",
    "Computer Architecture",
    "Digital Logic",
    "Linear Algebra",
]


def seed_data():
    """Populate the in-memory store with 12 teachers, 3 rooms, 4 slots, and time windows."""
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
        ("Sir Ahmed", "Assistant Professor", ["Artificial Intelligence"]),
        ("Maam Sana", "Assistant Lecturer", ["Web Technologies"]),
        ("Sir Bilal", "Teaching Fellow", ["Calculus"]),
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
        data_store.teacher_windows[teacher_id] = []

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
        ("Monday", TIME_WINDOWS[0], "Data Structures", ["1", "2"], "2026-05-11", "1"),
        ("Monday", TIME_WINDOWS[2], "Operating Systems", ["1", "3"], "2026-05-11", "2"),
        ("Tuesday", TIME_WINDOWS[1], "Database Systems", ["2", "3"], "2026-05-12", "5"),
        ("Tuesday", TIME_WINDOWS[2], "Computer Networks", ["1", "3"], "2026-05-12", "3"),
    ]

    for day, time, subject, room_ids, exam_date, supervisor_id in slot_roster:
        slot_id = str(data_store.next_id["slot"])
        data_store.next_id["slot"] = data_store.next_id["slot"] + 1
        data_store.slots[slot_id] = {
            "day": day,
            "time": time,
            "subject": subject,
            "room_ids": list(room_ids),
            "exam_date": exam_date,
            "supervisor_id": supervisor_id,
        }

    window_pairs = [
        (0, 1),
        (0, 2),
        (0, 3),
        (1, 2),
        (1, 3),
        (2, 3),
        (0, 1),
        (0, 2),
        (0, 3),
        (1, 2),
        (1, 3),
        (2, 3),
    ]
    random.seed(42)
    random.shuffle(window_pairs)

    slot_ids = list(data_store.slots.keys())
    teacher_ids = list(data_store.teachers.keys())
    for index in range(len(teacher_ids)):
        teacher_id = teacher_ids[index]
        first_slot_index, second_slot_index = window_pairs[index]
        for slot_index in (first_slot_index, second_slot_index):
            slot = data_store.slots[slot_ids[slot_index]]
            start_time, end_time = slot["time"].split("-")
            data_store.teacher_windows[teacher_id].append(
                {"day": slot["day"], "start": start_time, "end": end_time}
            )
