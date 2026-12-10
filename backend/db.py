import sqlite3
from datetime import datetime, timezone

from config import DATABASE_DIR, DB_PATH, UPLOAD_DIR

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('student','teacher','parent')),
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS classes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    subject TEXT NOT NULL,
    grade TEXT NOT NULL,
    teacher_id INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (teacher_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS class_students (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    class_id INTEGER NOT NULL,
    student_id INTEGER NOT NULL,
    UNIQUE(class_id, student_id),
    FOREIGN KEY (class_id) REFERENCES classes(id),
    FOREIGN KEY (student_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS parent_links (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    parent_id INTEGER NOT NULL,
    student_id INTEGER NOT NULL,
    UNIQUE(parent_id, student_id),
    FOREIGN KEY (parent_id) REFERENCES users(id),
    FOREIGN KEY (student_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS homework (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    class_id INTEGER NOT NULL,
    teacher_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    description TEXT,
    subject TEXT NOT NULL,
    due_date TEXT NOT NULL,
    total_marks INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (class_id) REFERENCES classes(id),
    FOREIGN KEY (teacher_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS questions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    homework_id INTEGER NOT NULL,
    prompt TEXT NOT NULL,
    correct_answer TEXT NOT NULL,
    rubric TEXT NOT NULL,
    marks INTEGER NOT NULL,
    concept TEXT NOT NULL,
    prerequisites TEXT DEFAULT '',
    sort_order INTEGER DEFAULT 0,
    FOREIGN KEY (homework_id) REFERENCES homework(id)
);

CREATE TABLE IF NOT EXISTS submissions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    homework_id INTEGER NOT NULL,
    student_id INTEGER NOT NULL,
    file_path TEXT,
    original_name TEXT,
    file_type TEXT,
    extracted_text TEXT DEFAULT '',
    ocr_note TEXT DEFAULT '',
    status TEXT NOT NULL DEFAULT 'submitted',
    submitted_at TEXT NOT NULL,
    UNIQUE(homework_id, student_id),
    FOREIGN KEY (homework_id) REFERENCES homework(id),
    FOREIGN KEY (student_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS evaluations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    submission_id INTEGER NOT NULL,
    question_id INTEGER NOT NULL,
    student_answer TEXT DEFAULT '',
    ai_suggested_marks REAL,
    teacher_marks REAL,
    feedback TEXT DEFAULT '',
    mistakes TEXT DEFAULT '',
    explanation TEXT DEFAULT '',
    improvement TEXT DEFAULT '',
    mode TEXT NOT NULL DEFAULT 'demo',
    mode_note TEXT DEFAULT '',
    approved INTEGER NOT NULL DEFAULT 0,
    approved_at TEXT,
    UNIQUE(submission_id, question_id),
    FOREIGN KEY (submission_id) REFERENCES submissions(id),
    FOREIGN KEY (question_id) REFERENCES questions(id)
);

CREATE TABLE IF NOT EXISTS similarity_reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    submission_id INTEGER NOT NULL,
    compared_submission_id INTEGER NOT NULL,
    similarity_percent REAL NOT NULL,
    matching_excerpt TEXT DEFAULT '',
    flagged INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    FOREIGN KEY (submission_id) REFERENCES submissions(id),
    FOREIGN KEY (compared_submission_id) REFERENCES submissions(id)
);

CREATE TABLE IF NOT EXISTS practice_tests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    concept TEXT NOT NULL,
    subject TEXT NOT NULL,
    attempt INTEGER NOT NULL,
    questions_json TEXT NOT NULL,
    results_json TEXT,
    score REAL,
    max_score REAL,
    mode TEXT,
    taken_at TEXT NOT NULL,
    FOREIGN KEY (student_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS progress (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    subject TEXT NOT NULL,
    concept TEXT NOT NULL,
    score_percent REAL NOT NULL,
    source TEXT NOT NULL,
    recorded_at TEXT NOT NULL,
    FOREIGN KEY (student_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    message TEXT NOT NULL,
    ntype TEXT NOT NULL,
    read INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS concepts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    subject TEXT NOT NULL,
    name TEXT NOT NULL,
    prerequisites TEXT DEFAULT '',
    UNIQUE(subject, name)
);
"""


def now():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def get_connection():
    DATABASE_DIR.mkdir(parents=True, exist_ok=True)
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_connection()
    conn.executescript(SCHEMA)
    conn.commit()
    from seed import seed

    seed(conn)
    conn.close()


def notify(conn, user_id, title, message, ntype):
    conn.execute(
        "INSERT INTO notifications (user_id, title, message, ntype, read, created_at) VALUES (?,?,?,?,0,?)",
        (user_id, title, message, ntype, now()),
    )


def record_progress(conn, student_id, subject, concept, score_percent, source):
    conn.execute(
        """INSERT INTO progress (student_id, subject, concept, score_percent, source, recorded_at)
           VALUES (?,?,?,?,?,?)""",
        (student_id, subject, concept, score_percent, source, now()),
    )
