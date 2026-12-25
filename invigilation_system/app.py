import csv
from datetime import datetime
import io
import math
import os

from flask import Flask, Response, flash, jsonify, redirect, render_template, request, session, url_for

import data_store
import scheduler
import seed

app = Flask(__name__)
app.secret_key = "invigilpro-secret-key"

if os.path.exists("data.json"):
    data_store.load_from_json("data.json")
else:
    seed.seed_data()


def _cadre_slug(cadre_name):
    return cadre_name.lower().replace(" ", "-")


def _pending_ping_count():
    count = 0
    for ping in data_store.pings:
        if ping.get("status") == "pending":
            count = count + 1
    return count


def _has_duplicate_slot(day, time, subject, exam_date="", exclude_slot_id=None):
    target_date_key = exam_date.strip().lower() if exam_date.strip() != "" else day.strip().lower()
    target_time = time.strip().lower()
    target_subject = subject.strip().lower()
    for existing_slot_id, existing_slot in data_store.slots.items():
        if exclude_slot_id is not None and existing_slot_id == exclude_slot_id:
            continue
        existing_exam_date = existing_slot.get("exam_date", "").strip().lower()
        existing_date_key = existing_exam_date if existing_exam_date != "" else existing_slot.get("day", "").strip().lower()
        existing_time = existing_slot.get("time", "").strip().lower()
        existing_subject = existing_slot.get("subject", "").strip().lower()
        if existing_date_key == target_date_key and existing_time == target_time and existing_subject == target_subject:
            return True
    return False


@app.context_processor
def inject_global_context():
    return {
        "pending_ping_count": _pending_ping_count(),
        "viewer_id": session.get("viewer_id", ""),
        "nav_teachers": data_store.teachers,
    }


@app.route("/")
def index():
    duties = scheduler.get_current_duties()
    cadre_stats = []
    for cadre_name in seed.CADRE_CAPS:
        teacher_count = 0
        total_cap = 0
        used_duties = 0
        for teacher_id in data_store.teachers:
            teacher = data_store.teachers[teacher_id]
            if teacher["cadre"] == cadre_name:
                teacher_count = teacher_count + 1
                total_cap = total_cap + teacher["max_cap"]
                used_duties = used_duties + duties.get(teacher_id, 0)
        percent = 0
        if total_cap > 0:
            percent = round((used_duties / total_cap) * 100)
        cadre_stats.append({
            "cadre": cadre_name,
            "slug": _cadre_slug(cadre_name),
            "teacher_count": teacher_count,
            "total_cap": total_cap,
            "used_duties": used_duties,
            "percent": percent,
        })
    return render_template(
        "index.html",
        page_title="Dashboard",
        teacher_count=len(data_store.teachers),
        room_count=len(data_store.rooms),
        slot_count=len(data_store.slots),
        assignment_count=len(data_store.assignments),
        cadre_stats=cadre_stats,
    )


@app.route("/teachers", methods=["GET", "POST"])
def teachers():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        cadre = request.form.get("cadre", "").strip()
        subjects = request.form.getlist("subjects")
        if name == "" or cadre not in seed.CADRE_CAPS:
            flash("Enter a valid teacher name and cadre.", "error")
            return redirect(url_for("teachers"))
        teacher_id = str(data_store.next_id["teacher"])
        data_store.next_id["teacher"] = data_store.next_id["teacher"] + 1
        data_store.teachers[teacher_id] = {
            "name": name,
            "cadre": cadre,
            "subjects": subjects,
            "max_cap": seed.CADRE_CAPS[cadre],
        }
        data_store.teacher_windows[teacher_id] = []
        flash("Teacher added.", "success")
        return redirect(url_for("teachers"))
    duties = scheduler.get_current_duties()
    teacher_rows = []
    for teacher_id in data_store.teachers:
        teacher = data_store.teachers[teacher_id]
        teacher_rows.append({
            "id": teacher_id,
            "name": teacher["name"],
            "cadre": teacher["cadre"],
            "slug": _cadre_slug(teacher["cadre"]),
            "subjects": teacher["subjects"],
            "max_cap": teacher["max_cap"],
            "duties": duties.get(teacher_id, 0),
        })
    return render_template(
        "teachers.html",
        page_title="Teachers",
        teacher_rows=teacher_rows,
        cadres=list(seed.CADRE_CAPS.keys()),
        subjects_list=seed.SUBJECTS,
    )


