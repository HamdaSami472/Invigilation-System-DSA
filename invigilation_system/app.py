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
        data_store.availability[teacher_id] = set()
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
    if teacher_id in data_store.availability:
        del data_store.availability[teacher_id]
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
    for teacher_id in data_store.availability:
        data_store.availability[teacher_id].discard(slot_id)
    remaining_assignments = []
    for assignment in data_store.assignments:
        if assignment["slot_id"] != slot_id:
            remaining_assignments.append(assignment)
    data_store.assignments[:] = remaining_assignments
    flash("Exam slot deleted.", "success")
    return redirect(url_for("slots"))


@app.route("/availability", methods=["GET", "POST"])
def availability():
    if request.method == "POST":
        selected_pairs = set(request.form.getlist("available"))
        for teacher_id in data_store.teachers:
            data_store.availability[teacher_id] = set()
            for slot_id in data_store.slots:
                if teacher_id + ":" + slot_id in selected_pairs:
                    data_store.availability[teacher_id].add(slot_id)
        flash("Availability saved.", "success")
        return redirect(url_for("availability"))
    return render_template(
        "availability.html",
        page_title="Availability",
        teachers=data_store.teachers,
        slots=data_store.slots,
        availability=data_store.availability,
    )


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
