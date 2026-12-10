import { useEffect, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api, fileUrl, formatDate, statusMeta } from "../api";
import { Alert, Badge, Button, Card, Empty, Field, Loading, PageHeader, Stat, inputClass } from "../components/ui";

const COLORS = ["#0f6e68", "#b7791f", "#c45c26", "#3d5a80"];

export function StudentHome() {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api("/api/dashboard/student").then(setData).catch((err) => setError(err.message));
  }, []);

  if (error) return <Alert tone="error">{error}</Alert>;
  if (!data) return <Loading />;
  const average = data.stats.average == null ? "—" : `${data.stats.average}%`;

  return (
    <div>
      <PageHeader kicker="Student" title="Your desk" subtitle="Assigned work, teacher-approved feedback, and the concepts worth another try." />
      <div className="grid gap-4 md:grid-cols-4">
        <Stat label="Not submitted" value={data.stats.pending} hint="Homework still on your list" />
        <Stat label="Approved average" value={average} hint="Only marks a teacher released" />
        <Stat label="Practice attempts" value={data.stats.practice} />
        <Stat label="Unread notes" value={data.stats.unread} />
      </div>
      <div className="mt-6 grid gap-4 lg:grid-cols-[1.3fr_0.7fr]">
        <Card>
          <h2 className="font-display text-2xl">Progress</h2>
          <div className="mt-4 h-64">
            {data.chart.length ? (
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={data.chart}>
                  <CartesianGrid stroke="#e4dccb" />
                  <XAxis dataKey="date" tick={{ fontSize: 12 }} />
                  <YAxis domain={[0, 100]} tick={{ fontSize: 12 }} />
                  <Tooltip />
                  <Legend />
                  {data.subjects.map((subject, index) => (
                    <Line key={subject} type="monotone" dataKey={subject} stroke={COLORS[index % COLORS.length]} strokeWidth={2} connectNulls dot={false} />
                  ))}
                </LineChart>
              </ResponsiveContainer>
            ) : <p className="text-sm text-ink/60">Progress appears after approved work or a practice test.</p>}
          </div>
        </Card>
        <Card>
          <h2 className="font-display text-2xl">Needs another look</h2>
          <div className="mt-3 space-y-3">
            {data.weak.length ? data.weak.map((item) => (
              <div key={item.concept} className="flex items-center justify-between text-sm">
                <div>
                  <p className="font-semibold">{item.concept}</p>
                  <p className="text-ink/55">{item.subject}</p>
                </div>
                <Link className="font-semibold text-tide" to={`/student/practice?concept=${encodeURIComponent(item.concept)}`}>{item.score}%</Link>
              </div>
            )) : <p className="text-sm text-ink/60">No concept is under 70% right now.</p>}
          </div>
        </Card>
      </div>
      <div className="mt-6 grid gap-4 lg:grid-cols-2">
        <Card>
          <h2 className="font-display text-2xl">Coming up</h2>
          <div className="mt-3 divide-y divide-line">
            {data.upcoming.map((item) => {
              const meta = statusMeta(item.submission_status);
              return (
                <Link key={item.id} to={`/student/homework/${item.id}`} className="flex items-center justify-between gap-3 py-3">
                  <div>
                    <p className="font-semibold">{item.title}</p>
                    <p className="text-sm text-ink/55">{item.subject} · due {formatDate(item.due_date)}</p>
                  </div>
                  <Badge tone={meta.tone}>{meta.label}</Badge>
                </Link>
              );
            })}
            {!data.upcoming.length ? <p className="py-3 text-sm text-ink/60">Nothing due on the calendar.</p> : null}
          </div>
        </Card>
        <Card>
          <h2 className="font-display text-2xl">Latest approved feedback</h2>
          <div className="mt-3 space-y-3">
            {data.feedback.map((item, index) => (
              <div key={index} className="rounded-xl bg-paper px-3 py-3 text-sm">
                <p className="font-semibold">{item.homework} · {item.concept}</p>
                <p className="text-ink/60">{item.teacher_marks}/{item.marks}</p>
                <p className="mt-1">{item.feedback}</p>
              </div>
            ))}
            {!data.feedback.length ? <p className="text-sm text-ink/60">Approved comments will show up here.</p> : null}
          </div>
        </Card>
      </div>
    </div>
  );
}

