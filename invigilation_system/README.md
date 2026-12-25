# InvigilPro — Teacher Invigilation Assignment System

InvigilPro is a simple Flask web application for assigning teachers to exam rooms while respecting declared availability time windows, subject exclusions, and cadre duty caps.

## Run Instructions

```bash
pip install flask
python app.py
```

Then open http://127.0.0.1:5000 in your browser.

## Data Structures

The hash map (Python dict) stores teacher records and cadre caps for O(1) lookup. Each teacher has a list of declared time windows (teacher_windows), and availability for a slot is decided by a simple string-range check across that list. Sets hold the teachers who cannot invigilate each subject for O(1) exclusion. The min-heap, keyed by (duties/max_cap, duties, teacher_id), extracts the least-loaded eligible teacher in O(log n). A FIFO queue orders slot processing chronologically. A LIFO stack records assignment history to support O(1) undo.

The Teacher Schedule page lets any user type a teacher's name and see that teacher's full invigilation timetable.

Pings are stored as an in-memory list persisted to data.json; an invigilator sends a ping only when a paper has not reached the room, the slot's supervisor acknowledges it, and 'Viewing as' is a UI helper stored in the Flask session, not authentication.
