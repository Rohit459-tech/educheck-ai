import json
import re
from difflib import SequenceMatcher
from pathlib import Path

from config import GEMINI_API_KEY, GEMINI_MODEL

IMAGE_SUFFIXES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".pdf": "application/pdf"}


class GeminiError(Exception):
    """A Gemini call failed in a way the teacher should see. Never includes the API key."""

    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message


def _tokens(text):
    return re.findall(r"[a-z0-9]+", (text or "").lower())


def _redact(text):
    cleaned = re.sub(r"AIza[0-9A-Za-z_\-]{10,}", "[key]", str(text or ""))
    return re.sub(r"key=[^&\s]+", "key=[redacted]", cleaned)


def demo_evaluate(student_answer, correct_answer, rubric, marks):
    """Local comparison used when Gemini is not configured. Always labelled demo."""
    student = (student_answer or "").strip()
    correct = (correct_answer or "").strip()
    rubric = (rubric or "").strip()
    marks = float(marks or 0)
    student_words = _tokens(student)
    correct_words = [word for word in _tokens(correct) if len(word) > 2] or _tokens(correct)
    word_set = set(student_words)

    if not student:
        return {
            "student_answer": "",
            "ai_suggested_marks": 0,
            "mistakes": "No answer text was available to compare.",
            "explanation": "Upload a clearer file or type the answer so a teacher can review the work.",
            "improvement": "Rewrite each question in full sentences and keep the question number beside the answer.",
            "feedback": "Demo evaluation only. No answer text was found, so no marks were suggested.",
            "mode": "demo",
            "mode_note": "Demo evaluation mode. This is a local keyword comparison, not a Gemini result.",
        }

    matched = [word for word in correct_words if word in word_set]
    coverage = len(matched) / len(correct_words) if correct_words else 0
    ratio = SequenceMatcher(None, " ".join(student_words), " ".join(_tokens(correct))).ratio()
    blend = (0.65 * coverage) + (0.35 * ratio)
    suggested = round(min(marks, blend * marks), 1)
    missing = [word for word in correct_words if word not in word_set][:8]

    if coverage >= 0.85 and ratio >= 0.55:
        mistakes = "The answer covers the main ideas in the teacher's model answer."
        explanation = "The steps and vocabulary line up with what the teacher expected. A teacher still confirms the final mark."
    else:
        missing_text = ", ".join(missing) if missing else "some expected steps"
        mistakes = f"Some expected ideas were thin or missing: {missing_text}."
        explanation = (
            "Read the model answer and say the same idea in your own words, one step at a time. "
            f"The teacher is looking for: {correct}"
        )

    return {
        "student_answer": student,
        "ai_suggested_marks": suggested,
        "mistakes": mistakes,
        "explanation": explanation,
        "improvement": f"Check your answer against this rubric: {rubric}",
        "feedback": "Suggested by demo mode from overlap with the teacher's model answer and rubric. A teacher must approve any mark.",
        "mode": "demo",
        "mode_note": "Demo evaluation mode. Google Gemini was not used for this suggestion.",
    }


_client_instance = None


def _client():
    global _client_instance
    if _client_instance is None:
        from google import genai

        _client_instance = genai.Client(api_key=GEMINI_API_KEY)
    return _client_instance


def _as_gemini_error(exc):
    from google.genai import errors

    if isinstance(exc, GeminiError):
        return exc

    message = _redact(getattr(exc, "message", None) or exc)
    code = getattr(exc, "code", None)
    status = str(getattr(exc, "status", "") or "").upper()

    if isinstance(exc, errors.ClientError):
        if code == 429 or "RESOURCE_EXHAUSTED" in status or "quota" in message.lower():
            return GeminiError(
                429,
                "Gemini quota is used up for now. Wait a little, then click Suggest marks again, or check the limits in Google AI Studio.",
            )
        if code in (400, 401, 403) and (
            code in (401, 403)
            or "API_KEY" in status
            or "API key" in message
            or "PERMISSION_DENIED" in status
        ):
            return GeminiError(
                401,
                "Gemini rejected the API key. Check GEMINI_API_KEY in backend/.env, then restart the Flask server.",
            )
        if code == 404 or "NOT_FOUND" in status or "model" in message.lower():
            return GeminiError(
                400,
                f"Gemini model '{GEMINI_MODEL}' is not available for this key. Set GEMINI_MODEL in backend/.env to a model your key can use, then restart Flask.",
            )
        return GeminiError(400, f"Gemini could not evaluate this submission. {_short(message)}")

    if isinstance(exc, errors.ServerError):
        return GeminiError(502, "Gemini is temporarily unavailable. Try Suggest marks again in a moment.")

    network_names = {"TimeoutException", "ConnectError", "ConnectTimeout", "ReadTimeout", "NetworkError", "RemoteProtocolError"}
    if isinstance(exc, (TimeoutError, OSError, ConnectionError)) or exc.__class__.__name__ in network_names:
        return GeminiError(503, "Could not reach Gemini. Check the internet connection and try again.")

    return GeminiError(502, f"Gemini did not return a usable evaluation. {_short(message)}")


