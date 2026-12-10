import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, PolarAngleAxis, PolarGrid, PolarRadiusAxis, Radar, RadarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api, fileUrl, formatDate, statusMeta } from "../api";
import { Alert, Badge, Button, Card, Empty, Field, Loading, PageHeader, Stat, inputClass } from "../components/ui";

const blankQuestion = () => ({ prompt: "", correct_answer: "", rubric: "", marks: 5, concept: "", prerequisites: "" });

export function TeacherHome() {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  useEffect(() => {
    api("/api/dashboard/teacher").then(setData).catch((err) => setError(err.message));
  }, []);
  if (error) return <Alert tone="error">{error}</Alert>;
  if (!data) return <Loading />;
  return (
    <div>
      <PageHeader kicker="Teacher" title="Class desk" subtitle="Suggestions wait here until you edit them and approve the mark." action={<Link to="/teacher/homework/new" className="rounded-xl bg-tide px-4 py-2.5 text-sm font-semibold text-white">New homework</Link>} />
      <div className="grid gap-4 md:grid-cols-4">
        <Stat label="Classes" value={data.stats.classes} />
        <Stat label="Waiting for review" value={data.stats.pending_reviews} />
        <Stat label="Similar wording" value={data.stats.flagged} hint="Flagged for your review" />
        <Stat label="Approved average" value={data.stats.average == null ? "—" : `${data.stats.average}%`} />
      </div>
      <div className="mt-6 grid gap-4 lg:grid-cols-[0.9fr_1.1fr]">
        <Card>
          <h2 className="font-display text-2xl">Approved averages</h2>
          <div className="mt-4 h-64">
            {data.bars.length ? (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.bars}>
                  <CartesianGrid stroke="#e4dccb" />
                  <XAxis dataKey="name" tick={{ fontSize: 11 }} interval={0} />
                  <YAxis domain={[0, 100]} />
                  <Tooltip />
                  <Bar dataKey="average" fill="#0f6e68" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            ) : <p className="text-sm text-ink/60">Averages appear after you approve a submission.</p>}
          </div>
        </Card>
        <Card>
          <h2 className="font-display text-2xl">Review queue</h2>
          <div className="mt-3 divide-y divide-line">
            {data.queue.map((item) => {
              const meta = statusMeta(item.status);
              return (
                <Link key={item.id} to={`/teacher/reviews/${item.id}`} className="flex items-center justify-between gap-3 py-3">
                  <div>
                    <p className="font-semibold">{item.student}</p>
                    <p className="text-sm text-ink/55">{item.homework} · {formatDate(item.submitted_at)}</p>
                  </div>
                  <Badge tone={meta.tone}>{meta.label}</Badge>
                </Link>
              );
            })}
            {!data.queue.length ? <p className="py-3 text-sm text-ink/60">Nothing is waiting.</p> : null}
          </div>
        </Card>
      </div>
    </div>
  );
}

