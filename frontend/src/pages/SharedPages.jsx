import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { jsPDF } from "jspdf";
import autoTable from "jspdf-autotable";
import { api, formatDate } from "../api";
import { useAuth } from "../auth";
import { Alert, Badge, Button, Card, Loading, PageHeader, inputClass } from "../components/ui";

const STATUS = {
  strong: ["Strong", "ok"],
  developing: ["Developing", "wait"],
  needs_improvement: ["Needs improvement", "warn"],
  not_started: ["Not started", "ink"],
};

export function NotificationsPage() {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  function load() {
    api("/api/notifications").then(setData).catch((err) => setError(err.message));
  }
  useEffect(load, []);

  async function readOne(id) {
    await api(`/api/notifications/${id}/read`, { method: "POST" });
    load();
  }
  async function readAll() {
    await api("/api/notifications/read-all", { method: "POST" });
    load();
  }

  if (error) return <Alert tone="error">{error}</Alert>;
  if (!data) return <Loading />;
  return (
    <div>
      <PageHeader kicker="Inbox" title="Notifications" subtitle="Deadlines, uploads, and teacher feedback." action={<Button kind="secondary" onClick={readAll}>Mark all read</Button>} />
      <div className="space-y-3">
        {data.items.map((item) => (
          <button key={item.id} onClick={() => readOne(item.id)} className={`block w-full rounded-2xl border px-4 py-4 text-left ${item.read ? "border-line bg-white" : "border-teal-200 bg-foam"}`}>
            <div className="flex items-center justify-between gap-3">
              <p className="font-semibold">{item.title}</p>
              <span className="text-xs text-ink/45">{formatDate(item.created_at)}</span>
            </div>
            <p className="mt-1 text-sm leading-6 text-ink/75">{item.message}</p>
          </button>
        ))}
        {!data.items.length ? <p className="text-sm text-ink/60">No notifications yet.</p> : null}
      </div>
    </div>
  );
}

