import json
import os
import sqlite3
import sys
import uuid
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from functools import wraps
from pathlib import Path

from flask import Flask, g, jsonify, request, send_from_directory
from flask_cors import CORS
from werkzeug.security import check_password_hash, generate_password_hash
import jwt

sys.path.insert(0, str(Path(__file__).resolve().parent))

from config import (
    ALLOWED_EXTENSIONS,
    GEMINI_API_KEY,
    GEMINI_MODEL,
    JWT_SECRET,
    MAX_UPLOAD_BYTES,
    UPLOAD_DIR,
    cors_origins,
)
from db import get_connection, init_db, notify, now, record_progress
from services.eval_service import GeminiError, evaluate_answer, evaluate_homework, generate_practice_with_gemini
from services.ocr_service import extract_text
from services.practice_bank import questions_for
from services.similarity_service import compare_texts

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_BYTES
CORS(app, resources={r"/api/*": {"origins": cors_origins()}})

# Gunicorn imports this module and does not run the block at the bottom.
# Creating the tables here means a Render start still initializes SQLite.
init_db()


def get_db():
    if "db" not in g:
        g.db = get_connection()
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def fail(message, status=400):
    return jsonify(error=message), status


def login_required(*roles):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            user = current_user()
            if not user:
                return fail("Sign in to continue.", 401)
            if roles and user["role"] not in roles:
                return fail("You do not have permission for that action.", 403)
            return fn(*args, **kwargs)
        return wrapper
    return decorator


def current_user():
    if hasattr(g, "user"):
        return g.user
    token = ""
    header = request.headers.get("Authorization", "")
    if header.startswith("Bearer "):
        token = header[7:].strip()
    if not token:
        token = request.args.get("token", "")
    if not token:
        g.user = None
        return None
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
    except jwt.PyJWTError:
        g.user = None
        return None
    row = get_db().execute(
        "SELECT id, name, email, role FROM users WHERE id = ?",
        (payload.get("uid"),),
    ).fetchone()
    g.user = dict(row) if row else None
    return g.user


def make_token(user):
    payload = {
        "uid": user["id"],
        "role": user["role"],
        "exp": datetime.now(timezone.utc) + timedelta(days=7),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")


def parent_of(conn, parent_id, student_id):
    return conn.execute(
        "SELECT 1 FROM parent_links WHERE parent_id = ? AND student_id = ?",
        (parent_id, student_id),
    ).fetchone()


def can_view_student(conn, user, student_id):
    if user["role"] == "student":
        return user["id"] == student_id
    if user["role"] == "parent":
        return bool(parent_of(conn, user["id"], student_id))
    return bool(conn.execute(
        """SELECT 1 FROM class_students cs
           JOIN classes c ON c.id = cs.class_id
           WHERE cs.student_id = ? AND c.teacher_id = ?""",
        (student_id, user["id"]),
    ).fetchone())


def resolve_student(conn, user):
    if user["role"] == "student":
        return user["id"]
    requested = request.args.get("student_id", type=int) or (request.get_json(silent=True) or {}).get("student_id")
    if requested and can_view_student(conn, user, int(requested)):
        return int(requested)
    if user["role"] == "parent":
        row = conn.execute(
            "SELECT student_id FROM parent_links WHERE parent_id = ? ORDER BY id LIMIT 1",
            (user["id"],),
        ).fetchone()
        return row["student_id"] if row else None
    return None


def homework_row(conn, homework_id):
    return conn.execute("SELECT * FROM homework WHERE id = ?", (homework_id,)).fetchone()


def questions_for_homework(conn, homework_id):
    rows = conn.execute(
        "SELECT * FROM questions WHERE homework_id = ? ORDER BY sort_order, id",
        (homework_id,),
    ).fetchall()
    return [dict(row) for row in rows]


def reveal_answers(conn, user, homework):
    if user["role"] == "teacher" and homework["teacher_id"] == user["id"]:
        return True
    if user["role"] == "student":
        row = conn.execute(
            "SELECT status FROM submissions WHERE homework_id = ? AND student_id = ?",
            (homework["id"], user["id"]),
        ).fetchone()
        return bool(row and row["status"] == "approved")
    return False


def public_questions(questions, reveal):
    cleaned = []
    for question in questions:
        item = dict(question)
        if not reveal:
            item.pop("correct_answer", None)
            item.pop("rubric", None)
        cleaned.append(item)
    return cleaned


def public_evaluation(row, user):
    item = dict(row)
    if user["role"] != "teacher":
        if not item["approved"]:
            return {
                "id": item["id"],
                "submission_id": item["submission_id"],
                "question_id": item["question_id"],
                "approved": 0,
                "hidden": True,
            }
        item.pop("ai_suggested_marks", None)
        item.pop("mode", None)
        item.pop("mode_note", None)
    return item


def submission_score(conn, submission_id):
    row = conn.execute(
        """SELECT COALESCE(SUM(teacher_marks), 0) AS awarded,
                  COUNT(*) AS marked
           FROM evaluations
           WHERE submission_id = ? AND approved = 1""",
        (submission_id,),
    ).fetchone()
    return row["awarded"], row["marked"]


def refresh_similarity(conn, homework_id):
    conn.execute(
        """DELETE FROM similarity_reports
           WHERE submission_id IN (SELECT id FROM submissions WHERE homework_id = ?)""",
        (homework_id,),
    )
    rows = conn.execute(
        "SELECT id, extracted_text FROM submissions WHERE homework_id = ?",
        (homework_id,),
    ).fetchall()
    for left in rows:
        for right in rows:
            if left["id"] == right["id"]:
                continue
            result = compare_texts(left["extracted_text"], right["extracted_text"])
            conn.execute(
                """INSERT INTO similarity_reports
                   (submission_id, compared_submission_id, similarity_percent, matching_excerpt, flagged, created_at)
                   VALUES (?,?,?,?,?,?)""",
                (
                    left["id"],
                    right["id"],
                    result["similarity_percent"],
                    result["matching_excerpt"],
                    result["flagged"],
                    now(),
                ),
            )


def progress_chart(conn, student_id):
    rows = conn.execute(
        """SELECT subject, score_percent, recorded_at FROM progress
           WHERE student_id = ? ORDER BY recorded_at""",
        (student_id,),
    ).fetchall()
    buckets = defaultdict(lambda: defaultdict(list))
    subjects = []
    for row in rows:
        day = row["recorded_at"][:10]
        buckets[day][row["subject"]].append(row["score_percent"])
        if row["subject"] not in subjects:
            subjects.append(row["subject"])
    chart = []
    for day in sorted(buckets):
        point = {"date": day}
        for subject, scores in buckets[day].items():
            point[subject] = round(sum(scores) / len(scores), 1)
        chart.append(point)
    return chart, subjects


def latest_concepts(conn, student_id):
    rows = conn.execute(
        """SELECT subject, concept, score_percent, recorded_at FROM progress
           WHERE student_id = ? ORDER BY recorded_at DESC""",
        (student_id,),
    ).fetchall()
    seen = {}
    for row in rows:
        key = (row["subject"], row["concept"])
        if key not in seen:
            seen[key] = dict(row)
    return list(seen.values())


def weak_concepts(conn, student_id):
    weak = []
    for item in latest_concepts(conn, student_id):
        if item["score_percent"] < 70:
            weak.append({
                "subject": item["subject"],
                "concept": item["concept"],
                "score": item["score_percent"],
            })
    weak.sort(key=lambda item: item["score"])
    return weak


def approved_percent(conn, submission_id, total_marks):
    awarded, marked = submission_score(conn, submission_id)
    question_count = conn.execute(
        "SELECT COUNT(*) AS c FROM questions WHERE homework_id = (SELECT homework_id FROM submissions WHERE id = ?)",
        (submission_id,),
    ).fetchone()["c"]
    if marked == 0 or marked < question_count or not total_marks:
        return None
    return round(awarded * 100 / total_marks, 1)


def notify_parents(conn, student_id, title, message, ntype):
    parents = conn.execute(
        "SELECT parent_id FROM parent_links WHERE student_id = ?",
        (student_id,),
    ).fetchall()
    for parent in parents:
        notify(conn, parent["parent_id"], title, message, ntype)


def user_public(row):
    return {"id": row["id"], "name": row["name"], "email": row["email"], "role": row["role"]}


@app.get("/")
def root():
    return jsonify(name="EDUCHECK AI API", health="/api/health")


@app.get("/api/health")
def health():
    return jsonify(
        ok=True,
        gemini_configured=bool(GEMINI_API_KEY),
        model=GEMINI_MODEL if GEMINI_API_KEY else None,
        evaluation_mode="gemini" if GEMINI_API_KEY else "demo",
    )


@app.post("/api/auth/register")
def register():
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    role = (data.get("role") or "").strip().lower()
    if not name or not email or "@" not in email:
        return fail("Enter your name and a valid email.")
    if len(password) < 6:
        return fail("Use a password of at least 6 characters.")
    if role not in {"student", "teacher", "parent"}:
        return fail("Choose a student, teacher, or parent account.")
    conn = get_db()
    if conn.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
        return fail("An account with that email already exists.")
    cur = conn.execute(
        "INSERT INTO users (name, email, password_hash, role, created_at) VALUES (?,?,?,?,?)",
        (name, email, generate_password_hash(password), role, now()),
    )
    user = {"id": cur.lastrowid, "name": name, "email": email, "role": role}
    child_email = (data.get("child_email") or "").strip().lower()
    if role == "parent" and child_email:
        child = conn.execute(
            "SELECT id, name FROM users WHERE email = ? AND role = 'student'",
            (child_email,),
        ).fetchone()
        if not child:
            conn.rollback()
            return fail("No student account uses that email yet.")
        conn.execute(
            "INSERT INTO parent_links (parent_id, student_id) VALUES (?,?)",
            (user["id"], child["id"]),
        )
    conn.commit()
    return jsonify(token=make_token(user), user=user)


@app.post("/api/auth/login")
def login():
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    row = get_db().execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    if not row or not check_password_hash(row["password_hash"], password):
        return fail("Email or password is incorrect.", 401)
    user = user_public(row)
    return jsonify(token=make_token(user), user=user)


@app.get("/api/auth/me")
@login_required()
def me():
    return jsonify(user=current_user())


@app.get("/api/notifications")
@login_required()
def notifications():
    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM notifications WHERE user_id = ? ORDER BY id DESC",
        (current_user()["id"],),
    ).fetchall()
    items = [dict(row) for row in rows]
    unread = sum(1 for item in items if not item["read"])
    return jsonify(items=items, unread=unread)