def _short(message):
    text = " ".join(str(message).split())
    return text[:240]


def _generate(parts):
    from google.genai import types

    try:
        response = _client().models.generate_content(
            model=GEMINI_MODEL,
            contents=parts,
            config=types.GenerateContentConfig(
                temperature=0.2,
                response_mime_type="application/json",
            ),
        )
    except Exception as exc:
        raise _as_gemini_error(exc) from exc
    text = (getattr(response, "text", None) or "").strip()
    if not text:
        raise GeminiError(502, "Gemini returned an empty response. Try Suggest marks again.")
    return text


def _parse_object(raw):
    match = re.search(r"\{.*\}", raw, re.S)
    if not match:
        raise GeminiError(502, "Gemini did not return the expected JSON. Try Suggest marks again.")
    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError as exc:
        raise GeminiError(502, "Gemini returned text that was not valid JSON. Try Suggest marks again.") from exc


def _clamp_marks(value, marks):
    try:
        suggested = float(value)
    except (TypeError, ValueError):
        suggested = 0
    return round(max(0, min(float(marks), suggested)), 1)


def _result_from_item(item, marks, student_answer, image_used):
    source = "the uploaded file and the extracted text" if image_used else "the student's answer text"
    return {
        "student_answer": (str(item.get("student_answer") or "").strip() or student_answer or "").strip(),
        "ai_suggested_marks": _clamp_marks(item.get("suggested_marks", 0), marks),
        "mistakes": str(item.get("mistakes", "")).strip(),
        "explanation": str(item.get("explanation", "")).strip(),
        "improvement": str(item.get("improvement", "")).strip(),
        "feedback": str(item.get("feedback", "")).strip(),
        "mode": "gemini",
        "mode_note": f"Gemini suggestion from {GEMINI_MODEL}, using {source}, the teacher's model answer, and the marking rubric. A teacher still approves the mark.",
    }


def _question_block(questions, parts):
    lines = []
    for index, question in enumerate(questions, start=1):
        lines.append(
            "\n".join([
                f"Question {index} (id {question['id']}, max marks {question['marks']})",
                f"Prompt: {question['prompt']}",
                f"Model answer: {question['correct_answer']}",
                f"Marking rubric: {question['rubric']}",
                f"Extracted student text for this question: {parts.get(question['id'], '') or '(none)'}",
            ])
        )
    return "\n\n".join(lines)


def evaluate_homework(questions, student_text, file_path=None):
    """Suggest a mark for every question. Uses Gemini when a key is configured."""
    path = Path(file_path) if file_path else None
    image_used = bool(path and path.exists() and path.suffix.lower() in IMAGE_SUFFIXES)
    parts_by_question = split_answers(student_text, questions)

    if not GEMINI_API_KEY:
        return [demo_evaluate(parts_by_question.get(question["id"], ""), question["correct_answer"], question["rubric"], question["marks"]) for question in questions], False

    prompt = f"""You are assisting a school teacher. Compare the student's homework with each model answer and marking rubric.
If a homework file is attached, read the handwriting or printed answers in that file. Use the extracted text as a helper, and prefer the file when they disagree.
Return ONLY a JSON object with this shape:
{{"questions":[{{"question_number":1,"student_answer":"","suggested_marks":0,"mistakes":"","explanation":"","improvement":"","feedback":""}}]}}
Rules:
- One object for every question, in order, with question_number starting at 1.
- suggested_marks is a number from 0 up to that question's max marks. Follow the rubric.
- student_answer is the answer you are marking, copied from the file or extracted text.
- mistakes names what is wrong or missing. If the answer is correct, say so plainly.
- explanation is simple language a school student can understand.
- improvement is one next step.
- feedback is encouraging and specific.
- Never accuse the student of cheating.
Questions:
{_question_block(questions, parts_by_question)}
Full extracted text:
{student_text or "(no extracted text)"}
"""
    contents = []
    if image_used:
        from google.genai import types

        contents.append(types.Part.from_bytes(data=path.read_bytes(), mime_type=IMAGE_SUFFIXES[path.suffix.lower()]))
    contents.append(prompt)
    raw = _generate(contents)
    data = _parse_object(raw)
    items = data.get("questions") if isinstance(data, dict) else None
    if not isinstance(items, list):
        raise GeminiError(502, "Gemini did not return a mark for each question. Try Suggest marks again.")

    by_number = {}
    for item in items:
        if isinstance(item, dict):
            try:
                by_number[int(item.get("question_number"))] = item
            except (TypeError, ValueError):
                continue
    results = []
    for index, question in enumerate(questions, start=1):
        item = by_number.get(index) or (items[index - 1] if index - 1 < len(items) and isinstance(items[index - 1], dict) else {})
        results.append(_result_from_item(item, question["marks"], parts_by_question.get(question["id"], ""), image_used))
    return results, image_used