export default function HomeworkList() {
  const [rows, setRows] = useState(null);
  const [error, setError] = useState("");
  useEffect(() => {
    api("/api/homework").then((data) => setRows(data.homework)).catch((err) => setError(err.message));
  }, []);
  if (error) return <Alert tone="error">{error}</Alert>;
  if (!rows) return <Loading />;
  return (
    <div>
      <PageHeader kicker="Homework" title="Assigned work" subtitle="Use Upload homework on an assignment to send a photo, a PDF, or typed answers." />
      <div className="grid gap-4">
        {rows.map((item) => {
          const meta = statusMeta(item.submission_status);
          const approved = item.submission_status === "approved";
          return (
            <article key={item.id} className="rounded-2xl border border-line bg-white p-5 shadow-card">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <p className="text-xs font-semibold uppercase tracking-[0.14em] text-tide">{item.subject}</p>
                  <h2 className="font-display text-2xl">{item.title}</h2>
                  <p className="mt-1 text-sm text-ink/60">{item.class_name} · due {formatDate(item.due_date)} · {item.total_marks} marks</p>
                </div>
                <div className="text-right">
                  <Badge tone={meta.tone}>{meta.label}</Badge>
                  {item.percent != null ? <p className="mt-2 font-display text-2xl">{item.awarded}/{item.total_marks}</p> : null}
                </div>
              </div>
              <div className="mt-4 flex flex-wrap gap-2">
                <Link to={`/student/homework/${item.id}#upload`} className="inline-flex items-center justify-center rounded-xl bg-tide px-4 py-2.5 text-sm font-semibold text-white hover:bg-[#0c5b56]">Upload homework</Link>
                {approved ? (
                  <Link to={item.submission_id ? `/student/submissions/${item.submission_id}` : `/student/homework/${item.id}`} className="inline-flex items-center justify-center rounded-xl bg-pine px-4 py-2.5 text-sm font-semibold text-white">View marks</Link>
                ) : null}
                <Link to={`/student/homework/${item.id}`} className="inline-flex items-center justify-center rounded-xl border border-line bg-white px-4 py-2.5 text-sm font-semibold text-ink hover:bg-foam">Open assignment</Link>
              </div>
            </article>
          );
        })}
        {!rows.length ? <Empty title="No homework yet" body="When a teacher adds you to a class, assignments appear here." /> : null}
      </div>
    </div>
  );
}