@app.post("/api/notifications/<int:note_id>/read")
@login_required()
def read_notification(note_id):
    conn = get_db()
    conn.execute(
        "UPDATE notifications SET read = 1 WHERE id = ? AND user_id = ?",
        (note_id, current_user()["id"]),
    )
    conn.commit()
    return jsonify(ok=True)


@app.post("/api/notifications/read-all")
@login_required()
def read_all():
    conn = get_db()
    conn.execute("UPDATE notifications SET read = 1 WHERE user_id = ?", (current_user()["id"],))
    conn.commit()
    return jsonify(ok=True)


@app.get("/api/classes")
@login_required()
def list_classes():
    conn = get_db()
    user = current_user()
    if user["role"] == "teacher":
        rows = conn.execute(
            """SELECT c.*,
                      (SELECT COUNT(*) FROM class_students cs WHERE cs.class_id = c.id) AS student_count
               FROM classes c WHERE c.teacher_id = ? ORDER BY c.id""",
            (user["id"],),
        ).fetchall()
    elif user["role"] == "student":
        rows = conn.execute(
            """SELECT c.*, u.name AS teacher_name
               FROM classes c
               JOIN class_students cs ON cs.class_id = c.id
               JOIN users u ON u.id = c.teacher_id
               WHERE cs.student_id = ? ORDER BY c.id""",
            (user["id"],),
        ).fetchall()
    else:
        student_id = resolve_student(conn, user)
        if not student_id:
            return jsonify(classes=[])
        rows = conn.execute(
            """SELECT c.*, u.name AS teacher_name
               FROM classes c
               JOIN class_students cs ON cs.class_id = c.id
               JOIN users u ON u.id = c.teacher_id
               WHERE cs.student_id = ? ORDER BY c.id""",
            (student_id,),
        ).fetchall()
    return jsonify(classes=[dict(row) for row in rows])


@app.post("/api/classes")
@login_required("teacher")
def create_class():
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    subject = (data.get("subject") or "").strip()
    grade = (data.get("grade") or "").strip()
    if not name or not subject or not grade:
        return fail("Class name, subject, and grade are required.")
    conn = get_db()
    cur = conn.execute(
        "INSERT INTO classes (name, subject, grade, teacher_id, created_at) VALUES (?,?,?,?,?)",
        (name, subject, grade, current_user()["id"], now()),
    )
    conn.commit()
    return jsonify(id=cur.lastrowid), 201


@app.get("/api/classes/<int:class_id>")
@login_required()
def class_detail(class_id):
    conn = get_db()
    user = current_user()
    classroom = conn.execute("SELECT * FROM classes WHERE id = ?", (class_id,)).fetchone()
    if not classroom:
        return fail("Class not found.", 404)
    if user["role"] == "teacher" and classroom["teacher_id"] != user["id"]:
        return fail("You do not teach this class.", 403)
    if user["role"] == "student":
        member = conn.execute(
            "SELECT 1 FROM class_students WHERE class_id = ? AND student_id = ?",
            (class_id, user["id"]),
        ).fetchone()
        if not member:
            return fail("You are not in this class.", 403)
    if user["role"] == "parent":
        student_id = resolve_student(conn, user)
        member = student_id and conn.execute(
            "SELECT 1 FROM class_students WHERE class_id = ? AND student_id = ?",
            (class_id, student_id),
        ).fetchone()
        if not member:
            return fail("Your linked student is not in this class.", 403)
    students = conn.execute(
        """SELECT u.id, u.name, u.email FROM users u
           JOIN class_students cs ON cs.student_id = u.id
           WHERE cs.class_id = ? ORDER BY u.name""",
        (class_id,),
    ).fetchall()
    homework = conn.execute(
        "SELECT id, title, subject, due_date, total_marks FROM homework WHERE class_id = ? ORDER BY due_date",
        (class_id,),
    ).fetchall()
    payload = dict(classroom)
    payload["students"] = [dict(row) for row in students] if user["role"] == "teacher" else []
    payload["homework"] = [dict(row) for row in homework]
    return jsonify(classroom=payload)


