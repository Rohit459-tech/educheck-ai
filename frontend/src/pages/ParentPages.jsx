import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api, formatDate, statusMeta } from "../api";
import { Alert, Badge, Button, Card, Empty, Field, Loading, PageHeader, Stat, inputClass } from "../components/ui";

const COLORS = ["#0f6e68", "#b7791f", "#c45c26"];

function useChild() {
  const [studentId, setStudentId] = useState(localStorage.getItem("educheck_child") || "");
  function choose(id) {
    localStorage.setItem("educheck_child", String(id));
    setStudentId(String(id));
  }
  return { studentId, choose };
}

export function ParentHome() {
  const { studentId, choose } = useChild();
  const [data, setData] = useState(null);
  const [email, setEmail] = useState("");
  const [error, setError] = useState("");
  const [note, setNote] = useState("");

  function load(id = studentId) {
    const query = id ? `?student_id=${id}` : "";
    api(`/api/dashboard/parent${query}`).then((payload) => {
      setData(payload);
      if (payload.student_id) choose(payload.student_id);
    }).catch((err) => setError(err.message));
  }
  useEffect(() => { load(); }, []);

  async function link(event) {
    event.preventDefault();
    setError("");
    try {
      const result = await api("/api/parent/link", { method: "POST", body: { email } });
      setNote(`${result.student.name} is linked.`);
      setEmail("");
      choose(result.student.id);
      load(result.student.id);
    } catch (err) {
      setError(err.message);
    }
  }

  if (error && !data) return <Alert tone="error">{error}</Alert>;
  if (!data) return <Loading />;
  if (!data.children.length) {
    return (
      <div>
        <PageHeader kicker="Parent" title="Link a student" subtitle="Use the email address on the student's EDUCHECK account." />
        {error ? <Alert tone="error">{error}</Alert> : null}
        <Card>
          <form onSubmit={link}>
            <Field label="Student email"><input className={inputClass} type="email" value={email} onChange={(e) => setEmail(e.target.value)} required /></Field>
            <Button type="submit">Link student</Button>
          </form>
        </Card>
      </div>
    );
  }

  return (
    <div>
      <PageHeader
        kicker="Parent"
        title="Family view"
        subtitle="Completion and marks on this page are the ones a teacher has approved."
        action={
          <select className={inputClass} value={data.student_id || ""} onChange={(e) => { choose(e.target.value); load(e.target.value); }}>
            {data.children.map((child) => <option key={child.id} value={child.id}>{child.name}</option>)}
          </select>
        }
      />
      {error ? <Alert tone="error">{error}</Alert> : null}
      {note ? <Alert>{note}</Alert> : null}
      <div className="grid gap-4 md:grid-cols-3">
        <Stat label="Homework submitted" value={data.stats.submitted == null ? "—" : `${data.stats.submitted}/${data.stats.assigned}`} hint={data.stats.completion == null ? "" : `${data.stats.completion}% complete`} />
        <Stat label="Approved average" value={data.stats.average == null ? "—" : `${data.stats.average}%`} />
        <Stat label="Concepts to revisit" value={data.stats.weak} />
      </div>
      <div className="mt-6 grid gap-4 lg:grid-cols-[1.1fr_0.9fr]">
        <Card>
          <h2 className="font-display text-2xl">Progress</h2>
          <div className="mt-3 h-64">
            {data.chart.length ? (
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={data.chart}>
                  <CartesianGrid stroke="#e4dccb" />
                  <XAxis dataKey="date" tick={{ fontSize: 12 }} />
                  <YAxis domain={[0, 100]} />
                  <Tooltip />
                  <Legend />
                  {data.subjects.map((subject, index) => (
                    <Line key={subject} type="monotone" dataKey={subject} stroke={COLORS[index % COLORS.length]} strokeWidth={2} connectNulls />
                  ))}
                </LineChart>
              </ResponsiveContainer>
            ) : <p className="text-sm text-ink/60">No progress yet.</p>}
          </div>
        </Card>
        <Card>
          <h2 className="font-display text-2xl">Subjects needing care</h2>
          <div className="mt-3 space-y-3">
            {data.weak.map((item) => (
              <div key={item.concept} className="rounded-xl bg-paper px-3 py-3 text-sm">
                <p className="font-semibold">{item.concept}</p>
                <p className="text-ink/60">{item.subject} · {item.score}%</p>
              </div>
            ))}
            {!data.weak.length ? <p className="text-sm text-ink/60">Nothing is under 70%.</p> : null}
          </div>
          <form onSubmit={link} className="mt-4 border-t border-line pt-4">
            <Field label="Link another student"><input className={inputClass} type="email" value={email} onChange={(e) => setEmail(e.target.value)} required /></Field>
            <Button type="submit" kind="secondary">Link</Button>
          </form>
        </Card>
      </div>
    </div>
  );
}