export default function ClassesPage() {
  const [classes, setClasses] = useState(null);
  const [form, setForm] = useState({ name: "", subject: "", grade: "Grade 8" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  function load() {
    api("/api/classes").then((data) => setClasses(data.classes)).catch((err) => setError(err.message));
  }
  useEffect(load, []);

  async function create(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await api("/api/classes", { method: "POST", body: form });
      setForm({ name: "", subject: "", grade: "Grade 8" });
      load();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  if (!classes && !error) return <Loading />;
  return (
    <div>
      <PageHeader kicker="Classes" title="Your classes" subtitle="Create a class, then add students by the email they registered with." />
      {error ? <Alert tone="error">{error}</Alert> : null}
      <div className="grid gap-4 lg:grid-cols-[1fr_0.8fr]">
        <div className="space-y-3">
          {(classes || []).map((item) => (
            <Link key={item.id} to={`/teacher/classes/${item.id}`} className="block rounded-2xl border border-line bg-white p-5 shadow-card">
              <p className="text-xs font-semibold uppercase tracking-[0.14em] text-tide">{item.grade}</p>
              <h2 className="font-display text-2xl">{item.name}</h2>
              <p className="text-sm text-ink/60">{item.subject} · {item.student_count} students</p>
            </Link>
          ))}
          {classes && !classes.length ? <Empty title="No classes yet" body="Create the first class with the form." /> : null}
        </div>
        <Card>
          <h2 className="font-display text-2xl">New class</h2>
          <form onSubmit={create} className="mt-3">
            <Field label="Name"><input className={inputClass} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} required /></Field>
            <Field label="Subject"><input className={inputClass} value={form.subject} onChange={(e) => setForm({ ...form, subject: e.target.value })} required /></Field>
            <Field label="Grade"><input className={inputClass} value={form.grade} onChange={(e) => setForm({ ...form, grade: e.target.value })} required /></Field>
            <Button type="submit" disabled={busy}>Create class</Button>
          </form>
        </Card>
      </div>
    </div>
  );
}

export function ClassDetail() {
  const { id } = useParams();
  const [classroom, setClassroom] = useState(null);
  const [email, setEmail] = useState("");
  const [error, setError] = useState("");
  const [note, setNote] = useState("");

  function load() {
    api(`/api/classes/${id}`).then((data) => setClassroom(data.classroom)).catch((err) => setError(err.message));
  }
  useEffect(load, [id]);

  async function addStudent(event) {
    event.preventDefault();
    setError("");
    setNote("");
    try {
      const result = await api(`/api/classes/${id}/students`, { method: "POST", body: { email } });
      setNote(`${result.student.name} was added.`);
      setEmail("");
      load();
    } catch (err) {
      setError(err.message);
    }
  }

  if (error && !classroom) return <Alert tone="error">{error}</Alert>;
  if (!classroom) return <Loading />;
  return (
    <div>
      <PageHeader kicker={classroom.grade} title={classroom.name} subtitle={classroom.subject} action={<Link to={`/teacher/homework/new?class=${classroom.id}`} className="rounded-xl bg-tide px-4 py-2.5 text-sm font-semibold text-white">Assign homework</Link>} />
      {error ? <Alert tone="error">{error}</Alert> : null}
      {note ? <Alert>{note}</Alert> : null}
      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <h2 className="font-display text-2xl">Students</h2>
          <ul className="mt-3 divide-y divide-line text-sm">
            {classroom.students.map((student) => (
              <li key={student.id} className="flex justify-between py-2">
                <span>{student.name}</span>
                <span className="text-ink/50">{student.email}</span>
              </li>
            ))}
          </ul>
          <form onSubmit={addStudent} className="mt-4 flex gap-2">
            <input className={inputClass} type="email" placeholder="student@email.com" value={email} onChange={(e) => setEmail(e.target.value)} required />
            <Button type="submit">Add</Button>
          </form>
        </Card>
        <Card>
          <h2 className="font-display text-2xl">Homework</h2>
          <div className="mt-3 space-y-2">
            {classroom.homework.map((item) => (
              <Link key={item.id} to={`/teacher/homework/${item.id}`} className="block rounded-xl bg-paper px-3 py-3">
                <p className="font-semibold">{item.title}</p>
                <p className="text-sm text-ink/55">Due {formatDate(item.due_date)} · {item.total_marks} marks</p>
              </Link>
            ))}
            {!classroom.homework.length ? <p className="text-sm text-ink/60">No homework in this class yet.</p> : null}
          </div>
        </Card>
      </div>
    </div>
  );
}

export function HomeworkForm() {
  const navigate = useNavigate();
  const classFromQuery = new URLSearchParams(window.location.search).get("class") || "";
  const [classes, setClasses] = useState([]);
  const [form, setForm] = useState({ class_id: classFromQuery, title: "", description: "", subject: "", due_date: "" });
  const [questions, setQuestions] = useState([blankQuestion()]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api("/api/classes").then((data) => {
      setClasses(data.classes);
      if (!classFromQuery && data.classes[0]) {
        setForm((current) => ({ ...current, class_id: String(data.classes[0].id), subject: data.classes[0].subject }));
      }
    }).catch((err) => setError(err.message));
  }, [classFromQuery]);

  function updateQuestion(index, key, value) {
    setQuestions((current) => current.map((item, itemIndex) => itemIndex === index ? { ...item, [key]: value } : item));
  }

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const payload = {
        ...form,
        class_id: Number(form.class_id),
        questions: questions.map((item) => ({ ...item, marks: Number(item.marks) })),
      };
      const result = await api("/api/homework", { method: "POST", body: payload });
      navigate(`/teacher/homework/${result.id}`);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <PageHeader kicker="Homework" title="New assignment" subtitle="Write the model answer and the rubric. Those two fields drive the suggestion." />
      {error ? <Alert tone="error">{error}</Alert> : null}
      {!classes.length ? <Alert tone="warn">Create a class before assigning homework.</Alert> : null}
      <form onSubmit={submit} className="space-y-4">
        <Card>
          <div className="grid gap-4 md:grid-cols-2">
            <Field label="Class">
              <select className={inputClass} value={form.class_id} onChange={(e) => {
                const classroom = classes.find((item) => String(item.id) === e.target.value);
                setForm({ ...form, class_id: e.target.value, subject: classroom ? classroom.subject : form.subject });
              }}>
                {classes.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
              </select>
            </Field>
            <Field label="Due date"><input className={inputClass} type="date" value={form.due_date} onChange={(e) => setForm({ ...form, due_date: e.target.value })} required /></Field>
          </div>
          <Field label="Title"><input className={inputClass} value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} required /></Field>
          <Field label="Subject"><input className={inputClass} value={form.subject} onChange={(e) => setForm({ ...form, subject: e.target.value })} required /></Field>
          <Field label="Instructions"><textarea className={inputClass} rows={3} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} /></Field>
        </Card>
        {questions.map((question, index) => (
          <Card key={index}>
            <div className="mb-2 flex items-center justify-between">
              <h2 className="font-display text-2xl">Question {index + 1}</h2>
              {questions.length > 1 ? <button type="button" className="text-sm text-rose-700" onClick={() => setQuestions(questions.filter((_, itemIndex) => itemIndex !== index))}>Remove</button> : null}
            </div>
            <Field label="Prompt"><textarea className={inputClass} rows={2} value={question.prompt} onChange={(e) => updateQuestion(index, "prompt", e.target.value)} required /></Field>
            <Field label="Correct answer"><textarea className={inputClass} rows={2} value={question.correct_answer} onChange={(e) => updateQuestion(index, "correct_answer", e.target.value)} required /></Field>
            <Field label="Marking rubric"><textarea className={inputClass} rows={2} value={question.rubric} onChange={(e) => updateQuestion(index, "rubric", e.target.value)} required /></Field>
            <div className="grid gap-4 md:grid-cols-3">
              <Field label="Marks"><input className={inputClass} type="number" min="1" value={question.marks} onChange={(e) => updateQuestion(index, "marks", e.target.value)} required /></Field>
              <Field label="Concept"><input className={inputClass} value={question.concept} onChange={(e) => updateQuestion(index, "concept", e.target.value)} required /></Field>
              <Field label="Prerequisites" hint="Comma separated"><input className={inputClass} value={question.prerequisites} onChange={(e) => updateQuestion(index, "prerequisites", e.target.value)} /></Field>
            </div>
          </Card>
        ))}
        <div className="flex gap-2">
          <Button type="button" kind="secondary" onClick={() => setQuestions([...questions, blankQuestion()])}>Add question</Button>
          <Button type="submit" disabled={busy}>{busy ? "Saving…" : "Publish homework"}</Button>
        </div>
      </form>
    </div>
  );
}