@app.post("/api/classes/<int:class_id>/students")
@login_required("teacher")
def add_student(class_id):
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    conn = get_db()
    classroom = conn.execute("SELECT * FROM classes WHERE id = ?", (class_id,)).fetchone()
    if not classroom or classroom["teacher_id"] != current_user()["id"]:
        return fail("Class not found.", 404)
    student = conn.execute(
        "SELECT id, name FROM users WHERE email = ? AND role = 'student'",
        (email,),
    ).fetchone()
    if not student:
        return fail("No student account uses that email. Ask them to register first.")
    try:
        conn.execute(
            "INSERT INTO class_students (class_id, student_id) VALUES (?,?)",
            (class_id, student["id"]),
        )
    except sqlite3.IntegrityError:
        return fail("That student is already in this class.")
    notify(conn, student["id"], "Added to a class", f"You were added to {classroom['name']}.", "class")
    conn.commit()
    return jsonify(ok=True, student={"id": student["id"], "name": student["name"], "email": email})


def homework_cards(conn, user):
    if user["role"] == "teacher":
        rows = conn.execute(
            """SELECT h.*, c.name AS class_name, c.grade,
                      (SELECT COUNT(*) FROM submissions s WHERE s.homework_id = h.id) AS submissions,
                      (SELECT COUNT(*) FROM submissions s WHERE s.homework_id = h.id AND s.status != 'approved') AS awaiting
               FROM homework h JOIN classes c ON c.id = h.class_id
               WHERE h.teacher_id = ? ORDER BY h.due_date""",
            (user["id"],),
        ).fetchall()
        return [dict(row) for row in rows]

    student_id = resolve_student(conn, user)
    if not student_id:
        return []
    rows = conn.execute(
        """SELECT h.*, c.name AS class_name, c.grade, u.name AS teacher_name,
                  s.id AS submission_id, s.status AS submission_status, s.submitted_at
           FROM homework h
           JOIN classes c ON c.id = h.class_id
           JOIN users u ON u.id = h.teacher_id
           JOIN class_students cs ON cs.class_id = c.id
           LEFT JOIN submissions s ON s.homework_id = h.id AND s.student_id = ?
           WHERE cs.student_id = ?
           ORDER BY h.due_date""",
        (student_id, student_id),
    ).fetchall()
    cards = []
    for row in rows:
        item = dict(row)
        item["awarded"] = None
        item["percent"] = None
        if item["submission_id"]:
            percent = approved_percent(conn, item["submission_id"], item["total_marks"])
            if percent is not None:
                awarded, _marked = submission_score(conn, item["submission_id"])
                item["awarded"] = awarded
                item["percent"] = percent
        cards.append(item)
    return cards


@app.get("/api/homework")
@login_required()
def list_homework():
    return jsonify(homework=homework_cards(get_db(), current_user()))


@app.post("/api/homework")
@login_required("teacher")
def create_homework():
    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "").strip()
    description = (data.get("description") or "").strip()
    subject = (data.get("subject") or "").strip()
    due_date = (data.get("due_date") or "").strip()
    class_id = data.get("class_id")
    questions = data.get("questions") or []
    if not title or not subject or not due_date or not class_id:
        return fail("Title, subject, class, and due date are required.")
    if not questions:
        return fail("Add at least one question with a model answer and a rubric.")
    conn = get_db()
    classroom = conn.execute("SELECT * FROM classes WHERE id = ?", (class_id,)).fetchone()
    if not classroom or classroom["teacher_id"] != current_user()["id"]:
        return fail("Choose one of your classes.", 403)
    cleaned = []
    for index, question in enumerate(questions):
        prompt = (question.get("prompt") or "").strip()
        answer = (question.get("correct_answer") or "").strip()
        rubric = (question.get("rubric") or "").strip()
        concept = (question.get("concept") or "").strip()
        try:
            marks = int(question.get("marks") or 0)
        except (TypeError, ValueError):
            return fail("Marks must be a whole number.")
        if not prompt or not answer or not rubric or not concept or marks <= 0:
            return fail(f"Question {index + 1} needs a prompt, model answer, rubric, concept, and marks.")
        cleaned.append({
            "prompt": prompt,
            "answer": answer,
            "rubric": rubric,
            "concept": concept,
            "marks": marks,
            "prerequisites": (question.get("prerequisites") or "").strip(),
        })
    total = sum(item["marks"] for item in cleaned)
    cur = conn.execute(
        """INSERT INTO homework (class_id, teacher_id, title, description, subject, due_date, total_marks, created_at)
           VALUES (?,?,?,?,?,?,?,?)""",
        (class_id, current_user()["id"], title, description, subject or classroom["subject"], due_date, total, now()),
    )
    homework_id = cur.lastrowid
    for index, item in enumerate(cleaned):
        conn.execute(
            """INSERT INTO questions
               (homework_id, prompt, correct_answer, rubric, marks, concept, prerequisites, sort_order)
               VALUES (?,?,?,?,?,?,?,?)""",
            (homework_id, item["prompt"], item["answer"], item["rubric"], item["marks"], item["concept"], item["prerequisites"], index),
        )
        conn.execute(
            "INSERT OR IGNORE INTO concepts (subject, name, prerequisites) VALUES (?,?,?)",
            (subject, item["concept"], item["prerequisites"]),
        )
    students = conn.execute("SELECT student_id FROM class_students WHERE class_id = ?", (class_id,)).fetchall()
    for student in students:
        notify(
            conn,
            student["student_id"],
            "New homework",
            f"{title} is due on {due_date}.",
            "deadline",
        )
    conn.commit()
    return jsonify(id=homework_id), 201


@app.get("/api/homework/<int:homework_id>")
@login_required()
def homework_detail(homework_id):
    conn = get_db()
    user = current_user()
    row = conn.execute(
        """SELECT h.*, c.name AS class_name, c.grade, u.name AS teacher_name
           FROM homework h
           JOIN classes c ON c.id = h.class_id
           JOIN users u ON u.id = h.teacher_id
           WHERE h.id = ?""",
        (homework_id,),
    ).fetchone()
    if not row:
        return fail("Homework not found.", 404)
    homework = dict(row)
    if user["role"] == "teacher" and homework["teacher_id"] != user["id"]:
        return fail("You do not teach this homework.", 403)
    if user["role"] != "teacher":
        student_id = resolve_student(conn, user)
        member = student_id and conn.execute(
            "SELECT 1 FROM class_students WHERE class_id = ? AND student_id = ?",
            (homework["class_id"], student_id),
        ).fetchone()
        if not member:
            return fail("This homework is not assigned to you.", 403)
        submission = conn.execute(
            "SELECT * FROM submissions WHERE homework_id = ? AND student_id = ?",
            (homework_id, student_id),
        ).fetchone()
        homework["my_submission"] = dict(submission) if submission else None
    else:
        homework["my_submission"] = None
    reveal = reveal_answers(conn, user, homework)
    homework["questions"] = public_questions(questions_for_homework(conn, homework_id), reveal)
    homework["answers_revealed"] = reveal
    return jsonify(homework=homework)


