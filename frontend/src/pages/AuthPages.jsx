import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, homeFor } from "../api";
import { useAuth } from "../auth";
import { Alert, Button, Field, inputClass } from "../components/ui";

const demos = [
  ["Student", "student@educheck.ai"],
  ["Teacher", "teacher@educheck.ai"],
  ["Parent", "parent@educheck.ai"],
];

export default function Login() {
  const navigate = useNavigate();
  const { saveSession } = useAuth();
  const [email, setEmail] = useState("student@educheck.ai");
  const [password, setPassword] = useState("password123");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const data = await api("/api/auth/login", { method: "POST", body: { email, password } });
      saveSession(data);
      navigate(homeFor(data.user.role));
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthFrame title="Sign in" subtitle="Use a sample account or one you created on this computer.">
      <form onSubmit={submit}>
        {error ? <Alert tone="error">{error}</Alert> : null}
        <div className="mb-4 flex flex-wrap gap-2">
          {demos.map(([label, value]) => (
            <button
              type="button"
              key={value}
              className="rounded-full border border-line bg-paper px-3 py-1 text-xs font-semibold"
              onClick={() => {
                setEmail(value);
                setPassword("password123");
              }}
            >
              {label}
            </button>
          ))}
        </div>
        <Field label="Email">
          <input className={inputClass} type="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
        </Field>
        <Field label="Password">
          <input className={inputClass} type="password" value={password} onChange={(e) => setPassword(e.target.value)} required />
        </Field>
        <Button type="submit" disabled={busy} className="w-full">{busy ? "Signing in…" : "Sign in"}</Button>
      </form>
      <p className="mt-4 text-sm text-ink/65">New here? <Link className="font-semibold text-tide" to="/register">Create an account</Link></p>
    </AuthFrame>
  );
}

export function Register() {
  const navigate = useNavigate();
  const { saveSession } = useAuth();
  const [form, setForm] = useState({ name: "", email: "", password: "", role: "student", child_email: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  function set(key, value) {
    setForm((current) => ({ ...current, [key]: value }));
  }

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const data = await api("/api/auth/register", { method: "POST", body: form });
      saveSession(data);
      navigate(homeFor(data.user.role));
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthFrame title="Create an account" subtitle="Students join a class when a teacher adds their email. Parents can link a child now or later.">
      <form onSubmit={submit}>
        {error ? <Alert tone="error">{error}</Alert> : null}
        <Field label="Full name">
          <input className={inputClass} value={form.name} onChange={(e) => set("name", e.target.value)} required />
        </Field>
        <Field label="Email">
          <input className={inputClass} type="email" value={form.email} onChange={(e) => set("email", e.target.value)} required />
        </Field>
        <Field label="Password" hint="At least 6 characters. Stored as a hash.">
          <input className={inputClass} type="password" value={form.password} onChange={(e) => set("password", e.target.value)} required />
        </Field>
        <Field label="I am a">
          <select className={inputClass} value={form.role} onChange={(e) => set("role", e.target.value)}>
            <option value="student">Student</option>
            <option value="teacher">Teacher</option>
            <option value="parent">Parent</option>
          </select>
        </Field>
        {form.role === "parent" ? (
          <Field label="Child's student email" hint="Optional. The student must already have an account.">
            <input className={inputClass} type="email" value={form.child_email} onChange={(e) => set("child_email", e.target.value)} />
          </Field>
        ) : null}
        <Button type="submit" disabled={busy} className="w-full">{busy ? "Creating…" : "Create account"}</Button>
      </form>
      <p className="mt-4 text-sm text-ink/65">Already registered? <Link className="font-semibold text-tide" to="/login">Sign in</Link></p>
    </AuthFrame>
  );
}

function AuthFrame({ title, subtitle, children }) {
  return (
    <div className="grid min-h-screen md:grid-cols-2">
      <div className="hidden bg-pine px-12 py-16 text-white md:block">
        <p className="font-display text-3xl">EDUCHECK AI</p>
        <p className="mt-6 max-w-sm font-display text-4xl leading-tight">Smart Homework. Honest Learning. Better Education.</p>
        <p className="mt-4 max-w-sm text-sm leading-6 text-white/70">Teacher approval sits between every suggestion and the mark a family sees.</p>
      </div>
      <div className="flex items-center px-6 py-12">
        <div className="mx-auto w-full max-w-md">
          <Link to="/" className="text-sm font-semibold text-tide">Back to the front page</Link>
          <h1 className="mt-4 font-display text-4xl">{title}</h1>
          <p className="mb-6 mt-2 text-sm text-ink/65">{subtitle}</p>
          {children}
        </div>
      </div>
    </div>
  );
}