export function HomeworkView() {
  const { id } = useParams();
  const [homework, setHomework] = useState(null);
  const [error, setError] = useState("");
  useEffect(() => {
    api(`/api/homework/${id}`).then((data) => setHomework(data.homework)).catch((err) => setError(err.message));
  }, [id]);
  if (error) return <Alert tone="error">{error}</Alert>;
  if (!homework) return <Loading />;
  return (
    <div>
      <PageHeader kicker={homework.class_name} title={homework.title} subtitle={`Due ${formatDate(homework.due_date)} · ${homework.total_marks} marks`} action={<Link className="rounded-xl bg-pine px-4 py-2.5 text-sm font-semibold text-white" to="/teacher/reviews">Review submissions</Link>} />
      {homework.description ? <p className="mb-4 text-sm leading-6">{homework.description}</p> : null}
      <div className="space-y-3">
        {homework.questions.map((question, index) => (
          <Card key={question.id}>
            <p className="font-semibold">Q{index + 1}. {question.prompt}</p>
            <p className="mt-2 text-sm"><span className="font-semibold">Model answer. </span>{question.correct_answer}</p>
            <p className="text-sm"><span className="font-semibold">Rubric. </span>{question.rubric}</p>
            <p className="text-xs text-ink/50">{question.marks} marks · {question.concept}{question.prerequisites ? ` · builds on ${question.prerequisites}` : ""}</p>
          </Card>
        ))}
      </div>
    </div>
  );
}