@app.get("/api/files/<path:filename>")
@login_required()
def download_file(filename):
    safe = Path(filename).name
    path = UPLOAD_DIR / safe
    if not path.exists():
        return fail("File not found.", 404)
    conn = get_db()
    row = conn.execute("SELECT * FROM submissions WHERE file_path = ?", (safe,)).fetchone()
    if not row:
        return fail("File not found.", 404)
    user = current_user()
    homework = homework_row(conn, row["homework_id"])
    allowed = False
    if user["role"] == "teacher" and homework["teacher_id"] == user["id"]:
        allowed = True
    elif user["role"] == "student" and row["student_id"] == user["id"]:
        allowed = True
    elif user["role"] == "parent" and parent_of(conn, user["id"], row["student_id"]):
        allowed = True
    if not allowed:
        return fail("You cannot open this file.", 403)
    return send_from_directory(UPLOAD_DIR, safe)


@app.post("/api/submissions")
@login_required("student")
def create_submission():
    homework_id = request.form.get("homework_id", type=int)
    answer_text = (request.form.get("answer_text") or "").strip()
    upload = request.files.get("file")
    if not homework_id:
        return fail("Choose a homework assignment.")
    conn = get_db()
    user = current_user()
    homework = homework_row(conn, homework_id)
    if not homework:
        return fail("Homework not found.", 404)
    member = conn.execute(
        "SELECT 1 FROM class_students WHERE class_id = ? AND student_id = ?",
        (homework["class_id"], user["id"]),
    ).fetchone()
    if not member:
        return fail("This homework is not assigned to you.", 403)
    existing = conn.execute(
        "SELECT * FROM submissions WHERE homework_id = ? AND student_id = ?",
        (homework_id, user["id"]),
    ).fetchone()
    if existing and existing["status"] == "approved":
        return fail("This submission is already approved, so it cannot be replaced.")

    stored_name = None
    original_name = None
    file_type = None
    extracted = ""
    ocr_note = ""
    if upload and upload.filename:
        ext = Path(upload.filename).suffix.lower()
        if ext not in ALLOWED_EXTENSIONS:
            return fail("Upload a PNG, JPG, or PDF file.")
        upload.seek(0, 2)
        size = upload.tell()
        upload.seek(0)
        if size <= 0:
            return fail("That file is empty.")
        if size > MAX_UPLOAD_BYTES:
            return fail("Files must be 8 MB or smaller.")
        stored_name = f"{uuid.uuid4().hex}{ext}"
        destination = UPLOAD_DIR / stored_name
        upload.save(destination)
        original_name = Path(upload.filename).name
        file_type = upload.mimetype
        extracted, ocr_note = extract_text(destination)
    if answer_text:
        extracted = (extracted + "\n" + answer_text).strip() if extracted else answer_text
        ocr_note = (ocr_note + " Typed answer text was included.").strip()
    if not stored_name and not extracted:
        return fail("Upload a PNG, JPG, or PDF, or type your answer in the text box.")

    if existing:
        if existing["file_path"] and stored_name:
            old = UPLOAD_DIR / existing["file_path"]
            if old.exists():
                old.unlink()
        conn.execute("DELETE FROM evaluations WHERE submission_id = ?", (existing["id"],))
        conn.execute(
            """UPDATE submissions
               SET file_path = COALESCE(?, file_path),
                   original_name = COALESCE(?, original_name),
                   file_type = COALESCE(?, file_type),
                   extracted_text = ?,
                   ocr_note = ?,
                   status = 'submitted',
                   submitted_at = ?
               WHERE id = ?""",
            (stored_name, original_name, file_type, extracted, ocr_note, now(), existing["id"]),
        )
        submission_id = existing["id"]
    else:
        cur = conn.execute(
            """INSERT INTO submissions
               (homework_id, student_id, file_path, original_name, file_type, extracted_text, ocr_note, status, submitted_at)
               VALUES (?,?,?,?,?,?,?,'submitted',?)""",
            (homework_id, user["id"], stored_name, original_name, file_type, extracted, ocr_note, now()),
        )
        submission_id = cur.lastrowid
    refresh_similarity(conn, homework_id)
    notify(
        conn,
        homework["teacher_id"],
        "New submission",
        f"{user['name']} submitted {homework['title']}.",
        "submission",
    )
    conn.commit()
    return jsonify(id=submission_id, ocr_note=ocr_note), 201


@app.get("/api/submissions/<int:submission_id>")
@login_required()
def submission_detail(submission_id):
    conn = get_db()
    user = current_user()
    row = conn.execute("SELECT * FROM submissions WHERE id = ?", (submission_id,)).fetchone()
    if not row:
        return fail("Submission not found.", 404)
    homework = conn.execute(
        """SELECT h.*, c.name AS class_name FROM homework h
           JOIN classes c ON c.id = h.class_id WHERE h.id = ?""",
        (row["homework_id"],),
    ).fetchone()
    student = conn.execute("SELECT id, name, email FROM users WHERE id = ?", (row["student_id"],)).fetchone()
    allowed = False
    if user["role"] == "teacher" and homework["teacher_id"] == user["id"]:
        allowed = True
    elif user["role"] == "student" and row["student_id"] == user["id"]:
        allowed = True
    elif user["role"] == "parent" and parent_of(conn, user["id"], row["student_id"]):
        allowed = True
    if not allowed:
        return fail("You cannot view this submission.", 403)

    questions = questions_for_homework(conn, homework["id"])
    reveal = user["role"] == "teacher" or (user["role"] == "student" and row["status"] == "approved")
    evaluations = conn.execute(
        "SELECT * FROM evaluations WHERE submission_id = ? ORDER BY id",
        (submission_id,),
    ).fetchall()
    similarity = []
    if user["role"] == "teacher":
        reports = conn.execute(
            """SELECT r.*, u.name AS other_student
               FROM similarity_reports r
               JOIN submissions s ON s.id = r.compared_submission_id
               JOIN users u ON u.id = s.student_id
               WHERE r.submission_id = ?
               ORDER BY r.similarity_percent DESC""",
            (submission_id,),
        ).fetchall()
        similarity = [dict(item) for item in reports]
    awarded, _marked = submission_score(conn, submission_id)
    return jsonify(
        submission=dict(row),
        student=dict(student),
        homework=dict(homework),
        questions=public_questions(questions, reveal),
        evaluations=[public_evaluation(item, user) for item in evaluations],
        similarity=similarity,
        awarded=awarded if row["status"] == "approved" or user["role"] == "teacher" else None,
        answers_revealed=reveal,
    )


@app.get("/api/submissions")
@login_required("teacher")
def list_submissions():
    conn = get_db()
    homework_id = request.args.get("homework_id", type=int)
    status = (request.args.get("status") or "").strip()
    query = """SELECT s.*, u.name AS student_name, h.title AS homework_title, h.subject, h.total_marks
               FROM submissions s
               JOIN users u ON u.id = s.student_id
               JOIN homework h ON h.id = s.homework_id
               WHERE h.teacher_id = ?"""
    params = [current_user()["id"]]
    if homework_id:
        query += " AND s.homework_id = ?"
        params.append(homework_id)
    if status:
        query += " AND s.status = ?"
        params.append(status)
    query += " ORDER BY s.submitted_at DESC"
    rows = conn.execute(query, params).fetchall()
    items = []
    for row in rows:
        item = dict(row)
        flagged = conn.execute(
            "SELECT COUNT(*) AS c FROM similarity_reports WHERE submission_id = ? AND flagged = 1",
            (row["id"],),
        ).fetchone()["c"]
        item["flagged"] = flagged
        item["awarded"], _marked = submission_score(conn, row["id"])
        items.append(item)
    return jsonify(submissions=items)