export function HomeworkWork() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [homework, setHomework] = useState(null);
  const [file, setFile] = useState(null);
  const [answer, setAnswer] = useState("");
  const [error, setError] = useState("");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);

  function load() {
    api(`/api/homework/${id}`).then((data) => setHomework(data.homework)).catch((err) => setError(err.message));
  }
  useEffect(load, [id]);
  useEffect(() => {
    if (!homework || window.location.hash !== "#upload") return;
    document.getElementById("upload")?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, [homework]);

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setNote("");
    try {
      const form = new FormData();
      form.append("homework_id", id);
      form.append("answer_text", answer);
      if (file) form.append("file", file);
      const result = await api("/api/submissions", { method: "POST", form });
      setNote(result.ocr_note || "Submission saved.");
      navigate(`/student/submissions/${result.id}`);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  if (error && !homework) return <Alert tone="error">{error}</Alert>;
  if (!homework) return <Loading />;
  const submission = homework.my_submission;
  const locked = submission && submission.status === "approved";

  return (
    <div>
      <PageHeader
        kicker={homework.subject}
        title={homework.title}
        subtitle={`${homework.class_name} · due ${formatDate(homework.due_date)} · ${homework.total_marks} marks`}
        action={submission ? <Link to={`/student/submissions/${submission.id}`} className="rounded-xl bg-pine px-4 py-2.5 text-sm font-semibold text-white">View submission</Link> : null}
      />
      {homework.description ? <p className="mb-4 text-sm leading-6 text-ink/75">{homework.description}</p> : null}
      <div className="grid gap-4 lg:grid-cols-[1fr_0.9fr]">
        <Card>
          <h2 className="font-display text-2xl">Questions</h2>
          <ol className="mt-3 space-y-4">
            {homework.questions.map((question, index) => (
              <li key={question.id}>
                <p className="text-sm font-semibold">Q{index + 1}. {question.prompt}</p>
                <p className="text-xs text-ink/50">{question.marks} marks · {question.concept}</p>
                {question.correct_answer ? <p className="mt-1 text-sm text-ink/70">Model answer: {question.correct_answer}</p> : null}
              </li>
            ))}
          </ol>
          {!homework.answers_revealed ? <p className="mt-4 text-xs text-ink/50">Model answers appear after your teacher approves the work.</p> : null}
        </Card>
        <Card className="border-tide/40 ring-1 ring-tide/20">
          <h2 id="upload" className="font-display text-2xl scroll-mt-6">{locked ? "Submission locked" : "Upload your work"}</h2>
          {locked ? <p className="mt-2 text-sm text-ink/70">This piece is approved, so the file stays as it was marked.</p> : (
            <form onSubmit={submit} className="mt-3">
              {error ? <Alert tone="error">{error}</Alert> : null}
              {note ? <Alert>{note}</Alert> : null}
              <Field label="Photo or PDF" hint="PNG, JPG, or PDF. 8 MB maximum. Image text needs Tesseract; you can also type below.">
                <label className="inline-flex cursor-pointer items-center justify-center rounded-xl bg-pine px-4 py-2.5 text-sm font-semibold text-white hover:bg-[#1b333c]">
                  {file ? "Change file" : "Choose file to upload"}
                  <input className="sr-only" type="file" accept=".png,.jpg,.jpeg,.pdf,image/png,image/jpeg,application/pdf" onChange={(e) => setFile(e.target.files[0] || null)} />
                </label>
                <span className="mt-2 block text-sm text-ink/70">{file ? file.name : "No file chosen yet."}</span>
              </Field>
              <Field label="Typed answer" hint="Use Q1, Q2, and so on. This text is used if the file has no readable text.">
                <textarea className={inputClass} rows={7} value={answer} onChange={(e) => setAnswer(e.target.value)} placeholder={"Q1. ...\nQ2. ..."} />
              </Field>
              <Button type="submit" disabled={busy} className="w-full py-3 text-base">{busy ? "Uploading…" : submission ? "Replace submission" : "Submit homework"}</Button>
            </form>
          )}
        </Card>
      </div>
    </div>
  );
}

export function StudentSubmission() {
  const { id } = useParams();
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  useEffect(() => {
    api(`/api/submissions/${id}`).then(setData).catch((err) => setError(err.message));
  }, [id]);
  if (error) return <Alert tone="error">{error}</Alert>;
  if (!data) return <Loading />;
  const meta = statusMeta(data.submission.status);
  const byQuestion = Object.fromEntries(data.evaluations.map((item) => [item.question_id, item]));
  return (
    <div>
      <PageHeader
        kicker="Submission"
        title={data.homework.title}
        subtitle={`Sent ${formatDate(data.submission.submitted_at)}`}
        action={<Badge tone={meta.tone}>{meta.label}</Badge>}
      />
      {data.submission.status !== "approved" ? (
        <Alert tone="warn">Your teacher has not approved marks yet. Suggested scores stay on the teacher side until then.</Alert>
      ) : (
        <Alert>Approved score: {data.awarded}/{data.homework.total_marks}. The notes below are the ones your teacher released.</Alert>
      )}
      {data.submission.ocr_note ? <p className="mb-4 text-sm text-ink/60">{data.submission.ocr_note}</p> : null}
      {data.submission.file_path && (data.submission.file_path.endsWith(".png") || data.submission.file_path.endsWith(".jpg") || data.submission.file_path.endsWith(".jpeg")) ? (
        <img src={fileUrl(data.submission.file_path)} alt="Uploaded homework" className="mb-4 max-h-80 rounded-2xl border border-line" />
      ) : null}
      {data.submission.file_path && data.submission.file_path.endsWith(".pdf") ? (
        <a className="mb-4 inline-block text-sm font-semibold text-tide" href={fileUrl(data.submission.file_path)}>Open the PDF</a>
      ) : null}
      <div className="space-y-4">
        {data.questions.map((question, index) => {
          const evaluation = byQuestion[question.id];
          return (
            <Card key={question.id}>
              <p className="text-sm font-semibold">Q{index + 1}. {question.prompt}</p>
              <p className="text-xs text-ink/50">{question.concept} · {question.marks} marks</p>
              {evaluation && evaluation.approved ? (
                <div className="mt-3 space-y-2 text-sm leading-6">
                  <p className="font-display text-2xl">{evaluation.teacher_marks}/{question.marks}</p>
                  <p><span className="font-semibold">Feedback. </span>{evaluation.feedback}</p>
                  <p><span className="font-semibold">Mistake. </span>{evaluation.mistakes}</p>
                  <p><span className="font-semibold">Why. </span>{evaluation.explanation}</p>
                  <p><span className="font-semibold">Next step. </span>{evaluation.improvement}</p>
                  {question.correct_answer ? <p><span className="font-semibold">Model answer. </span>{question.correct_answer}</p> : null}
                </div>
              ) : <p className="mt-3 text-sm text-ink/55">Waiting for teacher approval.</p>}
            </Card>
          );
        })}
      </div>
    </div>
  );
}

export function ProgressPage() {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  useEffect(() => {
    api("/api/dashboard/student").then(setData).catch((err) => setError(err.message));
  }, []);
  if (error) return <Alert tone="error">{error}</Alert>;
  if (!data) return <Loading />;
  return (
    <div>
      <PageHeader kicker="Progress" title="How the work is moving" subtitle="Each point is an approved homework concept or a practice attempt." />
      <Card>
        <div className="h-80">
          {data.chart.length ? (
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={data.chart}>
                <CartesianGrid stroke="#e4dccb" />
                <XAxis dataKey="date" />
                <YAxis domain={[0, 100]} />
                <Tooltip />
                <Legend />
                {data.subjects.map((subject, index) => (
                  <Line key={subject} type="monotone" dataKey={subject} stroke={COLORS[index % COLORS.length]} strokeWidth={2} connectNulls />
                ))}
              </LineChart>
            </ResponsiveContainer>
          ) : <p className="text-sm text-ink/60">No progress points yet.</p>}
        </div>
      </Card>
      <div className="mt-4 grid gap-3 md:grid-cols-2">
        {data.weak.map((item) => (
          <Card key={item.concept}>
            <p className="text-xs uppercase tracking-[0.14em] text-ink/45">{item.subject}</p>
            <h2 className="font-display text-2xl">{item.concept}</h2>
            <p className="text-sm">Latest score {item.score}%</p>
            <Link className="mt-3 inline-block text-sm font-semibold text-tide" to={`/student/practice?concept=${encodeURIComponent(item.concept)}`}>Practise this</Link>
          </Card>
        ))}
      </div>
    </div>
  );
}

export function PracticePage() {
  const [params] = useSearchParams();
  const [concepts, setConcepts] = useState([]);
  const [concept, setConcept] = useState(params.get("concept") || "");
  const [test, setTest] = useState(null);
  const [answers, setAnswers] = useState([]);
  const [result, setResult] = useState(null);
  const [history, setHistory] = useState([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  function loadHistory() {
    api("/api/practice").then((data) => setHistory(data.tests)).catch((err) => setError(err.message));
  }
  useEffect(() => {
    api("/api/concepts").then((data) => {
      setConcepts(data.concepts);
      if (!concept && data.concepts[0]) setConcept(data.concepts[0].name);
    }).catch((err) => setError(err.message));
    loadHistory();
  }, []);

  async function generate(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setResult(null);
    try {
      const data = await api("/api/practice/generate", { method: "POST", body: { concept } });
      setTest(data);
      setAnswers(data.questions.map(() => ""));
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const data = await api(`/api/practice/${test.id}/submit`, { method: "POST", body: { answers } });
      setResult(data);
      setTest(null);
      loadHistory();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <PageHeader kicker="Proof of learning" title="Practice and retests" subtitle="These scores are study feedback. They are not teacher-approved marks." />
      {error ? <Alert tone="error">{error}</Alert> : null}
      <Card>
        <form onSubmit={generate} className="flex flex-wrap items-end gap-3">
          <label className="min-w-64 flex-1">
            <span className="mb-1.5 block text-sm font-medium">Concept</span>
            <select className={inputClass} value={concept} onChange={(e) => setConcept(e.target.value)}>
              {concepts.map((item) => <option key={item.id} value={item.name}>{item.subject}: {item.name}</option>)}
            </select>
          </label>
          <Button type="submit" disabled={busy || !concept}>{busy && !test ? "Preparing…" : "Start attempt"}</Button>
        </form>
      </Card>

      {test ? (
        <form onSubmit={submit} className="mt-4 space-y-4">
          <Alert tone={test.mode === "gemini" ? "info" : "warn"}>{test.mode_note} Attempt {test.attempt}{test.attempt > 1 ? " is a retest." : "."}</Alert>
          {test.questions.map((question, index) => (
            <Card key={question.number}>
              <p className="font-semibold">Q{question.number}. {question.prompt}</p>
              <p className="text-xs text-ink/50">{question.marks} marks</p>
              <textarea className={`${inputClass} mt-3`} rows={3} value={answers[index]} onChange={(e) => {
                const next = [...answers];
                next[index] = e.target.value;
                setAnswers(next);
              }} />
            </Card>
          ))}
          <Button type="submit" disabled={busy}>Submit attempt</Button>
        </form>
      ) : null}

      {result ? (
        <div className="mt-4 space-y-4">
          <Alert tone={result.mode === "gemini" ? "info" : "warn"}>
            {result.mode === "gemini" ? "Gemini marked this practice attempt." : "Demo result. This practice score is a local comparison, not a Gemini evaluation."}
            {" "}Score {result.score}/{result.max_score} ({result.percent}%).
            {result.previous_percent != null ? ` Previous attempt: ${result.previous_percent}%.` : ""}
            {result.attempt > 1 ? " This was a retest." : ""}
          </Alert>
          {result.results.map((item, index) => (
            <Card key={index}>
              <p className="font-semibold">{item.prompt}</p>
              <p className="mt-2 text-sm">Awarded {item.awarded}/{item.marks}</p>
              <p className="mt-1 text-sm"><span className="font-semibold">Mistake. </span>{item.mistakes}</p>
              <p className="text-sm"><span className="font-semibold">Why. </span>{item.explanation}</p>
              <p className="text-sm"><span className="font-semibold">Model answer. </span>{item.model_answer}</p>
            </Card>
          ))}
        </div>
      ) : null}

      <h2 className="mb-3 mt-8 font-display text-2xl">Earlier attempts</h2>
      <div className="space-y-3">
        {history.filter((item) => item.score != null).map((item) => (
          <Card key={item.id}>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <p className="font-semibold">{item.concept}</p>
                <p className="text-sm text-ink/55">{item.subject} · attempt {item.attempt} · {formatDate(item.taken_at)}</p>
              </div>
              <div className="text-right">
                <p className="font-display text-2xl">{item.score}/{item.max_score}</p>
                <Badge tone={item.mode === "gemini" ? "ok" : "wait"}>{item.mode === "gemini" ? "Gemini" : "Demo"}</Badge>
              </div>
            </div>
          </Card>
        ))}
        {!history.filter((item) => item.score != null).length ? <p className="text-sm text-ink/60">No finished attempts yet.</p> : null}
      </div>
    </div>
  );
}