@app.route("/teachers/edit/<teacher_id>", methods=["GET", "POST"])
def edit_teacher(teacher_id):
    if teacher_id not in data_store.teachers:
        flash("Teacher not found.", "error")
        return redirect(url_for("teachers"))
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        cadre = request.form.get("cadre", "").strip()
        subjects = request.form.getlist("subjects")
        if name == "" or cadre not in seed.CADRE_CAPS:
            flash("Enter a valid teacher name and cadre.", "error")
            return redirect(url_for("edit_teacher", teacher_id=teacher_id))
        data_store.teachers[teacher_id] = {
            "name": name,
            "cadre": cadre,
            "subjects": subjects,
            "max_cap": seed.CADRE_CAPS[cadre],
        }
        flash("Teacher updated.", "success")
        return redirect(url_for("teachers"))
    return render_template(
        "teacher_edit.html",
        page_title="Edit Teacher",
        teacher_id=teacher_id,
        teacher=data_store.teachers[teacher_id],
        cadres=list(seed.CADRE_CAPS.keys()),
        subjects_list=seed.SUBJECTS,
    )


@app.route("/teachers/delete/<teacher_id>", methods=["POST"])
def delete_teacher(teacher_id):
    if teacher_id in data_store.teachers:
        del data_store.teachers[teacher_id]
    if teacher_id in data_store.teacher_windows:
        del data_store.teacher_windows[teacher_id]
    for slot_id in data_store.slots:
        if data_store.slots[slot_id].get("supervisor_id") == teacher_id:
            data_store.slots[slot_id]["supervisor_id"] = ""
    remaining_assignments = []
    for assignment in data_store.assignments:
        if teacher_id not in assignment["teacher_ids"]:
            remaining_assignments.append(assignment)
    data_store.assignments[:] = remaining_assignments
    flash("Teacher deleted.", "success")
    return redirect(url_for("teachers"))


@app.route("/rooms", methods=["GET", "POST"])
def rooms():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        building = request.form.get("building", "").strip()
        raw_capacity = request.form.get("capacity", "").strip()
        if name == "" or building == "" or not raw_capacity.isdigit() or int(raw_capacity) <= 0:
            flash("Enter valid room name, positive capacity, and building.", "error")
            return redirect(url_for("rooms"))
        room_id = str(data_store.next_id["room"])
        data_store.next_id["room"] = data_store.next_id["room"] + 1
        data_store.rooms[room_id] = {"name": name, "capacity": int(raw_capacity), "building": building}
        flash("Room added.", "success")
        return redirect(url_for("rooms"))
    return render_template("rooms.html", page_title="Rooms", rooms=data_store.rooms)


@app.route("/rooms/edit/<room_id>", methods=["GET", "POST"])
def edit_room(room_id):
    if room_id not in data_store.rooms:
        flash("Room not found.", "error")
        return redirect(url_for("rooms"))
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        building = request.form.get("building", "").strip()
        raw_capacity = request.form.get("capacity", "").strip()
        if name == "" or building == "" or not raw_capacity.isdigit() or int(raw_capacity) <= 0:
            flash("Enter valid room name, positive capacity, and building.", "error")
            return redirect(url_for("edit_room", room_id=room_id))
        data_store.rooms[room_id] = {"name": name, "capacity": int(raw_capacity), "building": building}
        flash("Room updated.", "success")
        return redirect(url_for("rooms"))
    return render_template(
        "room_edit.html",
        page_title="Edit Room",
        room_id=room_id,
        room=data_store.rooms[room_id],
    )