@app.put("/api/submissions/<int:submission_id>/text")
@login_required("teacher")
def update_extracted_text(submission_id):
    data = request.get_json(silent=True) or {}
    text = (data.get("extracted_text") or "").strip()
    if not text:
        return fail("Enter the text to use for the comparison.")
    conn = get_db()
    row = conn.execute(
        """SELECT s.*, h.teacher_id, h.title FROM submissions s
           JOIN homework h ON h.id = s.homework_id WHERE s.id = ?""",
        (submission_id,),
    ).fetchone()
    if not row or row["teacher_id"] != current_user()["id"]:
        return fail("Submission not found.", 404)
    if row["status"] == "approved":
        return fail("Approved submissions stay as the teacher left them.")
    conn.execute(
        "UPDATE submissions SET extracted_text = ?, ocr_note = ? WHERE id = ?",
        (text, "Text entered by the teacher for review.", submission_id),
    )
    refresh_similarity(conn, row["homework_id"])
    conn.commit()
    return jsonify(ok=True)


@app.post("/api/submissions/<int:submission_id>/evaluate")
@login_required("teacher")
def evaluate_submission(submission_id):
    conn = get_db()
    row = conn.execute(
        """SELECT s.*, h.teacher_id, h.title FROM submissions s
           JOIN homework h ON h.id = s.homework_id WHERE s.id = ?""",
        (submission_id,),
    ).fetchone()
    if not row or row["teacher_id"] != current_user()["id"]:
        return fail("Submission not found.", 404)
    if row["status"] == "approved":
        return fail("This submission is already approved.")
    questions = questions_for_homework(conn, row["homework_id"])
    if not questions:
        return fail("This homework has no questions.")
    file_path = None
    if row["file_path"]:
        candidate = UPLOAD_DIR / Path(row["file_path"]).name
        if candidate.exists():
            file_path = candidate
    text = (row["extracted_text"] or "").strip()
    readable_file = bool(file_path and file_path.suffix.lower() in {".png", ".jpg", ".jpeg", ".pdf"})
    if not text and not (readable_file and GEMINI_API_KEY):
        return fail("There is no answer text yet. Paste the student's answer, or upload a PNG, JPG, or PDF and run the suggestion with Gemini.")
    try:
        results, image_used = evaluate_homework(questions, text, file_path if readable_file else None)
    except GeminiError as exc:
        return fail(exc.message, exc.status)
    conn.execute("DELETE FROM evaluations WHERE submission_id = ? AND approved = 0", (submission_id,))
    for question, result in zip(questions, results):
        existing = conn.execute(
            "SELECT id FROM evaluations WHERE submission_id = ? AND question_id = ?",
            (submission_id, question["id"]),
        ).fetchone()
        if existing:
            continue
        conn.execute(
            """INSERT INTO evaluations
               (submission_id, question_id, student_answer, ai_suggested_marks, teacher_marks,
                feedback, mistakes, explanation, improvement, mode, mode_note, approved)
               VALUES (?,?,?,?,NULL,?,?,?,?,?,?,0)""",
            (
                submission_id,
                question["id"],
                result.get("student_answer") or "",
                result["ai_suggested_marks"],
                result["feedback"],
                result["mistakes"],
                result["explanation"],
                result["improvement"],
                result["mode"],
                result["mode_note"],
            ),
        )
    conn.execute("UPDATE submissions SET status = 'evaluated' WHERE id = ?", (submission_id,))
    conn.commit()
    mode = results[0]["mode"] if results else ("gemini" if GEMINI_API_KEY else "demo")
    if mode == "gemini" and image_used:
        message = "Gemini read the uploaded file and suggested marks from the teacher's answers and rubrics. Edit them, then approve."
    elif mode == "gemini":
        message = "Gemini suggestions are ready. They use the teacher's model answers and rubrics. Edit them, then approve."
    else:
        message = "Demo suggestions are ready. They are local comparisons, not Gemini results."
    return jsonify(ok=True, mode=mode, image_used=image_used, message=message)


@app.put("/api/evaluations/<int:evaluation_id>")
@login_required("teacher")
def update_evaluation(evaluation_id):
    data = request.get_json(silent=True) or {}
    conn = get_db()
    row = conn.execute(
        """SELECT e.*, q.marks, h.teacher_id, s.status FROM evaluations e
           JOIN questions q ON q.id = e.question_id
           JOIN submissions s ON s.id = e.submission_id
           JOIN homework h ON h.id = s.homework_id
           WHERE e.id = ?""",
        (evaluation_id,),
    ).fetchone()
    if not row or row["teacher_id"] != current_user()["id"]:
        return fail("Evaluation not found.", 404)
    try:
        teacher_marks = float(data.get("teacher_marks"))
    except (TypeError, ValueError):
        return fail("Enter the mark you want to award.")
    if teacher_marks < 0 or teacher_marks > row["marks"]:
        return fail(f"Marks must be between 0 and {row['marks']}.")
    approve = bool(data.get("approve"))
    conn.execute(
        """UPDATE evaluations
           SET teacher_marks = ?, feedback = ?, mistakes = ?, explanation = ?, improvement = ?,
               approved = ?, approved_at = ?
           WHERE id = ?""",
        (
            teacher_marks,
            (data.get("feedback") or "").strip(),
            (data.get("mistakes") or "").strip(),
            (data.get("explanation") or "").strip(),
            (data.get("improvement") or "").strip(),
            1 if approve else row["approved"],
            now() if approve else row["approved_at"],
            evaluation_id,
        ),
    )
    conn.commit()
    return jsonify(ok=True)


@app.post("/api/submissions/<int:submission_id>/approve")
@login_required("teacher")
def approve_submission(submission_id):
    conn = get_db()
    user = current_user()
    row = conn.execute(
        """SELECT s.*, h.teacher_id, h.title, h.subject, h.total_marks, u.name AS student_name
           FROM submissions s
           JOIN homework h ON h.id = s.homework_id
           JOIN users u ON u.id = s.student_id
           WHERE s.id = ?""",
        (submission_id,),
    ).fetchone()
    if not row or row["teacher_id"] != user["id"]:
        return fail("Submission not found.", 404)
    evaluations = conn.execute(
        """SELECT e.*, q.marks, q.concept FROM evaluations e
           JOIN questions q ON q.id = e.question_id
           WHERE e.submission_id = ?""",
        (submission_id,),
    ).fetchall()
    questions = questions_for_homework(conn, row["homework_id"])
    if len(evaluations) < len(questions):
        return fail("Suggest marks before approving, so every question has a review.")
    overrides = {int(item["id"]): item for item in (request.get_json(silent=True) or {}).get("evaluations", [])}
    total = 0
    for evaluation in evaluations:
        payload = overrides.get(evaluation["id"], {})
        marks = payload.get("teacher_marks", evaluation["teacher_marks"])
        if marks is None:
            marks = evaluation["ai_suggested_marks"]
        try:
            marks = float(marks)
        except (TypeError, ValueError):
            return fail("Every question needs a numeric mark.")
        if marks < 0 or marks > evaluation["marks"]:
            return fail(f"Marks for one question must be between 0 and {evaluation['marks']}.")
        feedback = payload.get("feedback", evaluation["feedback"])
        mistakes = payload.get("mistakes", evaluation["mistakes"])
        explanation = payload.get("explanation", evaluation["explanation"])
        improvement = payload.get("improvement", evaluation["improvement"])
        conn.execute(
            """UPDATE evaluations
               SET teacher_marks = ?, feedback = ?, mistakes = ?, explanation = ?, improvement = ?,
                   approved = 1, approved_at = ?
               WHERE id = ?""",
            (marks, feedback or "", mistakes or "", explanation or "", improvement or "", now(), evaluation["id"]),
        )
        total += marks
        percent = round(marks * 100 / evaluation["marks"], 1) if evaluation["marks"] else 0
        record_progress(conn, row["student_id"], row["subject"], evaluation["concept"], percent, "Teacher-approved homework")
    conn.execute("UPDATE submissions SET status = 'approved' WHERE id = ?", (submission_id,))
    summary = f"{row['title']} was approved. Score: {total:g}/{row['total_marks']}."
    notify(conn, row["student_id"], "Marks approved", summary, "feedback")
    notify_parents(conn, row["student_id"], "Marks approved", f"{row['student_name']}: {summary}", "feedback")
    conn.commit()
    return jsonify(ok=True, awarded=total, total=row["total_marks"])