def evaluate_answer(student_answer, correct_answer, rubric, marks, fallback_to_demo=True):
    """Grade one answer. Practice tests fall back to demo mode if Gemini cannot be reached."""
    if not GEMINI_API_KEY:
        return demo_evaluate(student_answer, correct_answer, rubric, marks)
    prompt = f"""You are assisting a school teacher. Compare the student answer with the model answer.
Return ONLY a JSON object with keys:
suggested_marks (number, max {marks}),
student_answer (string),
mistakes (string),
explanation (string, simple language a school student can understand),
improvement (string),
feedback (string, encouraging and specific).
Never accuse the student of cheating.
Rubric: {rubric}
Model answer: {correct_answer}
Student answer: {student_answer}
"""
    try:
        raw = _generate([prompt])
        data = _parse_object(raw)
        result = _result_from_item(data, marks, student_answer, False)
        return result
    except GeminiError as exc:
        if not fallback_to_demo:
            raise
        result = demo_evaluate(student_answer, correct_answer, rubric, marks)
        result["mode_note"] = (
            "Demo evaluation mode. Gemini could not be used, so this suggestion is a local comparison, not a Gemini result. "
            f"{exc.message}"
        )
        return result


def split_answers(extracted_text, questions):
    """Best-effort split of a submission into one answer per question."""
    text = extracted_text or ""
    parts = {}
    for index, question in enumerate(questions, start=1):
        pattern = rf"(?:question\s*{index}|q\s*{index}|{index}\s*[\).\:])(.*?)(?=(?:question\s*{index + 1}|q\s*{index + 1}|{index + 1}\s*[\).\:])|$)"
        match = re.search(pattern, text, re.I | re.S)
        parts[question["id"]] = match.group(1).strip() if match else ""
    if any(parts.values()):
        return parts
    return {question["id"]: text.strip() for question in questions}


def generate_practice_with_gemini(concept, subject):
    if not GEMINI_API_KEY:
        return None
    prompt = f"""Create 3 short school practice questions about "{concept}" in {subject}.
Return ONLY JSON: {{"questions":[{{"prompt":"","answer":"","marks":5,"rubric":""}}]}}
Keep language simple. Marks must be 5 for each question.
"""
    try:
        raw = _generate([prompt])
        data = _parse_object(raw)
        questions = []
        for item in data.get("questions", [])[:3]:
            questions.append({
                "prompt": str(item.get("prompt", "")).strip(),
                "answer": str(item.get("answer", "")).strip(),
                "marks": 5,
                "rubric": str(item.get("rubric", "Award marks for a correct idea and a clear step.")).strip(),
            })
        questions = [item for item in questions if item["prompt"] and item["answer"]]
        if len(questions) < 3:
            return None
        return questions
    except GeminiError:
        return None


def ping_gemini():
    """One short request used to verify the key. Returns the model name."""
    if not GEMINI_API_KEY:
        raise GeminiError(400, "GEMINI_API_KEY is empty.")
    raw = _generate(['Return only this JSON object: {"ok": true}'])
    data = _parse_object(raw)
    if not data.get("ok"):
        raise GeminiError(502, "Gemini responded, but not with the expected confirmation.")
    return GEMINI_MODEL