@app.route("/rooms/delete/<room_id>", methods=["POST"])
def delete_room(room_id):
    if room_id in data_store.rooms:
        del data_store.rooms[room_id]
    for slot_id in data_store.slots:
        room_list = data_store.slots[slot_id]["room_ids"]
        if room_id in room_list:
            updated_rooms = []
            for existing_room_id in room_list:
                if existing_room_id != room_id:
                    updated_rooms.append(existing_room_id)
            data_store.slots[slot_id]["room_ids"] = updated_rooms
    remaining_assignments = []
    for assignment in data_store.assignments:
        if assignment["room_id"] != room_id:
            remaining_assignments.append(assignment)
    data_store.assignments[:] = remaining_assignments
    flash("Room deleted.", "success")
    return redirect(url_for("rooms"))


def _day_from_exam_date(exam_date):
    if exam_date == "":
        return ""
    try:
        parsed_date = datetime.strptime(exam_date, "%Y-%m-%d")
    except ValueError:
        return ""
    return parsed_date.strftime("%A")


@app.route("/slots", methods=["GET", "POST"])
def slots():
    if request.method == "POST":
        day = request.form.get("day", "").strip()
        time = request.form.get("time", "").strip()
        subject = request.form.get("subject", "").strip()
        exam_date = request.form.get("exam_date", "").strip()
        supervisor_id = request.form.get("supervisor_id", "").strip()
        room_ids = request.form.getlist("room_ids")
        if day == "" and exam_date != "":
            day = _day_from_exam_date(exam_date)
        if day == "" or time == "" or subject == "" or len(room_ids) == 0:
            flash("Fill in day, time, subject, and at least one room.", "error")
            return redirect(url_for("slots"))
        if _has_duplicate_slot(day, time, subject, exam_date=exam_date):
            flash("This subject already has an exam scheduled at this date and time.", "error")
            return redirect(url_for("slots"))
        if supervisor_id != "" and supervisor_id not in data_store.teachers:
            supervisor_id = ""
        slot_id = str(data_store.next_id["slot"])
        data_store.next_id["slot"] = data_store.next_id["slot"] + 1
        data_store.slots[slot_id] = {
            "day": day,
            "time": time,
            "subject": subject,
            "room_ids": room_ids,
            "exam_date": exam_date,
            "supervisor_id": supervisor_id,
        }
        flash("Exam slot added.", "success")
        return redirect(url_for("slots"))
    return render_template(
        "slots.html",
        page_title="Exam Slots",
        slots=data_store.slots,
        rooms=data_store.rooms,
        teachers=data_store.teachers,
        subjects_list=seed.SUBJECTS,
    )


@app.route("/slots/edit/<slot_id>", methods=["GET", "POST"])
def edit_slot(slot_id):
    if slot_id not in data_store.slots:
        flash("Exam slot not found.", "error")
        return redirect(url_for("slots"))
    if request.method == "POST":
        day = request.form.get("day", "").strip()
        time = request.form.get("time", "").strip()
        subject = request.form.get("subject", "").strip()
        exam_date = request.form.get("exam_date", "").strip()
        supervisor_id = request.form.get("supervisor_id", "").strip()
        room_ids = request.form.getlist("room_ids")
        if day == "" and exam_date != "":
            day = _day_from_exam_date(exam_date)
        if day == "" or time == "" or subject == "" or len(room_ids) == 0:
            flash("Fill in day, time, subject, and at least one room.", "error")
            return redirect(url_for("edit_slot", slot_id=slot_id))
        if _has_duplicate_slot(day, time, subject, exam_date=exam_date, exclude_slot_id=slot_id):
            flash("This subject already has an exam scheduled at this date and time.", "error")
            return redirect(url_for("edit_slot", slot_id=slot_id))
        if supervisor_id != "" and supervisor_id not in data_store.teachers:
            supervisor_id = ""
        data_store.slots[slot_id] = {
            "day": day,
            "time": time,
            "subject": subject,
            "room_ids": room_ids,
            "exam_date": exam_date,
            "supervisor_id": supervisor_id,
        }
        flash("Exam slot updated.", "success")
        return redirect(url_for("slots"))
    return render_template(
        "slot_edit.html",
        page_title="Edit Exam Slot",
        slot_id=slot_id,
        slot=data_store.slots[slot_id],
        rooms=data_store.rooms,
        teachers=data_store.teachers,
        subjects_list=seed.SUBJECTS,
    )