@app.get("/api/concepts")
@login_required()
def concept_list():
    rows = get_db().execute("SELECT * FROM concepts ORDER BY subject, name").fetchall()
    return jsonify(concepts=[dict(row) for row in rows])


@app.get("/api/practice")
@login_required("student")
def practice_history():
    rows = get_db().execute(
        """SELECT id, concept, subject, attempt, score, max_score, mode, taken_at, results_json
           FROM practice_tests WHERE student_id = ? ORDER BY id DESC""",
        (current_user()["id"],),
    ).fetchall()
    items = []
    for row in rows:
        item = dict(row)
        if item["score"] is None or not item["results_json"]:
            item["results"] = []
        else:
            item["results"] = json.loads(item["results_json"])
        item.pop("results_json", None)
        items.append(item)
    return jsonify(tests=items)


@app.post("/api/practice/generate")
@login_required("student")
def generate_practice():
    data = request.get_json(silent=True) or {}
    concept = (data.get("concept") or "").strip()
    if not concept:
        return fail("Choose a concept to practise.")
    conn = get_db()
    concept_row = conn.execute("SELECT * FROM concepts WHERE name = ?", (concept,)).fetchone()
    subject = (data.get("subject") or (concept_row["subject"] if concept_row else "General")).strip()
    gemini_questions = generate_practice_with_gemini(concept, subject)
    if gemini_questions:
        questions = gemini_questions
        mode = "gemini"
        mode_note = f"Practice questions from Gemini ({GEMINI_MODEL})."
    else:
        questions = questions_for(concept)
        mode = "demo"
        mode_note = "Demo practice set from the local question bank. Gemini was not used."
    attempt = conn.execute(
        "SELECT COUNT(*) AS c FROM practice_tests WHERE student_id = ? AND concept = ?",
        (current_user()["id"], concept),
    ).fetchone()["c"] + 1
    cur = conn.execute(
        """INSERT INTO practice_tests
           (student_id, concept, subject, attempt, questions_json, score, max_score, mode, taken_at)
           VALUES (?,?,?,?,?,NULL,NULL,?,?)""",
        (current_user()["id"], concept, subject, attempt, json.dumps(questions), mode, now()),
    )
    conn.commit()
    visible = [{"number": index + 1, "prompt": item["prompt"], "marks": item["marks"]} for index, item in enumerate(questions)]
    return jsonify(id=cur.lastrowid, concept=concept, subject=subject, attempt=attempt, mode=mode, mode_note=mode_note, questions=visible)


@app.post("/api/practice/<int:test_id>/submit")
@login_required("student")
def submit_practice(test_id):
    data = request.get_json(silent=True) or {}
    answers = data.get("answers") or []
    conn = get_db()
    row = conn.execute(
        "SELECT * FROM practice_tests WHERE id = ? AND student_id = ?",
        (test_id, current_user()["id"]),
    ).fetchone()
    if not row:
        return fail("Practice test not found.", 404)
    if row["score"] is not None:
        return fail("This attempt has already been submitted.")
    questions = json.loads(row["questions_json"])
    if len(answers) != len(questions):
        return fail("Answer every question before submitting.")
    results = []
    score = 0
    max_score = 0
    modes = set()
    for question, answer in zip(questions, answers):
        graded = evaluate_answer(str(answer or ""), question["answer"], question["rubric"], question["marks"])
        modes.add(graded["mode"])
        score += graded["ai_suggested_marks"]
        max_score += question["marks"]
        results.append({
            "prompt": question["prompt"],
            "student": str(answer or ""),
            "model_answer": question["answer"],
            "awarded": graded["ai_suggested_marks"],
            "marks": question["marks"],
            "mistakes": graded["mistakes"],
            "explanation": graded["explanation"],
            "improvement": graded["improvement"],
            "mode": graded["mode"],
            "mode_note": graded["mode_note"],
        })
    percent = round(score * 100 / max_score, 1) if max_score else 0
    previous = conn.execute(
        """SELECT score, max_score FROM practice_tests
           WHERE student_id = ? AND concept = ? AND score IS NOT NULL AND id != ?
           ORDER BY id DESC LIMIT 1""",
        (current_user()["id"], row["concept"], test_id),
    ).fetchone()
    previous_percent = None
    if previous and previous["max_score"]:
        previous_percent = round(previous["score"] * 100 / previous["max_score"], 1)
    mode = "gemini" if modes == {"gemini"} else "demo"
    conn.execute(
        "UPDATE practice_tests SET results_json = ?, score = ?, max_score = ?, mode = ?, taken_at = ? WHERE id = ?",
        (json.dumps(results), score, max_score, mode, now(), test_id),
    )
    record_progress(conn, current_user()["id"], row["subject"], row["concept"], percent, "Practice retest" if row["attempt"] > 1 else "Practice test")
    conn.commit()
    return jsonify(
        score=score,
        max_score=max_score,
        percent=percent,
        previous_percent=previous_percent,
        attempt=row["attempt"],
        mode=mode,
        results=results,
    )


@app.get("/api/dashboard/student")
@login_required("student")
def student_dashboard():
    conn = get_db()
    user = current_user()
    cards = homework_cards(conn, user)
    pending = sum(1 for card in cards if not card["submission_id"])
    approved = [card["percent"] for card in cards if card["percent"] is not None]
    average = round(sum(approved) / len(approved), 1) if approved else None
    practice = conn.execute(
        "SELECT COUNT(*) AS c FROM practice_tests WHERE student_id = ? AND score IS NOT NULL",
        (user["id"],),
    ).fetchone()["c"]
    unread = conn.execute(
        "SELECT COUNT(*) AS c FROM notifications WHERE user_id = ? AND read = 0",
        (user["id"],),
    ).fetchone()["c"]
    chart, subjects = progress_chart(conn, user["id"])
    feedback = conn.execute(
        """SELECT h.title AS homework, q.concept, e.teacher_marks, q.marks, e.feedback, e.mistakes
           FROM evaluations e
           JOIN questions q ON q.id = e.question_id
           JOIN submissions s ON s.id = e.submission_id
           JOIN homework h ON h.id = s.homework_id
           WHERE s.student_id = ? AND e.approved = 1
           ORDER BY e.approved_at DESC LIMIT 4""",
        (user["id"],),
    ).fetchall()
    upcoming = [card for card in cards if card["due_date"] >= datetime.now().date().isoformat()][:4]
    return jsonify(
        stats={"pending": pending, "average": average, "practice": practice, "unread": unread},
        chart=chart,
        subjects=subjects,
        upcoming=upcoming,
        feedback=[dict(row) for row in feedback],
        weak=weak_concepts(conn, user["id"]),
    )


