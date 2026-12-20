import os

from flask import Flask, flash, redirect, render_template, request, url_for

import data_store
import scheduler
import seed

app = Flask(__name__)
app.secret_key = "invigilpro-secret-key"

if os.path.exists("data.json"):
    data_store.load_from_json("data.json")
else:
    seed.seed_data()


def _parse_subjects(subjects_text):
    subjects = []
    for raw_part in subjects_text.split(","):
        cleaned = raw_part.strip()
        if cleaned != "":
            subjects.append(cleaned)
    return subjects


def _cadre_slug(cadre_name):
    return cadre_name.lower().replace(" ", "-")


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
        subjects = _parse_subjects(request.form.get("subjects", ""))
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
    )


@app.route("/teachers/delete/<teacher_id>", methods=["POST"])
def delete_teacher(teacher_id):
    if teacher_id in data_store.teachers:
        del data_store.teachers[teacher_id]
    if teacher_id in data_store.teacher_windows:
        del data_store.teacher_windows[teacher_id]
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


@app.route("/slots", methods=["GET", "POST"])
def slots():
    if request.method == "POST":
        day = request.form.get("day", "").strip()
        time = request.form.get("time", "").strip()
        subject = request.form.get("subject", "").strip()
        room_ids = request.form.getlist("room_ids")
        if day == "" or time == "" or subject == "" or len(room_ids) == 0:
            flash("Fill in day, time, subject, and at least one room.", "error")
            return redirect(url_for("slots"))
        slot_id = str(data_store.next_id["slot"])
        data_store.next_id["slot"] = data_store.next_id["slot"] + 1
        data_store.slots[slot_id] = {"day": day, "time": time, "subject": subject, "room_ids": room_ids}
        flash("Exam slot added.", "success")
        return redirect(url_for("slots"))
    return render_template("slots.html", page_title="Exam Slots", slots=data_store.slots, rooms=data_store.rooms)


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
    result = scheduler.run_assignment()
    if len(result["warnings"]) > 0:
        for warning in result["warnings"]:
            flash(warning, "warning")
    else:
        flash("Assignment completed cleanly.", "success")
    return redirect(url_for("assign"))


@app.route("/assign")
def assign():
    cell_teachers = {}
    for assignment in data_store.assignments:
        cell_key = assignment["slot_id"] + ":" + assignment["room_id"]
        teacher_names = []
        for teacher_id in assignment["teacher_ids"]:
            if teacher_id in data_store.teachers:
                teacher_names.append(data_store.teachers[teacher_id]["name"])
            else:
                teacher_names.append("Unknown #" + teacher_id)
        cell_teachers[cell_key] = teacher_names
    checks = scheduler.verify_schedule()
    return render_template(
        "assign.html",
        page_title="Assign & Verify",
        slots=data_store.slots,
        rooms=data_store.rooms,
        teachers=data_store.teachers,
        cell_teachers=cell_teachers,
        checks=checks,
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