@app.route("/slots/delete/<slot_id>", methods=["POST"])
def delete_slot(slot_id):
    if slot_id in data_store.slots:
        del data_store.slots[slot_id]
    remaining_assignments = []
    for assignment in data_store.assignments:
        if assignment["slot_id"] != slot_id:
            remaining_assignments.append(assignment)
    data_store.assignments[:] = remaining_assignments
    flash("Exam slot deleted.", "success")
    return redirect(url_for("slots"))


@app.route("/teacher-windows")
def teacher_windows():
    teacher_cards = []
    for teacher_id in data_store.teachers:
        teacher = data_store.teachers[teacher_id]
        teacher_cards.append({
            "id": teacher_id,
            "name": teacher["name"],
            "cadre": teacher["cadre"],
            "slug": _cadre_slug(teacher["cadre"]),
            "windows": data_store.teacher_windows.get(teacher_id, []),
        })
    return render_template(
        "teacher_windows.html",
        page_title="Time Windows",
        teacher_cards=teacher_cards,
        days=["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"],
    )


@app.route("/teacher-windows/add", methods=["POST"])
def add_teacher_window():
    teacher_id = request.form.get("teacher_id", "").strip()
    day = request.form.get("day", "").strip()
    start_time = request.form.get("start", "").strip()
    end_time = request.form.get("end", "").strip()
    if teacher_id not in data_store.teachers or day == "" or start_time == "" or end_time == "":
        flash("Enter valid teacher, day, start time, and end time.", "error")
        return redirect(url_for("teacher_windows"))
    if not data_store._is_valid_hhmm(start_time) or not data_store._is_valid_hhmm(end_time) or start_time > end_time:
        flash("Use 24-hour HH:MM times with start before or equal to end.", "error")
        return redirect(url_for("teacher_windows"))
    if teacher_id not in data_store.teacher_windows:
        data_store.teacher_windows[teacher_id] = []
    data_store.teacher_windows[teacher_id].append({"day": day, "start": start_time, "end": end_time})
    flash("Time window added.", "success")
    return redirect(url_for("teacher_windows"))


@app.route("/teacher-windows/delete", methods=["POST"])
def delete_teacher_window():
    teacher_id = request.form.get("teacher_id", "").strip()
    raw_index = request.form.get("index", "").strip()
    if teacher_id in data_store.teacher_windows and raw_index.isdigit():
        window_index = int(raw_index)
        windows_list = data_store.teacher_windows[teacher_id]
        if 0 <= window_index < len(windows_list):
            windows_list.pop(window_index)
            flash("Time window deleted.", "success")
            return redirect(url_for("teacher_windows"))
    flash("Could not delete time window.", "error")
    return redirect(url_for("teacher_windows"))


@app.route("/run-assignment", methods=["POST"])
def run_assignment():
    result = scheduler.run_assignment(randomize=True)
    if len(result["warnings"]) > 0:
        for warning in result["warnings"]:
            flash(warning, "warning")
    else:
        flash("Assignment completed cleanly.", "success")
    return redirect(url_for("assign"))


@app.route("/shuffle-assignment", methods=["POST"])
def shuffle_assignment():
    result = scheduler.run_assignment(randomize=True)
    if len(result["warnings"]) > 0:
        for warning in result["warnings"]:
            flash(warning, "warning")
    else:
        flash("Shuffled into a fresh valid schedule.", "success")
    return redirect(url_for("assign"))