@app.get("/api/dashboard/teacher")
@login_required("teacher")
def teacher_dashboard():
    conn = get_db()
    user = current_user()
    classes = conn.execute("SELECT COUNT(*) AS c FROM classes WHERE teacher_id = ?", (user["id"],)).fetchone()["c"]
    pending = conn.execute(
        """SELECT COUNT(*) AS c FROM submissions s
           JOIN homework h ON h.id = s.homework_id
           WHERE h.teacher_id = ? AND s.status != 'approved'""",
        (user["id"],),
    ).fetchone()["c"]
    flagged = conn.execute(
        """SELECT COUNT(DISTINCT r.submission_id) AS c
           FROM similarity_reports r
           JOIN submissions s ON s.id = r.submission_id
           JOIN homework h ON h.id = s.homework_id
           WHERE h.teacher_id = ? AND r.flagged = 1""",
        (user["id"],),
    ).fetchone()["c"]
    queue = conn.execute(
        """SELECT s.id, s.status, s.submitted_at, u.name AS student, h.title AS homework
           FROM submissions s
           JOIN users u ON u.id = s.student_id
           JOIN homework h ON h.id = s.homework_id
           WHERE h.teacher_id = ? AND s.status != 'approved'
           ORDER BY s.submitted_at DESC LIMIT 6""",
        (user["id"],),
    ).fetchall()
    class_rows = conn.execute("SELECT * FROM classes WHERE teacher_id = ?", (user["id"],)).fetchall()
    bars = []
    percents = []
    for classroom in class_rows:
        students = conn.execute(
            """SELECT u.id, u.name FROM users u
               JOIN class_students cs ON cs.student_id = u.id
               WHERE cs.class_id = ?""",
            (classroom["id"],),
        ).fetchall()
        for student in students:
            subs = conn.execute(
                """SELECT s.id, h.total_marks FROM submissions s
                   JOIN homework h ON h.id = s.homework_id
                   WHERE s.student_id = ? AND h.class_id = ? AND s.status = 'approved'""",
                (student["id"], classroom["id"]),
            ).fetchall()
            values = []
            for sub in subs:
                percent = approved_percent(conn, sub["id"], sub["total_marks"])
                if percent is not None:
                    values.append(percent)
            if values:
                average = round(sum(values) / len(values), 1)
                percents.append(average)
                bars.append({
                    "name": f"{student['name'].split()[0]} · {classroom['subject'][:4]}",
                    "student": student["name"],
                    "class_name": classroom["name"],
                    "average": average,
                })
    overall = round(sum(percents) / len(percents), 1) if percents else None
    return jsonify(
        stats={"classes": classes, "pending_reviews": pending, "flagged": flagged, "average": overall},
        queue=[dict(row) for row in queue],
        bars=bars,
    )


@app.get("/api/dashboard/parent")
@login_required("parent")
def parent_dashboard():
    conn = get_db()
    user = current_user()
    children = conn.execute(
        """SELECT u.id, u.name, u.email FROM users u
           JOIN parent_links p ON p.student_id = u.id
           WHERE p.parent_id = ? ORDER BY u.name""",
        (user["id"],),
    ).fetchall()
    student_id = resolve_student(conn, user)
    payload = {"children": [dict(row) for row in children], "student_id": student_id}
    if not student_id:
        payload.update(stats={"completion": None, "average": None, "weak": 0}, homework=[], chart=[], subjects=[], weak=[])
        return jsonify(**payload)
    cards = homework_cards(conn, user)
    done = sum(1 for card in cards if card["submission_id"])
    completion = round(done * 100 / len(cards), 1) if cards else None
    approved = [card["percent"] for card in cards if card["percent"] is not None]
    average = round(sum(approved) / len(approved), 1) if approved else None
    chart, subjects = progress_chart(conn, student_id)
    weak = weak_concepts(conn, student_id)
    payload.update(
        stats={"completion": completion, "average": average, "weak": len(weak), "assigned": len(cards), "submitted": done},
        homework=cards,
        chart=chart,
        subjects=subjects,
        weak=weak,
    )
    return jsonify(**payload)


@app.post("/api/parent/link")
@login_required("parent")
def link_child():
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    conn = get_db()
    student = conn.execute(
        "SELECT id, name FROM users WHERE email = ? AND role = 'student'",
        (email,),
    ).fetchone()
    if not student:
        return fail("No student account uses that email.")
    try:
        conn.execute(
            "INSERT INTO parent_links (parent_id, student_id) VALUES (?,?)",
            (current_user()["id"], student["id"]),
        )
    except sqlite3.IntegrityError:
        return fail("That student is already linked to your account.")
    conn.commit()
    return jsonify(ok=True, student={"id": student["id"], "name": student["name"]})


@app.get("/api/performance")
@login_required("teacher")
def performance():
    conn = get_db()
    class_id = request.args.get("class_id", type=int)
    classes = conn.execute(
        "SELECT id, name, subject FROM classes WHERE teacher_id = ? ORDER BY name",
        (current_user()["id"],),
    ).fetchall()
    if not classes:
        return jsonify(classes=[], students=[], homework=[])
    if not class_id:
        class_id = classes[0]["id"]
    classroom = conn.execute(
        "SELECT * FROM classes WHERE id = ? AND teacher_id = ?",
        (class_id, current_user()["id"]),
    ).fetchone()
    if not classroom:
        return fail("Class not found.", 404)
    homework = conn.execute(
        "SELECT id, title, total_marks, due_date FROM homework WHERE class_id = ? ORDER BY due_date",
        (class_id,),
    ).fetchall()
    students = conn.execute(
        """SELECT u.id, u.name FROM users u
           JOIN class_students cs ON cs.student_id = u.id
           WHERE cs.class_id = ? ORDER BY u.name""",
        (class_id,),
    ).fetchall()
    table = []
    for student in students:
        scores = []
        cells = []
        for item in homework:
            submission = conn.execute(
                "SELECT id, status FROM submissions WHERE homework_id = ? AND student_id = ?",
                (item["id"], student["id"]),
            ).fetchone()
            if not submission:
                cells.append({"homework_id": item["id"], "status": "missing", "percent": None})
                continue
            percent = approved_percent(conn, submission["id"], item["total_marks"]) if submission["status"] == "approved" else None
            if percent is not None:
                scores.append(percent)
            cells.append({"homework_id": item["id"], "status": submission["status"], "percent": percent, "submission_id": submission["id"]})
        table.append({
            "id": student["id"],
            "name": student["name"],
            "average": round(sum(scores) / len(scores), 1) if scores else None,
            "cells": cells,
        })
    return jsonify(
        classes=[dict(row) for row in classes],
        class_id=class_id,
        subject=classroom["subject"],
        homework=[dict(row) for row in homework],
        students=table,
    )


