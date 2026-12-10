from datetime import date, timedelta
from textwrap import wrap

from PIL import Image, ImageDraw
from werkzeug.security import generate_password_hash

from config import UPLOAD_DIR
from db import notify, record_progress
from services.similarity_service import compare_texts

PASSWORD = generate_password_hash("password123")


def _stamp(day):
    return f"{day.isoformat()}T09:00:00+00:00"


def _write_sheet(filename, title, body):
    image = Image.new("RGB", (1100, 1500), "#fffdf8")
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, 1100, 96), fill="#0f766e")
    draw.text((36, 34), title[:70], fill="white")
    y = 130
    for paragraph in body.split("\n"):
        lines = wrap(paragraph, width=78) or [""]
        for line in lines:
            safe = line.encode("ascii", "replace").decode("ascii")
            draw.text((40, y), safe, fill="#1c2430")
            y += 32
        y += 10
    path = UPLOAD_DIR / filename
    image.save(path, "PNG")
    return filename


def seed(conn):
    existing = conn.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"]
    if existing:
        return

    today = date.today()

    def add_user(name, email, role):
        cur = conn.execute(
            "INSERT INTO users (name, email, password_hash, role, created_at) VALUES (?,?,?,?,?)",
            (name, email, PASSWORD, role, _stamp(today - timedelta(days=40))),
        )
        return cur.lastrowid

    teacher_id = add_user("Priya Sharma", "teacher@educheck.ai", "teacher")
    aarav_id = add_user("Aarav Mehta", "student@educheck.ai", "student")
    diya_id = add_user("Diya Kapoor", "diya@educheck.ai", "student")
    rohan_id = add_user("Rohan Iyer", "rohan@educheck.ai", "student")
    parent_id = add_user("Anil Mehta", "parent@educheck.ai", "parent")
    parent2_id = add_user("Meera Kapoor", "meera@educheck.ai", "parent")

    conn.execute("INSERT INTO parent_links (parent_id, student_id) VALUES (?,?)", (parent_id, aarav_id))
    conn.execute("INSERT INTO parent_links (parent_id, student_id) VALUES (?,?)", (parent2_id, diya_id))

    maths_id = conn.execute(
        "INSERT INTO classes (name, subject, grade, teacher_id, created_at) VALUES (?,?,?,?,?)",
        ("Grade 8 Mathematics", "Mathematics", "Grade 8", teacher_id, _stamp(today - timedelta(days=30))),
    ).lastrowid
    science_id = conn.execute(
        "INSERT INTO classes (name, subject, grade, teacher_id, created_at) VALUES (?,?,?,?,?)",
        ("Grade 8 Science", "Science", "Grade 8", teacher_id, _stamp(today - timedelta(days=30))),
    ).lastrowid

    for class_id in (maths_id, science_id):
        for student_id in (aarav_id, diya_id, rohan_id):
            conn.execute(
                "INSERT INTO class_students (class_id, student_id) VALUES (?,?)",
                (class_id, student_id),
            )

    concepts = [
        ("Mathematics", "Whole numbers", ""),
        ("Mathematics", "Integers", "Whole numbers"),
        ("Mathematics", "Fractions", "Whole numbers"),
        ("Mathematics", "Algebraic expressions", "Integers"),
        ("Mathematics", "Linear equations", "Integers, Fractions"),
        ("Science", "Cells", ""),
        ("Science", "Photosynthesis", "Cells"),
        ("Science", "Forces", ""),
        ("Science", "Motion", "Forces"),
    ]
    conn.executemany(
        "INSERT INTO concepts (subject, name, prerequisites) VALUES (?,?,?)",
        concepts,
    )

    def add_homework(class_id, title, description, subject, due, questions):
        total = sum(item["marks"] for item in questions)
        homework_id = conn.execute(
            """INSERT INTO homework
               (class_id, teacher_id, title, description, subject, due_date, total_marks, created_at)
               VALUES (?,?,?,?,?,?,?,?)""",
            (class_id, teacher_id, title, description, subject, due.isoformat(), total, _stamp(due - timedelta(days=7))),
        ).lastrowid
        for index, item in enumerate(questions):
            conn.execute(
                """INSERT INTO questions
                   (homework_id, prompt, correct_answer, rubric, marks, concept, prerequisites, sort_order)
                   VALUES (?,?,?,?,?,?,?,?)""",
                (
                    homework_id,
                    item["prompt"],
                    item["answer"],
                    item["rubric"],
                    item["marks"],
                    item["concept"],
                    item.get("prerequisites", ""),
                    index,
                ),
            )
        return homework_id

    linear_id = add_homework(
        maths_id,
        "Linear equations practice",
        "Show the inverse operation for every step. Full sentences for the explanation question.",
        "Mathematics",
        today + timedelta(days=3),
        [
            {
                "prompt": "Solve 3x - 4 = 11. Show each step.",
                "answer": "Add 4 to both sides to get 3x = 15. Divide by 3. x = 5.",
                "rubric": "2 marks for adding 4, 2 marks for dividing by 3, 1 mark for x = 5.",
                "marks": 5,
                "concept": "Linear equations",
                "prerequisites": "Integers, Fractions",
            },
            {
                "prompt": "A number increased by 7 is 22. Write the equation and solve it.",
                "answer": "x + 7 = 22, so x = 15.",
                "rubric": "3 marks for the equation and 2 marks for x = 15.",
                "marks": 5,
                "concept": "Linear equations",
                "prerequisites": "Integers",
            },
            {
                "prompt": "Explain what it means to isolate the variable.",
                "answer": "Use inverse operations so the variable is alone on one side while both sides stay equal.",
                "rubric": "Full marks for inverse operations and keeping the equation balanced.",
                "marks": 5,
                "concept": "Algebraic expressions",
                "prerequisites": "Integers",
            },
        ],
    )
    fractions_id = add_homework(
        maths_id,
        "Fractions checkpoint",
        "Simplify answers. For the last question, explain the method before the calculation.",
        "Mathematics",
        today - timedelta(days=12),
        [
            {
                "prompt": "Add 3/4 + 1/2.",
                "answer": "1/2 = 2/4, so 3/4 + 2/4 = 5/4 = 1 1/4.",
                "rubric": "Marks for the common denominator, the sum, and the mixed number.",
                "marks": 6,
                "concept": "Fractions",
                "prerequisites": "Whole numbers",
            },
            {
                "prompt": "Find 2/5 of 30.",
                "answer": "30 divided by 5 is 6, and 6 times 2 is 12.",
                "rubric": "Full marks for 12 with a correct method.",
                "marks": 6,
                "concept": "Fractions",
                "prerequisites": "Whole numbers",
            },
            {
                "prompt": "Explain how to divide fractions and compute 3/4 ÷ 1/2.",
                "answer": "Multiply by the reciprocal. 3/4 × 2/1 = 6/4 = 3/2.",
                "rubric": "Marks for the reciprocal method and the result 3/2.",
                "marks": 8,
                "concept": "Fractions",
                "prerequisites": "Whole numbers",
            },
        ],
    )
    photo_id = add_homework(
        science_id,
        "Photosynthesis check",
        "Use the word equation, not chemical symbols.",
        "Science",
        today + timedelta(days=5),
        [
            {
                "prompt": "Where in the cell does photosynthesis take place?",
                "answer": "Photosynthesis takes place in the chloroplast.",
                "rubric": "Full marks for chloroplast.",
                "marks": 4,
                "concept": "Photosynthesis",
                "prerequisites": "Cells",
            },
            {
                "prompt": "Write the word equation for photosynthesis.",
                "answer": "Carbon dioxide + water, with light, gives glucose + oxygen.",
                "rubric": "Marks for both reactants, both products, and light.",
                "marks": 6,
                "concept": "Photosynthesis",
                "prerequisites": "Cells",
            },
        ],
    )

    def question_ids(homework_id):
        rows = conn.execute(
            "SELECT id FROM questions WHERE homework_id = ? ORDER BY sort_order",
            (homework_id,),
        ).fetchall()
        return [row["id"] for row in rows]

    linear_q = question_ids(linear_id)
    fraction_q = question_ids(fractions_id)
    photo_q = question_ids(photo_id)

    aarav_linear = """Q1. 3x - 4 = 11. Add 4: 3x = 15. Divide by 3. x = 5.
Q2. x + 7 = 22. x = 15.
Q3. Isolating the variable means getting the letter alone. I am not sure about keeping both sides equal."""
    diya_linear = """Q1. 3x - 4 = 11. 3x = 7. x = 7/3.
Q2. The equation is x + 7 = 22 so x = 15.
Q3. Isolate means the variable is by itself on one side of the equation."""
    aarav_fractions = """Q1. 3/4 + 1/2 = 3/4 + 2/4 = 5/4 = 1 1/4.
Q2. 2/5 of 30 is 12.
Q3. To divide fractions I multiply by the reciprocal. 3/4 ÷ 1/2 = 3/4 × 2/1 = 3/2."""
    diya_fractions = """Q1. 3/4 + 1/2 = 3/4 + 2/4 = 5/4 which is 1 1/4.
Q2. 2/5 of 30 is 12.
Q3. To divide fractions I multiply by the reciprocal. 3/4 ÷ 1/2 = 3/4 × 2/1 = 3/2."""
    rohan_fractions = """Q1. One half is two quarters. Three quarters plus two quarters is five quarters, which is 1.25.
Q2. Thirty divided by five is six, and six times two is twelve.
Q3. Keep the first fraction, flip the second, then multiply. Three quarters times two is one and a half."""
    rohan_photo = """Q1. It happens in the leaf. I think the green part is the chloroplast.
Q2. Plants use sunlight, water and carbon dioxide to make food and oxygen."""

    def add_submission(homework_id, student_id, body, filename, title, status, when):
        stored = _write_sheet(filename, title, body)
        cur = conn.execute(
            """INSERT INTO submissions
               (homework_id, student_id, file_path, original_name, file_type, extracted_text, ocr_note, status, submitted_at)
               VALUES (?,?,?,?,?,?,?,?,?)""",
            (
                homework_id,
                student_id,
                stored,
                filename,
                "image/png",
                body,
                "Sample submission stored with its text so the demo works even if Tesseract is not installed.",
                status,
                when,
            ),
        )
        return cur.lastrowid

    aarav_linear_id = add_submission(
        linear_id, aarav_id, aarav_linear, "aarav-linear.png", "Aarav — Linear equations",
        "approved", _stamp(today - timedelta(days=1)),
    )
    diya_linear_id = add_submission(
        linear_id, diya_id, diya_linear, "diya-linear.png", "Diya — Linear equations",
        "evaluated", _stamp(today - timedelta(days=1)),
    )
    aarav_frac_id = add_submission(
        fractions_id, aarav_id, aarav_fractions, "aarav-fractions.png", "Aarav — Fractions",
        "approved", _stamp(today - timedelta(days=14)),
    )
    diya_frac_id = add_submission(
        fractions_id, diya_id, diya_fractions, "diya-fractions.png", "Diya — Fractions",
        "approved", _stamp(today - timedelta(days=14)),
    )
    rohan_frac_id = add_submission(
        fractions_id, rohan_id, rohan_fractions, "rohan-fractions.png", "Rohan — Fractions",
        "approved", _stamp(today - timedelta(days=13)),
    )
    rohan_photo_id = add_submission(
        photo_id, rohan_id, rohan_photo, "rohan-photo.png", "Rohan — Photosynthesis",
        "submitted", _stamp(today),
    )

    def add_eval(submission_id, question_id, answer, suggested, teacher, feedback, mistakes, explanation, improvement, approved, when):
        conn.execute(
            """INSERT INTO evaluations
               (submission_id, question_id, student_answer, ai_suggested_marks, teacher_marks,
                feedback, mistakes, explanation, improvement, mode, mode_note, approved, approved_at)
               VALUES (?,?,?,?,?,?,?,?,?,'demo',?, ?, ?)""",
            (
                submission_id,
                question_id,
                answer,
                suggested,
                teacher,
                feedback,
                mistakes,
                explanation,
                improvement,
                "Demo evaluation mode. This sample was prepared locally and was not produced by Gemini.",
                1 if approved else 0,
                when if approved else None,
            ),
        )

    approved_on = _stamp(today - timedelta(days=1))
    older = _stamp(today - timedelta(days=11))

    add_eval(aarav_linear_id, linear_q[0], "Add 4: 3x = 15. x = 5.", 5, 5,
             "Clear steps and the correct value.", "None on this question.",
             "Adding 4 undoes the subtraction, then dividing by 3 isolates x.",
             "Keep writing one operation per line.", True, approved_on)
    add_eval(aarav_linear_id, linear_q[1], "x + 7 = 22, x = 15.", 5, 5,
             "Equation and solution are both correct.", "None on this question.",
             "The phrase 'increased by' becomes addition.",
             "Continue translating words into equations this way.", True, approved_on)
    add_eval(aarav_linear_id, linear_q[2], "Getting the letter alone.", 2, 2.5,
             "You have the idea of isolating x, but the balance of both sides is missing.",
             "The answer does not say that both sides must stay equal.",
             "Isolating the variable means using inverse operations so x is alone, without changing the equality.",
             "Add one sentence about inverse operations and balance.", True, approved_on)

    add_eval(diya_linear_id, linear_q[0], "3x = 7, x = 7/3.", 1.5, None,
             "The first inverse step was subtracted instead of added.",
             "4 was subtracted from 11 instead of added.",
             "3x - 4 = 11 means 4 has been taken away. Add 4 back to both sides before dividing.",
             "Redo question 1 from the original equation and check by substitution.", False, None)
    add_eval(diya_linear_id, linear_q[1], "x + 7 = 22, x = 15.", 5, None,
             "Correct equation and solution.", "None on this question.",
             "'Increased by 7' is written as + 7.",
             "This question is secure.", False, None)
    add_eval(diya_linear_id, linear_q[2], "The variable is by itself.", 3, None,
             "A good start. Name the inverse operation as well.",
             "Inverse operations are not mentioned.",
             "The variable is alone because an inverse operation undoes each step.",
             "Add the words 'inverse operation' to the explanation.", False, None)

    add_eval(aarav_frac_id, fraction_q[0], "5/4 = 1 1/4", 6, 6, "Correct common denominator and mixed number.",
             "None.", "Halves become quarters before adding.", "Keep this method.", True, older)
    add_eval(aarav_frac_id, fraction_q[1], "12", 6, 6, "Correct.", "None.", "Divide by the denominator, then multiply by the numerator.",
             "Keep this method.", True, older)
    add_eval(aarav_frac_id, fraction_q[2], "3/2", 8, 6, "The calculation is right. The explanation is very brief.",
             "The reciprocal method is named but not explained in a full sentence.",
             "Dividing by a fraction is the same as multiplying by its flipped form.",
             "Write one sentence that says 'multiply by the reciprocal' before the arithmetic.", True, older)

    add_eval(diya_frac_id, fraction_q[0], "5/4 = 1 1/4", 6, 6, "Correct.", "None.", "Same method as expected.", "Secure.", True, older)
    add_eval(diya_frac_id, fraction_q[1], "12", 6, 6, "Correct.", "None.", "2/5 of 30 is 12.", "Secure.", True, older)
    add_eval(diya_frac_id, fraction_q[2], "3/2", 8, 5, "Arithmetic is correct. Show the flip more explicitly next time.",
             "The reciprocal step is compressed into one line.",
             "Flip the second fraction, then multiply.", "Write the flipped fraction on its own line.", True, older)

    add_eval(rohan_frac_id, fraction_q[0], "5/4 or 1.25", 6, 5, "Correct result. The class format asked for a mixed number too.",
             "1 1/4 was not written.", "Five quarters is one and one quarter.", "Add the mixed number beside the decimal.", True, older)
    add_eval(rohan_frac_id, fraction_q[1], "12", 6, 6, "Clear method.", "None.", "Division then multiplication is correct.", "Secure.", True, older)
    add_eval(rohan_frac_id, fraction_q[2], "one and a half", 6, 4, "The method is right. Use the fraction 3/2 as well as words.",
             "The exact fraction 3/2 is missing.", "One and a half is 3/2.", "Write the fraction beside the words.", True, older)

    pairs = [
        (aarav_frac_id, diya_frac_id, aarav_fractions, diya_fractions),
        (diya_frac_id, aarav_frac_id, diya_fractions, aarav_fractions),
        (aarav_frac_id, rohan_frac_id, aarav_fractions, rohan_fractions),
        (rohan_frac_id, aarav_frac_id, rohan_fractions, aarav_fractions),
        (diya_frac_id, rohan_frac_id, diya_fractions, rohan_fractions),
        (rohan_frac_id, diya_frac_id, rohan_fractions, diya_fractions),
    ]
    for left_id, right_id, left_text, right_text in pairs:
        result = compare_texts(left_text, right_text)
        conn.execute(
            """INSERT INTO similarity_reports
               (submission_id, compared_submission_id, similarity_percent, matching_excerpt, flagged, created_at)
               VALUES (?,?,?,?,?,?)""",
            (left_id, right_id, result["similarity_percent"], result["matching_excerpt"], result["flagged"], older),
        )

    history = [
        (aarav_id, "Mathematics", "Fractions", 70, 28),
        (aarav_id, "Mathematics", "Fractions", 90, 12),
        (aarav_id, "Mathematics", "Linear equations", 55, 20),
        (aarav_id, "Mathematics", "Linear equations", 83, 1),
        (aarav_id, "Science", "Cells", 84, 21),
        (aarav_id, "Science", "Forces", 58, 18),
        (aarav_id, "Science", "Photosynthesis", 48, 9),
        (aarav_id, "Mathematics", "Whole numbers", 92, 35),
        (aarav_id, "Mathematics", "Integers", 80, 26),
        (aarav_id, "Mathematics", "Algebraic expressions", 64, 8),
        (aarav_id, "Science", "Motion", 71, 6),
        (diya_id, "Mathematics", "Fractions", 85, 12),
        (diya_id, "Mathematics", "Linear equations", 60, 6),
        (diya_id, "Science", "Cells", 78, 16),
        (diya_id, "Science", "Forces", 74, 8),
        (rohan_id, "Mathematics", "Fractions", 75, 13),
        (rohan_id, "Science", "Cells", 80, 15),
        (rohan_id, "Science", "Photosynthesis", 62, 4),
        (rohan_id, "Science", "Forces", 88, 7),
    ]
    for student_id, subject, concept, score, days_ago in history:
        conn.execute(
            """INSERT INTO progress (student_id, subject, concept, score_percent, source, recorded_at)
               VALUES (?,?,?,?,?,?)""",
            (student_id, subject, concept, score, "Sample progress", _stamp(today - timedelta(days=days_ago))),
        )

    # Approved homework also contributes a progress point.
    record_progress(conn, aarav_id, "Mathematics", "Fractions", 90, "Teacher-approved homework")
    record_progress(conn, diya_id, "Mathematics", "Fractions", 85, "Teacher-approved homework")
    record_progress(conn, rohan_id, "Mathematics", "Fractions", 75, "Teacher-approved homework")
    record_progress(conn, aarav_id, "Mathematics", "Linear equations", 83, "Teacher-approved homework")

    messages = [
        (aarav_id, "Homework due soon", "Linear equations practice is due in 3 days.", "deadline"),
        (diya_id, "Homework due soon", "Linear equations practice is due in 3 days.", "deadline"),
        (rohan_id, "Homework due soon", "Photosynthesis check is due in 5 days. Your upload is waiting for review.", "deadline"),
        (teacher_id, "New submission", "Rohan Iyer uploaded Photosynthesis check.", "submission"),
        (teacher_id, "Review recommended", "Aarav Mehta and Diya Kapoor used very similar wording on Fractions checkpoint. This is a prompt to review, not an accusation.", "similarity"),
        (aarav_id, "Marks approved", "Priya Sharma approved Fractions checkpoint. You scored 18/20.", "feedback"),
        (parent_id, "Marks approved", "Aarav's Fractions checkpoint was approved: 18/20.", "feedback"),
        (diya_id, "Evaluation waiting", "Your Linear equations practice has a demo suggestion. Marks appear here after your teacher approves them.", "submission"),
        (parent_id, "Deadline", "Aarav still has Linear equations practice due in 3 days.", "deadline"),
    ]
    for user_id, title, message, ntype in messages:
        notify(conn, user_id, title, message, ntype)

    conn.commit()