def _format_exam_date_header(exam_date, day):
    cleaned_date = exam_date.strip()
    cleaned_day = day.strip()
    if cleaned_date != "":
        try:
            parsed_date = datetime.strptime(cleaned_date, "%Y-%m-%d")
            weekday = cleaned_day if cleaned_day != "" else parsed_date.strftime("%A")
            return str(parsed_date.day) + " " + parsed_date.strftime("%B %Y") + " — " + weekday
        except ValueError:
            if cleaned_day != "":
                return cleaned_date + " — " + cleaned_day
            return cleaned_date
    return cleaned_day


def _date_group_sort_key(group):
    if group["exam_date"] != "":
        return (0, group["exam_date"])
    return (1, group["day"].lower())


@app.route("/assign")
def assign():
    assignment_map = {}
    for assignment in data_store.assignments:
        pair_key = assignment["slot_id"] + ":" + assignment["room_id"]
        assignment_map[pair_key] = assignment["teacher_ids"]
    sorted_slot_ids = sorted(list(data_store.slots.keys()), key=scheduler._slot_sort_key)
    grouped_by_date = {}
    for slot_id in sorted_slot_ids:
        slot = data_store.slots[slot_id]
        exam_date = slot.get("exam_date", "").strip()
        day = slot.get("day", "").strip()
        time = slot.get("time", "").strip()
        date_key = exam_date if exam_date != "" else day
        if date_key not in grouped_by_date:
            grouped_by_date[date_key] = {
                "exam_date": exam_date,
                "day": day,
                "header": _format_exam_date_header(exam_date, day),
                "time_map": {},
                "slot_count": 0,
            }
        date_entry = grouped_by_date[date_key]
        if time not in date_entry["time_map"]:
            date_entry["time_map"][time] = []
        supervisor_id = slot.get("supervisor_id", "")
        supervisor_name = ""
        if supervisor_id != "" and supervisor_id in data_store.teachers:
            supervisor_name = data_store.teachers[supervisor_id]["name"]
        room_rows = []
        for room_id in slot["room_ids"]:
            room_name = room_id
            building = ""
            if room_id in data_store.rooms:
                room_name = data_store.rooms[room_id]["name"]
                building = data_store.rooms[room_id].get("building", "")
            pair_key = slot_id + ":" + room_id
            teacher_ids = assignment_map.get(pair_key, [])
            invigilator_names = []
            for teacher_id in teacher_ids:
                if teacher_id in data_store.teachers:
                    invigilator_names.append(data_store.teachers[teacher_id]["name"])
                else:
                    invigilator_names.append("Unknown #" + teacher_id)
            room_rows.append({
                "name": room_name,
                "building": building,
                "invigilator_1": invigilator_names[0] if len(invigilator_names) >= 1 else "",
                "invigilator_2": invigilator_names[1] if len(invigilator_names) >= 2 else "",
                "count": len(invigilator_names),
                "short": len(invigilator_names) < 2,
            })
        date_entry["time_map"][time].append({
            "id": slot_id,
            "subject": slot.get("subject", ""),
            "supervisor_name": supervisor_name,
            "rooms": room_rows,
        })
        date_entry["slot_count"] = date_entry["slot_count"] + 1
    date_groups = []
    for date_entry in grouped_by_date.values():
        time_blocks = []
        for time_label in sorted(date_entry["time_map"].keys()):
            time_blocks.append({
                "time": time_label,
                "slots": date_entry["time_map"][time_label],
            })
        date_groups.append({
            "exam_date": date_entry["exam_date"],
            "day": date_entry["day"],
            "header": date_entry["header"],
            "slot_count": date_entry["slot_count"],
            "time_blocks": time_blocks,
        })
    date_groups.sort(key=_date_group_sort_key)
    checks = scheduler.verify_schedule()
    passed_count = 0
    for check in checks:
        if check["passed"]:
            passed_count = passed_count + 1
    return render_template(
        "assign.html",
        page_title="Assign & Verify",
        slots=data_store.slots,
        date_groups=date_groups,
        teachers=data_store.teachers,
        checks=checks,
        passed_count=passed_count,
        total_checks=len(checks),
        history_count=len(data_store.history),
    )