export function ReviewQueue() {
  const [rows, setRows] = useState(null);
  const [error, setError] = useState("");
  useEffect(() => {
    api("/api/submissions").then((data) => setRows(data.submissions)).catch((err) => setError(err.message));
  }, []);
  if (error) return <Alert tone="error">{error}</Alert>;
  if (!rows) return <Loading />;
  return (
    <div>
      <PageHeader kicker="Reviews" title="Uploaded work" subtitle="Open a submission to read the file, run a suggestion, and approve the mark." />
      <div className="overflow-x-auto rounded-2xl border border-line bg-white">
        <table className="min-w-full text-left text-sm">
          <thead className="bg-paper text-xs uppercase tracking-wide text-ink/50">
            <tr>
              <th className="px-4 py-3">Student</th>
              <th className="px-4 py-3">Homework</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3">Similarity</th>
              <th className="px-4 py-3">Sent</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((item) => {
              const meta = statusMeta(item.status);
              return (
                <tr key={item.id} className="border-t border-line">
                  <td className="px-4 py-3 font-semibold"><Link className="text-tide" to={`/teacher/reviews/${item.id}`}>{item.student_name}</Link></td>
                  <td className="px-4 py-3">{item.homework_title}</td>
                  <td className="px-4 py-3"><Badge tone={meta.tone}>{meta.label}</Badge></td>
                  <td className="px-4 py-3">{item.flagged ? <Badge tone="warn">Review wording</Badge> : "—"}</td>
                  <td className="px-4 py-3">{formatDate(item.submitted_at)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
        {!rows.length ? <p className="p-4 text-sm text-ink/60">No uploads yet.</p> : null}
      </div>
    </div>
  );
}

export function EvaluationPage() {
  const { id } = useParams();
  const [data, setData] = useState(null);
  const [drafts, setDrafts] = useState({});
  const [text, setText] = useState("");
  const [error, setError] = useState("");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);

  function load() {
    api(`/api/submissions/${id}`).then((payload) => {
      setData(payload);
      setText(payload.submission.extracted_text || "");
      const next = {};
      payload.evaluations.forEach((item) => {
        next[item.id] = {
          teacher_marks: item.teacher_marks ?? item.ai_suggested_marks ?? "",
          feedback: item.feedback || "",
          mistakes: item.mistakes || "",
          explanation: item.explanation || "",
          improvement: item.improvement || "",
        };
      });
      setDrafts(next);
    }).catch((err) => setError(err.message));
  }
  useEffect(load, [id]);

  function setDraft(evaluationId, key, value) {
    setDrafts((current) => ({ ...current, [evaluationId]: { ...current[evaluationId], [key]: value } }));
  }

  async function suggest() {
    setBusy(true);
    setError("");
    try {
      const result = await api(`/api/submissions/${id}/evaluate`, { method: "POST" });
      setNote(result.message || (result.mode === "gemini" ? "Gemini suggestions are ready for you to edit." : "Demo suggestions are ready. They are local comparisons, not Gemini results."));
      load();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function saveText() {
    setBusy(true);
    setError("");
    try {
      await api(`/api/submissions/${id}/text`, { method: "PUT", body: { extracted_text: text } });
      setNote("Answer text saved.");
      load();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function approve() {
    setBusy(true);
    setError("");
    try {
      const evaluations = Object.entries(drafts).map(([evaluationId, draft]) => ({ id: Number(evaluationId), ...draft, teacher_marks: Number(draft.teacher_marks) }));
      const result = await api(`/api/submissions/${id}/approve`, { method: "POST", body: { evaluations } });
      setNote(`Approved at ${result.awarded}/${result.total}. The student and linked parents can see this mark.`);
      load();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  if (error && !data) return <Alert tone="error">{error}</Alert>;
  if (!data) return <Loading />;
  const byQuestion = Object.fromEntries(data.evaluations.map((item) => [item.question_id, item]));
  const image = data.submission.file_path && /\.(png|jpe?g)$/i.test(data.submission.file_path);

  return (
    <div>
      <PageHeader kicker="Evaluation" title={`${data.student.name} · ${data.homework.title}`} subtitle={data.homework.class_name} />
      {error ? <Alert tone="error">{error}</Alert> : null}
      {note ? <Alert>{note}</Alert> : null}
      <Alert tone="warn">Similar wording is a prompt to look again. It is not an accusation of cheating, and nothing is decided automatically.</Alert>
      <div className="grid gap-4 lg:grid-cols-[0.85fr_1.15fr]">
        <div className="space-y-4">
          <Card>
            <h2 className="font-display text-2xl">File and text</h2>
            {data.submission.ocr_note ? <p className="mt-2 text-sm text-ink/60">{data.submission.ocr_note}</p> : null}
            {image ? <img src={fileUrl(data.submission.file_path)} alt="Student upload" className="mt-3 max-h-72 rounded-xl border border-line" /> : null}
            {data.submission.file_path && data.submission.file_path.endsWith(".pdf") ? <a className="mt-3 inline-block text-sm font-semibold text-tide" href={fileUrl(data.submission.file_path)}>Open PDF</a> : null}
            <textarea className={`${inputClass} mt-3`} rows={8} value={text} onChange={(e) => setText(e.target.value)} />
            <Button className="mt-3" kind="secondary" type="button" disabled={busy || data.submission.status === "approved"} onClick={saveText}>Save answer text</Button>
          </Card>
          <Card>
            <h2 className="font-display text-2xl">Wording check</h2>
            <div className="mt-3 space-y-3">
              {data.similarity.map((item) => (
                <div key={item.id} className="rounded-xl bg-paper p-3 text-sm">
                  <p className="font-semibold">{item.similarity_percent}% overlap with {item.other_student}</p>
                  {item.flagged ? <p className="text-amber-800">Recommended for review.</p> : <p className="text-ink/55">Below the review threshold.</p>}
                  {item.matching_excerpt ? <p className="mt-1 italic">“{item.matching_excerpt}”</p> : null}
                </div>
              ))}
              {!data.similarity.length ? <p className="text-sm text-ink/60">No other submission to compare yet.</p> : null}
            </div>
          </Card>
        </div>
        <div className="space-y-4">
          <div className="flex flex-wrap gap-2">
            <Button type="button" disabled={busy || data.submission.status === "approved"} onClick={suggest}>
              {busy ? "Working…" : "Suggest marks"}
            </Button>
            <Button type="button" kind="gold" disabled={busy || !data.evaluations.length || data.submission.status === "approved"} onClick={approve}>
              Approve and release
            </Button>
          </div>
          {data.questions.map((question, index) => {
            const evaluation = byQuestion[question.id];
            const draft = evaluation ? drafts[evaluation.id] : null;
            return (
              <Card key={question.id}>
                <p className="font-semibold">Q{index + 1}. {question.prompt}</p>
                <p className="mt-2 text-sm"><span className="font-semibold">Model answer. </span>{question.correct_answer}</p>
                <p className="text-sm"><span className="font-semibold">Rubric. </span>{question.rubric}</p>
                {evaluation ? (
                  <div className="mt-3">
                    <Badge tone={evaluation.mode === "gemini" ? "ok" : "wait"}>{evaluation.mode === "gemini" ? "Gemini suggestion" : "Demo suggestion"}</Badge>
                    <p className="mt-2 text-sm leading-6">{evaluation.mode_note}</p>
                    <p className="mt-2 text-sm">Suggested mark: {evaluation.ai_suggested_marks}/{question.marks}</p>
                    <p className="mt-2 text-sm text-ink/70">Student answer used: {evaluation.student_answer || "—"}</p>
                    <div className="mt-3 grid gap-3 md:grid-cols-2">
                      <Field label={`Your mark (max ${question.marks})`}>
                        <input className={inputClass} type="number" step="0.5" value={draft.teacher_marks} onChange={(e) => setDraft(evaluation.id, "teacher_marks", e.target.value)} />
                      </Field>
                      <Field label="Feedback"><input className={inputClass} value={draft.feedback} onChange={(e) => setDraft(evaluation.id, "feedback", e.target.value)} /></Field>
                    </div>
                    <Field label="Mistakes"><textarea className={inputClass} rows={2} value={draft.mistakes} onChange={(e) => setDraft(evaluation.id, "mistakes", e.target.value)} /></Field>
                    <Field label="Explanation in simple language"><textarea className={inputClass} rows={2} value={draft.explanation} onChange={(e) => setDraft(evaluation.id, "explanation", e.target.value)} /></Field>
                    <Field label="Improvement"><textarea className={inputClass} rows={2} value={draft.improvement} onChange={(e) => setDraft(evaluation.id, "improvement", e.target.value)} /></Field>
                  </div>
                ) : <p className="mt-3 text-sm text-ink/55">No suggestion yet.</p>}
              </Card>
            );
          })}
        </div>
      </div>
    </div>
  );
}

export function PerformancePage() {
  const [data, setData] = useState(null);
  const [classId, setClassId] = useState("");
  const [error, setError] = useState("");

  function load(id) {
    const query = id ? `?class_id=${id}` : "";
    api(`/api/performance${query}`).then((payload) => {
      setData(payload);
      setClassId(String(payload.class_id || ""));
    }).catch((err) => setError(err.message));
  }
  useEffect(() => { load(""); }, []);
  if (error) return <Alert tone="error">{error}</Alert>;
  if (!data) return <Loading />;
  const chart = data.students.filter((student) => student.average != null).map((student) => ({ name: student.name.split(" ")[0], average: student.average }));
  return (
    <div>
      <PageHeader kicker="Reports" title="Class performance" subtitle="Cells show teacher-approved percentages only." action={
        <select className={inputClass} value={classId} onChange={(e) => load(e.target.value)}>
          {data.classes.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
        </select>
      } />
      <Card>
        <div className="h-64">
          {chart.length ? (
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chart}>
                <CartesianGrid stroke="#e4dccb" />
                <XAxis dataKey="name" />
                <YAxis domain={[0, 100]} />
                <Tooltip />
                <Bar dataKey="average" fill="#b7791f" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          ) : <p className="text-sm text-ink/60">No approved marks in this class yet.</p>}
        </div>
      </Card>
      <div className="mt-4 overflow-x-auto rounded-2xl border border-line bg-white">
        <table className="min-w-full text-left text-sm">
          <thead className="bg-paper text-xs uppercase tracking-wide text-ink/50">
            <tr>
              <th className="px-4 py-3">Student</th>
              {data.homework.map((item) => <th key={item.id} className="px-4 py-3">{item.title}</th>)}
              <th className="px-4 py-3">Average</th>
            </tr>
          </thead>
          <tbody>
            {data.students.map((student) => (
              <tr key={student.id} className="border-t border-line">
                <td className="px-4 py-3 font-semibold">
                  <Link className="text-tide" to={`/teacher/map?student=${student.id}`}>{student.name}</Link>
                  <Link className="mt-1 block text-xs text-ink/50" to={`/teacher/report?student=${student.id}`}>Marksheet</Link>
                </td>
                {student.cells.map((cell) => (
                  <td key={cell.homework_id} className="px-4 py-3">
                    {cell.submission_id ? <Link to={`/teacher/reviews/${cell.submission_id}`}>{cell.percent == null ? statusMeta(cell.status).label : `${cell.percent}%`}</Link> : "Not submitted"}
                  </td>
                ))}
                <td className="px-4 py-3">{student.average == null ? "—" : `${student.average}%`}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function ConfusionPage() {
  const [data, setData] = useState(null);
  const [classId, setClassId] = useState("");
  const [error, setError] = useState("");
  function load(id) {
    api(`/api/confusion${id ? `?class_id=${id}` : ""}`).then((payload) => {
      setData(payload);
      setClassId(String(payload.class_id || ""));
    }).catch((err) => setError(err.message));
  }
  useEffect(() => { load(""); }, []);
  if (error) return <Alert tone="error">{error}</Alert>;
  if (!data) return <Loading />;
  return (
    <div>
      <PageHeader kicker="Class confusion radar" title="Where the class stumbles" subtitle="A topic counts when a teacher-approved mark is under 70% of the question." action={
        <select className={inputClass} value={classId} onChange={(e) => load(e.target.value)}>
          {data.classes.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
        </select>
      } />
      <Card>
        <div className="h-80">
          {data.topics.length ? (
            <ResponsiveContainer width="100%" height="100%">
              <RadarChart data={data.topics}>
                <PolarGrid />
                <PolarAngleAxis dataKey="concept" tick={{ fontSize: 12 }} />
                <PolarRadiusAxis domain={[0, 100]} />
                <Radar dataKey="rate" stroke="#0f6e68" fill="#0f6e68" fillOpacity={0.45} />
                <Tooltip />
              </RadarChart>
            </ResponsiveContainer>
          ) : <p className="text-sm text-ink/60">Approve a few submissions to fill the radar.</p>}
        </div>
      </Card>
      <div className="mt-4 space-y-3">
        {data.topics.map((topic) => (
          <Card key={topic.concept}>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="font-display text-2xl">{topic.concept}</h2>
              <Badge tone={topic.rate >= 40 ? "warn" : "ok"}>{topic.rate}% of answers lost marks</Badge>
            </div>
            <p className="mt-1 text-sm text-ink/60">{topic.mistakes} of {topic.attempts} approved answers were under 70%.</p>
            {topic.sample ? <p className="mt-2 text-sm">{topic.sample}</p> : null}
          </Card>
        ))}
      </div>
    </div>
  );
}