export function KnowledgePage() {
  const { user } = useAuth();
  const [params, setParams] = useSearchParams();
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const requested = params.get("student") || localStorage.getItem("educheck_child") || "";

  useEffect(() => {
    const query = requested ? `?student_id=${requested}` : "";
    api(`/api/knowledge-map${query}`).then(setData).catch((err) => setError(err.message));
  }, [requested]);

  if (error) return <Alert tone="error">{error}</Alert>;
  if (!data) return <Loading />;
  const byName = Object.fromEntries(data.nodes.map((node) => [node.concept, node]));
  const subjects = [...new Set(data.nodes.map((node) => node.subject))];
  const practiceBase = user.role === "student" ? "/student/practice?concept=" : "";

  return (
    <div>
      <PageHeader
        kicker="Knowledge map"
        title={data.student ? data.student.name : "Knowledge map"}
        subtitle="Prerequisite concepts sit under each idea. A strong score on a later topic still leaves a weak foundation visible."
        action={data.roster?.length ? (
          <select className={inputClass} value={data.student?.id || ""} onChange={(e) => {
            if (user.role === "parent") localStorage.setItem("educheck_child", e.target.value);
            setParams({ student: e.target.value });
          }}>
            {data.roster.map((student) => <option key={student.id} value={student.id}>{student.name}</option>)}
          </select>
        ) : null}
      />
      {subjects.map((subject) => (
        <div key={subject} className="mb-6">
          <h2 className="mb-3 font-display text-2xl">{subject}</h2>
          <div className="grid gap-3 md:grid-cols-2">
            {data.nodes.filter((node) => node.subject === subject).map((node) => {
              const [label, tone] = STATUS[node.status];
              return (
                <Card key={node.concept}>
                  <div className="flex items-start justify-between gap-3">
                    <h3 className="font-display text-2xl">{node.concept}</h3>
                    <Badge tone={tone}>{label}</Badge>
                  </div>
                  <p className="mt-1 text-sm text-ink/60">{node.score == null ? "No score yet" : `Latest ${node.score}%`}</p>
                  <div className="mt-3">
                    <p className="text-xs font-semibold uppercase tracking-[0.14em] text-ink/40">Builds on</p>
                    {node.prerequisites.length ? (
                      <div className="mt-2 flex flex-wrap gap-2">
                        {node.prerequisites.map((name) => {
                          const prior = byName[name];
                          const priorLabel = prior ? STATUS[prior.status][0] : "Outside this map";
                          return <span key={name} className="rounded-full bg-paper px-2 py-1 text-xs">{name} · {priorLabel}</span>;
                        })}
                      </div>
                    ) : <p className="mt-1 text-sm text-ink/55">This is a starting concept.</p>}
                  </div>
                  {practiceBase && node.status !== "strong" ? (
                    <Link className="mt-3 inline-block text-sm font-semibold text-tide" to={`${practiceBase}${encodeURIComponent(node.concept)}`}>Practise</Link>
                  ) : null}
                </Card>
              );
            })}
          </div>
        </div>
      ))}
      {!data.nodes.length ? <p className="text-sm text-ink/60">No concepts are linked to this student's classes yet.</p> : null}
    </div>
  );
}

export function ReportPage() {
  const { user } = useAuth();
  const [params] = useSearchParams();
  const [report, setReport] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let studentId = user.id;
    if (user.role === "parent") studentId = params.get("student") || localStorage.getItem("educheck_child");
    if (user.role === "teacher") studentId = params.get("student");
    if (!studentId && user.role !== "student") {
      api("/api/knowledge-map").then((data) => {
        if (data.student) {
          api(`/api/reports/${data.student.id}`).then(setReport).catch((err) => setError(err.message));
        } else setError("Choose a student from the knowledge map first.");
      }).catch((err) => setError(err.message));
      return;
    }
    api(`/api/reports/${studentId}`).then(setReport).catch((err) => setError(err.message));
  }, [user, params]);

  function download() {
    const doc = new jsPDF();
    doc.setFontSize(18);
    doc.text("EDUCHECK AI", 14, 18);
    doc.setFontSize(12);
    doc.text("Teacher-approved marksheet", 14, 26);
    doc.setFontSize(11);
    doc.text(`Student: ${report.student.name}`, 14, 38);
    doc.text(`Email: ${report.student.email}`, 14, 44);
    doc.text(`Generated: ${formatDate(report.generated_at)}`, 14, 50);
    doc.text(report.note, 14, 58);
    autoTable(doc, {
      startY: 66,
      head: [["Homework", "Subject", "Due", "Mark", "Feedback"]],
      body: report.homework.map((item) => [
        item.title,
        item.subject,
        formatDate(item.due_date),
        item.awarded == null ? "Not approved" : `${item.awarded}/${item.total}`,
        item.feedback || "",
      ]),
      styles: { fontSize: 9 },
    });
    autoTable(doc, {
      startY: doc.lastAutoTable.finalY + 8,
      head: [["Subject", "Concept average"]],
      body: report.subjects.map((item) => [item.subject, `${item.average}%`]),
    });
    if (report.weak.length) {
      autoTable(doc, {
        startY: doc.lastAutoTable.finalY + 8,
        head: [["Concept to revisit", "Subject", "Score"]],
        body: report.weak.map((item) => [item.concept, item.subject, `${item.score}%`]),
      });
    }
    doc.save(`EDUCHECK-${report.student.name.replace(/\s+/g, "-")}.pdf`);
  }

  if (error) return <Alert tone="error">{error}</Alert>;
  if (!report) return <Loading />;
  return (
    <div>
      <PageHeader kicker="Marksheet" title={report.student.name} subtitle={report.note} action={<Button onClick={download}>Download PDF</Button>} />
      <div className="grid gap-3 md:grid-cols-3">
        {report.subjects.map((item) => (
          <Card key={item.subject}>
            <p className="text-xs uppercase tracking-[0.14em] text-ink/45">{item.subject}</p>
            <p className="font-display text-3xl">{item.average}%</p>
          </Card>
        ))}
      </div>
      <div className="mt-4 overflow-x-auto rounded-2xl border border-line bg-white">
        <table className="min-w-full text-left text-sm">
          <thead className="bg-paper text-xs uppercase tracking-wide text-ink/50">
            <tr>
              <th className="px-4 py-3">Homework</th>
              <th className="px-4 py-3">Subject</th>
              <th className="px-4 py-3">Due</th>
              <th className="px-4 py-3">Approved mark</th>
            </tr>
          </thead>
          <tbody>
            {report.homework.map((item) => (
              <tr key={item.title} className="border-t border-line">
                <td className="px-4 py-3">
                  <p className="font-semibold">{item.title}</p>
                  {item.feedback ? <p className="text-ink/60">{item.feedback}</p> : null}
                </td>
                <td className="px-4 py-3">{item.subject}</td>
                <td className="px-4 py-3">{formatDate(item.due_date)}</td>
                <td className="px-4 py-3">{item.awarded == null ? "Not approved yet" : `${item.awarded}/${item.total}`}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="mt-4 grid gap-3 md:grid-cols-2">
        {report.weak.map((item) => (
          <Card key={item.concept}>
            <p className="font-semibold">{item.concept}</p>
            <p className="text-sm text-ink/60">{item.subject} · {item.score}% · worth a retest</p>
          </Card>
        ))}
      </div>
    </div>
  );
}