@app.route("/transfer", methods=["POST"])
def transfer():
    slot_id = request.form.get("slot_id", "").strip()
    teacher_id = request.form.get("teacher_id", "").strip()
    result = scheduler.transfer_duty(slot_id, teacher_id)
    category = "success" if result["success"] else "error"
    flash(result["message"], category)
    return redirect(url_for("assign"))


@app.route("/undo", methods=["POST"])
def undo():
    result = scheduler.undo_last()
    category = "success" if result["success"] else "error"
    flash(result["message"], category)
    return redirect(url_for("assign"))


@app.route("/report")
def report():
    duties = scheduler.get_current_duties()
    report_rows = []
    for teacher_id in data_store.teachers:
        teacher = data_store.teachers[teacher_id]
        duty_count = duties.get(teacher_id, 0)
        max_cap = teacher["max_cap"]
        utilization = round((duty_count / max_cap) * 100, 1) if max_cap > 0 else 0.0
        report_rows.append({
            "id": teacher_id,
            "name": teacher["name"],
            "cadre": teacher["cadre"],
            "slug": _cadre_slug(teacher["cadre"]),
            "duties": duty_count,
            "max_cap": max_cap,
            "utilization": utilization,
        })
    report_rows.sort(key=lambda row: (row["utilization"], row["duties"]), reverse=True)
    return render_template("report.html", page_title="Utilization Report", report_rows=report_rows)


def _schedule_row_key(row):
    return (row["day"], row["time"])


@app.route("/teacher-schedule")
def teacher_schedule():
    query = request.args.get("q", "").strip()
    matches = []
    if query != "":
        duties = scheduler.get_current_duties()
        lowered_query = query.lower()
        for teacher_id in data_store.teachers:
            teacher = data_store.teachers[teacher_id]
            if lowered_query not in teacher["name"].lower():
                continue
            schedule_rows = []
            for assignment in data_store.assignments:
                if teacher_id not in assignment["teacher_ids"]:
                    continue
                slot = data_store.slots.get(assignment["slot_id"], {})
                room = data_store.rooms.get(assignment["room_id"], {})
                partner_name = "None"
                for assigned_id in assignment["teacher_ids"]:
                    if assigned_id != teacher_id:
                        if assigned_id in data_store.teachers:
                            partner_name = data_store.teachers[assigned_id]["name"]
                        else:
                            partner_name = "Unknown #" + assigned_id
                        break
                schedule_rows.append({
                    "day": slot.get("day", ""),
                    "time": slot.get("time", ""),
                    "subject": slot.get("subject", ""),
                    "room_name": room.get("name", assignment["room_id"]),
                    "partner_name": partner_name,
                })
            schedule_rows.sort(key=_schedule_row_key)
            matches.append({
                "id": teacher_id,
                "name": teacher["name"],
                "cadre": teacher["cadre"],
                "slug": _cadre_slug(teacher["cadre"]),
                "duties": duties.get(teacher_id, 0),
                "max_cap": teacher["max_cap"],
                "windows": data_store.teacher_windows.get(teacher_id, []),
                "rows": schedule_rows,
            })
    return render_template(
        "teacher_schedule.html",
        page_title="Teacher Schedule",
        query=query,
        matches=matches,
    )


@app.route("/pings")
def pings():
    grouped_pings = {}
    for ping in data_store.pings:
        supervisor_id = ping.get("to_supervisor_id", "")
        if supervisor_id not in grouped_pings:
            grouped_pings[supervisor_id] = []
        grouped_pings[supervisor_id].append(ping)
    return render_template(
        "pings.html",
        page_title="Pings",
        grouped_pings=grouped_pings,
        pending_count=_pending_ping_count(),
        teachers=data_store.teachers,
        slots=data_store.slots,
        rooms=data_store.rooms,
        viewer_id=session.get("viewer_id", ""),
    )