export default function ParentHomework() {
  const { studentId, choose } = useChild();
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  useEffect(() => {
    const query = studentId ? `?student_id=${studentId}` : "";
    api(`/api/dashboard/parent${query}`).then((payload) => {
      setData(payload);
      if (payload.student_id) choose(payload.student_id);
    }).catch((err) => setError(err.message));
  }, [studentId]);
  if (error) return <Alert tone="error">{error}</Alert>;
  if (!data) return <Loading />;
  if (!data.children.length) return <Empty title="No linked student" body="Link a student from the parent dashboard." />;
  return (
    <div>
      <PageHeader kicker="Homework" title="Completion" subtitle="Scores appear after the teacher approves them." action={
        <select className={inputClass} value={data.student_id || ""} onChange={(e) => choose(e.target.value)}>
          {data.children.map((child) => <option key={child.id} value={child.id}>{child.name}</option>)}
        </select>
      } />
      <div className="space-y-3">
        {data.homework.map((item) => {
          const meta = statusMeta(item.submission_status);
          return (
            <Card key={item.id}>
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <p className="font-semibold">{item.title}</p>
                  <p className="text-sm text-ink/55">{item.subject} · due {formatDate(item.due_date)}</p>
                </div>
                <div className="text-right">
                  <Badge tone={meta.tone}>{meta.label}</Badge>
                  <p className="mt-1 text-sm">{item.percent == null ? "No approved mark" : `${item.awarded}/${item.total_marks}`}</p>
                  {item.submission_id ? <Link className="text-sm font-semibold text-tide" to={`/parent/submissions/${item.submission_id}`}>Open submission</Link> : null}
                </div>
              </div>
            </Card>
          );
        })}
      </div>
    </div>
  );
}

export function ParentProgress() {
  const { studentId, choose } = useChild();
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  useEffect(() => {
    api(`/api/dashboard/parent${studentId ? `?student_id=${studentId}` : ""}`).then((payload) => {
      setData(payload);
      if (payload.student_id) choose(payload.student_id);
    }).catch((err) => setError(err.message));
  }, [studentId]);
  if (error) return <Alert tone="error">{error}</Alert>;
  if (!data) return <Loading />;
  return (
    <div>
      <PageHeader kicker="Progress" title="Academic movement" action={
        data.children?.length ? (
          <select className={inputClass} value={data.student_id || ""} onChange={(e) => choose(e.target.value)}>
            {data.children.map((child) => <option key={child.id} value={child.id}>{child.name}</option>)}
          </select>
        ) : null
      } />
      <Card>
        <div className="h-80">
          {data.chart?.length ? (
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={data.chart}>
                <CartesianGrid stroke="#e4dccb" />
                <XAxis dataKey="date" />
                <YAxis domain={[0, 100]} />
                <Tooltip />
                <Legend />
                {(data.subjects || []).map((subject, index) => (
                  <Line key={subject} type="monotone" dataKey={subject} stroke={COLORS[index % COLORS.length]} strokeWidth={2} connectNulls />
                ))}
              </LineChart>
            </ResponsiveContainer>
          ) : <p className="text-sm text-ink/60">No chart data yet.</p>}
        </div>
      </Card>
    </div>
  );
}