@app.get("/api/confusion")
@login_required("teacher")
def confusion():
    conn = get_db()
    class_id = request.args.get("class_id", type=int)
    classes = conn.execute(
        "SELECT id, name, subject FROM classes WHERE teacher_id = ?",
        (current_user()["id"],),
    ).fetchall()
    if not class_id and classes:
        class_id = classes[0]["id"]
    classroom = None
    if class_id:
        classroom = conn.execute(
            "SELECT * FROM classes WHERE id = ? AND teacher_id = ?",
            (class_id, current_user()["id"]),
        ).fetchone()
        if not classroom:
            return fail("Class not found.", 404)
    topics = []
    if classroom:
        rows = conn.execute(
            """SELECT q.concept,
                      COUNT(*) AS attempts,
                      SUM(CASE WHEN e.teacher_marks * 1.0 < q.marks * 0.7 THEN 1 ELSE 0 END) AS mistakes,
                      GROUP_CONCAT(CASE WHEN e.teacher_marks * 1.0 < q.marks * 0.7 THEN e.mistakes END, ' || ') AS samples
               FROM evaluations e
               JOIN questions q ON q.id = e.question_id
               JOIN submissions s ON s.id = e.submission_id
               JOIN homework h ON h.id = s.homework_id
               WHERE h.class_id = ? AND e.approved = 1
               GROUP BY q.concept
               ORDER BY mistakes DESC""",
            (class_id,),
        ).fetchall()
        for row in rows:
            attempts = row["attempts"] or 0
            mistakes = row["mistakes"] or 0
            sample = (row["samples"] or "").split(" || ")
            sample = [part for part in sample if part and part.strip() and part.strip() != "None"]
            topics.append({
                "concept": row["concept"],
                "attempts": attempts,
                "mistakes": mistakes,
                "rate": round(mistakes * 100 / attempts, 1) if attempts else 0,
                "sample": sample[0] if sample else "",
            })
    return jsonify(classes=[dict(row) for row in classes], class_id=class_id, topics=topics)


@app.get("/api/knowledge-map")
@login_required()
def knowledge_map():
    conn = get_db()
    user = current_user()
    student_id = resolve_student(conn, user)
    if user["role"] == "teacher":
        requested = request.args.get("student_id", type=int)
        if not requested:
            first = conn.execute(
                """SELECT cs.student_id FROM class_students cs
                   JOIN classes c ON c.id = cs.class_id
                   WHERE c.teacher_id = ? ORDER BY cs.student_id LIMIT 1""",
                (user["id"],),
            ).fetchone()
            student_id = first["student_id"] if first else None
        elif can_view_student(conn, user, requested):
            student_id = requested
        else:
            return fail("That student is not in your classes.", 403)
    if not student_id:
        return jsonify(nodes=[], student=None)
    if not can_view_student(conn, user, student_id):
        return fail("You cannot view this map.", 403)
    student = conn.execute("SELECT id, name FROM users WHERE id = ?", (student_id,)).fetchone()
    subject_rows = conn.execute(
        """SELECT DISTINCT c.subject FROM classes c
           JOIN class_students cs ON cs.class_id = c.id
           WHERE cs.student_id = ?""",
        (student_id,),
    ).fetchall()
    subjects = [row["subject"] for row in subject_rows] or []
    if not subjects:
        concepts = []
    else:
        placeholders = ",".join("?" for _ in subjects)
        concepts = conn.execute(
            f"SELECT * FROM concepts WHERE subject IN ({placeholders}) ORDER BY subject, id",
            subjects,
        ).fetchall()
    latest = {(item["subject"], item["concept"]): item["score_percent"] for item in latest_concepts(conn, student_id)}
    nodes = []
    for concept in concepts:
        score = latest.get((concept["subject"], concept["name"]))
        if score is None:
            status = "not_started"
        elif score >= 75:
            status = "strong"
        elif score >= 50:
            status = "developing"
        else:
            status = "needs_improvement"
        nodes.append({
            "subject": concept["subject"],
            "concept": concept["name"],
            "prerequisites": [part.strip() for part in (concept["prerequisites"] or "").split(",") if part.strip()],
            "score": score,
            "status": status,
        })
    if user["role"] == "teacher":
        roster = conn.execute(
            """SELECT DISTINCT u.id, u.name FROM users u
               JOIN class_students cs ON cs.student_id = u.id
               JOIN classes c ON c.id = cs.class_id
               WHERE c.teacher_id = ? ORDER BY u.name""",
            (user["id"],),
        ).fetchall()
    elif user["role"] == "parent":
        roster = conn.execute(
            """SELECT u.id, u.name FROM users u
               JOIN parent_links p ON p.student_id = u.id
               WHERE p.parent_id = ? ORDER BY u.name""",
            (user["id"],),
        ).fetchall()
    else:
        roster = []
    return jsonify(student=dict(student) if student else None, nodes=nodes, roster=[dict(item) for item in roster])


@app.get("/api/reports/<int:student_id>")
@login_required()
def report(student_id):
    conn = get_db()
    user = current_user()
    if not can_view_student(conn, user, student_id):
        return fail("You cannot open this report.", 403)
    student = conn.execute("SELECT id, name, email FROM users WHERE id = ?", (student_id,)).fetchone()
    rows = conn.execute(
        """SELECT h.title, h.subject, h.due_date, h.total_marks, s.id AS submission_id, c.name AS class_name
           FROM homework h
           JOIN classes c ON c.id = h.class_id
           JOIN class_students cs ON cs.class_id = c.id AND cs.student_id = ?
           LEFT JOIN submissions s ON s.homework_id = h.id AND s.student_id = ?
           ORDER BY h.due_date""",
        (student_id, student_id),
    ).fetchall()
    homework = []
    for row in rows:
        item = {
            "title": row["title"],
            "subject": row["subject"],
            "class_name": row["class_name"],
            "due_date": row["due_date"],
            "total": row["total_marks"],
            "awarded": None,
            "feedback": "",
        }
        if row["submission_id"]:
            percent = approved_percent(conn, row["submission_id"], row["total_marks"])
            if percent is not None:
                awarded, _marked = submission_score(conn, row["submission_id"])
                item["awarded"] = awarded
                notes = conn.execute(
                    "SELECT feedback FROM evaluations WHERE submission_id = ? AND approved = 1 AND feedback != '' LIMIT 2",
                    (row["submission_id"],),
                ).fetchall()
                item["feedback"] = " ".join(note["feedback"] for note in notes)
        homework.append(item)
    subjects = defaultdict(list)
    for item in latest_concepts(conn, student_id):
        subjects[item["subject"]].append(item["score_percent"])
    subject_averages = [
        {"subject": subject, "average": round(sum(scores) / len(scores), 1)}
        for subject, scores in subjects.items()
    ]
    return jsonify(
        student=dict(student),
        generated_at=now(),
        subjects=subject_averages,
        concepts=latest_concepts(conn, student_id),
        homework=homework,
        weak=weak_concepts(conn, student_id),
        note="Only teacher-approved homework marks are included.",
    )


@app.errorhandler(413)
def too_large(_exc):
    return fail("Files must be 8 MB or smaller.", 413)


@app.errorhandler(404)
def missing(_exc):
    return fail("That page or record was not found.", 404)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    print(f"EDUCHECK AI API at http://0.0.0.0:{port}")
    print("Evaluation mode:", "Gemini" if GEMINI_API_KEY else "Demo (no GEMINI_API_KEY)")
    app.run(host="0.0.0.0", port=port, debug=False, threaded=True)