@app.route("/pings/set-viewer", methods=["POST"])
def set_viewer():
    session["viewer_id"] = request.form.get("viewer_id", "").strip()
    return redirect(url_for("pings"))


@app.route("/pings/count")
def pings_count():
    return jsonify({"pending": _pending_ping_count()})


@app.route("/ping/send", methods=["POST"])
def send_ping():
    slot_id = request.form.get("slot_id", "").strip()
    room_id = request.form.get("room_id", "").strip()
    from_teacher_id = request.form.get("from_teacher_id", "").strip()
    message = request.form.get("message", "").strip()
    paper_reached = request.form.get("paper_reached", "").strip().lower()
    if slot_id not in data_store.slots:
        flash("Selected exam slot does not exist.", "error")
        return redirect(url_for("pings"))
    slot = data_store.slots[slot_id]
    supervisor_id = slot.get("supervisor_id", "").strip()
    if supervisor_id == "":
        flash("Selected exam slot has no assigned supervisor.", "error")
        return redirect(url_for("pings"))
    if paper_reached == "yes":
        flash("Paper already reached — no ping needed", "success")
        return redirect(url_for("pings"))
    for existing_ping in data_store.pings:
        if (
            existing_ping.get("slot_id") == slot_id
            and existing_ping.get("room_id") == room_id
            and existing_ping.get("status") == "pending"
        ):
            flash("A pending ping already exists", "warning")
            return redirect(url_for("pings"))
    ping_id = str(data_store.next_id["ping"])
    data_store.next_id["ping"] = data_store.next_id["ping"] + 1
    if message == "":
        message = "Paper not reached"
    data_store.pings.append({
        "id": ping_id,
        "slot_id": slot_id,
        "room_id": room_id,
        "from_teacher_id": from_teacher_id,
        "to_supervisor_id": supervisor_id,
        "status": "pending",
        "message": message,
        "created_at": datetime.now().isoformat(timespec="seconds"),
    })
    flash("Ping sent: paper not reached", "warning")
    return redirect(url_for("pings"))


@app.route("/ping/ack/<ping_id>", methods=["POST"])
def ack_ping(ping_id):
    target_ping = None
    for ping in data_store.pings:
        if ping.get("id") == ping_id:
            target_ping = ping
            break
    if target_ping is None:
        flash("Ping not found.", "error")
        return redirect(url_for("pings"))
    if target_ping.get("to_supervisor_id") != session.get("viewer_id"):
        flash("You are not the supervisor for this ping", "error")
        return redirect(url_for("pings"))
    if target_ping.get("status") == "acknowledged":
        flash("Already acknowledged", "warning")
        return redirect(url_for("pings"))
    target_ping["status"] = "acknowledged"
    flash("Ping acknowledged.", "success")
    return redirect(url_for("pings"))


def _build_export_rows():
    assignment_map = {}
    for assignment in data_store.assignments:
        pair_key = assignment["slot_id"] + ":" + assignment["room_id"]
        assignment_map[pair_key] = assignment["teacher_ids"]
    sorted_slot_ids = sorted(list(data_store.slots.keys()), key=scheduler._slot_sort_key)
    export_rows = []
    for slot_id in sorted_slot_ids:
        slot = data_store.slots[slot_id]
        supervisor_id = slot.get("supervisor_id", "")
        supervisor_name = ""
        if supervisor_id != "" and supervisor_id in data_store.teachers:
            supervisor_name = data_store.teachers[supervisor_id]["name"]
        for room_id in slot["room_ids"]:
            room_name = room_id
            if room_id in data_store.rooms:
                room_name = data_store.rooms[room_id]["name"]
            pair_key = slot_id + ":" + room_id
            teacher_ids = assignment_map.get(pair_key, [])
            invigilator_names = []
            for teacher_id in teacher_ids:
                if teacher_id in data_store.teachers:
                    invigilator_names.append(data_store.teachers[teacher_id]["name"])
                else:
                    invigilator_names.append("Unknown #" + teacher_id)
            invigilator_1 = invigilator_names[0] if len(invigilator_names) >= 1 else ""
            invigilator_2 = invigilator_names[1] if len(invigilator_names) >= 2 else ""
            export_rows.append({
                "day": slot.get("day", ""),
                "exam_date": slot.get("exam_date", ""),
                "time": slot.get("time", ""),
                "subject": slot.get("subject", ""),
                "room": room_name,
                "supervisor": supervisor_name,
                "invigilator_1": invigilator_1,
                "invigilator_2": invigilator_2,
            })
    return export_rows


@app.route("/export-csv")
def export_csv():
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "Day",
        "Exam Date",
        "Time",
        "Subject",
        "Room",
        "Supervisor",
        "Invigilator 1",
        "Invigilator 2",
    ])
    for row in _build_export_rows():
        writer.writerow([
            row["day"],
            row["exam_date"],
            row["time"],
            row["subject"],
            row["room"],
            row["supervisor"],
            row["invigilator_1"],
            row["invigilator_2"],
        ])
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=schedule.csv"},
    )


@app.route("/export-print")
def export_print():
    return render_template(
        "export_print.html",
        page_title="Printable Schedule",
        export_rows=_build_export_rows(),
        generated_at=datetime.now().strftime("%Y-%m-%d %H:%M"),
    )


def _build_graph_view(graph_obj):
    node_ids = sorted(graph_obj.adj.keys(), key=lambda value: int(value) if value.isdigit() else value)
    node_count = len(node_ids)
    center_x = 300
    center_y = 210
    radius = 135
    label_radius = 162
    positions = {}
    nodes = []
    for index in range(node_count):
        node_id = node_ids[index]
        angle = (2 * math.pi * index / node_count) - (math.pi / 2) if node_count > 0 else 0
        pos_x = round(center_x + radius * math.cos(angle), 1)
        pos_y = round(center_y + radius * math.sin(angle), 1)
        label_x = round(center_x + label_radius * math.cos(angle), 1)
        label_y = round(center_y + label_radius * math.sin(angle), 1)
        positions[node_id] = (pos_x, pos_y)
        teacher_name = data_store.teachers[node_id]["name"] if node_id in data_store.teachers else node_id
        if math.cos(angle) > 0.2:
            anchor = "start"
        elif math.cos(angle) < -0.2:
            anchor = "end"
        else:
            anchor = "middle"
        nodes.append({
            "id": node_id,
            "name": teacher_name,
            "x": pos_x,
            "y": pos_y,
            "label_x": label_x,
            "label_y": label_y,
            "anchor": anchor,
        })
    raw_edges = graph_obj.edges()
    edges = []
    for node_a, node_b in raw_edges:
        if node_a in positions and node_b in positions:
            x1, y1 = positions[node_a]
            x2, y2 = positions[node_b]
            edges.append({"x1": x1, "y1": y1, "x2": x2, "y2": y2})
    components = graph_obj.connected_components()
    return {
        "nodes": nodes,
        "edges": edges,
        "node_count": node_count,
        "edge_count": len(edges),
        "component_count": len(components),
    }


@app.route("/graph")
def graph_view():
    conflict_graph = scheduler.build_conflict_graph()
    collaboration_graph = scheduler.build_collaboration_graph()
    return render_template(
        "graph.html",
        page_title="Graphs",
        conflict=_build_graph_view(conflict_graph),
        collaboration=_build_graph_view(collaboration_graph),
    )


@app.route("/save", methods=["POST"])
def save():
    data_store.save_to_json("data.json")
    flash("Saved current schedule to data.json.", "success")
    return redirect(request.referrer or url_for("index"))


@app.route("/load", methods=["POST"])
def load():
    if os.path.exists("data.json"):
        data_store.load_from_json("data.json")
        flash("Loaded schedule from data.json.", "success")
    else:
        flash("No data.json file found.", "error")
    return redirect(request.referrer or url_for("index"))


if __name__ == "__main__":
    app.run(debug=True)
