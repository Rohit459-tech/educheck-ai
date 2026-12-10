export function Button({ kind = "primary", className = "", ...props }) {
  const kinds = {
    primary: "bg-tide text-white hover:bg-[#0c5b56]",
    secondary: "border border-line bg-white text-ink hover:bg-foam",
    gold: "bg-gold text-white hover:bg-[#996514]",
    dark: "bg-pine text-white hover:bg-[#1b333c]",
    ghost: "text-ink hover:bg-black/5",
  };
  return (
    <button
      className={`inline-flex items-center justify-center gap-2 rounded-xl px-4 py-2.5 text-sm font-semibold transition disabled:cursor-not-allowed disabled:opacity-50 ${kinds[kind]} ${className}`}
      {...props}
    />
  );
}

export const inputClass =
  "w-full rounded-xl border border-line bg-white px-3 py-2.5 text-sm text-ink outline-none ring-tide/30 placeholder:text-ink/35 focus:ring-2";

export function Field({ label, hint, children }) {
  return (
    <label className="mb-4 block">
      <span className="mb-1.5 block text-sm font-medium">{label}</span>
      {children}
      {hint ? <span className="mt-1 block text-xs text-ink/55">{hint}</span> : null}
    </label>
  );
}

export function Card({ className = "", children }) {
  return <section className={`rounded-2xl border border-line bg-white p-5 shadow-card ${className}`}>{children}</section>;
}

export function PageHeader({ kicker, title, subtitle, action }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div>
        {kicker ? <p className="mb-1 text-xs font-semibold uppercase tracking-[0.16em] text-tide">{kicker}</p> : null}
        <h1 className="font-display text-3xl text-ink md:text-4xl">{title}</h1>
        {subtitle ? <p className="mt-2 max-w-2xl text-sm leading-6 text-ink/70">{subtitle}</p> : null}
      </div>
      {action}
    </div>
  );
}

export function Stat({ label, value, hint }) {
  return (
    <Card>
      <p className="text-xs font-semibold uppercase tracking-[0.14em] text-ink/50">{label}</p>
      <p className="mt-2 font-display text-3xl">{value}</p>
      {hint ? <p className="mt-1 text-sm text-ink/60">{hint}</p> : null}
    </Card>
  );
}

const tones = {
  ok: "bg-emerald-50 text-emerald-800",
  wait: "bg-amber-50 text-amber-800",
  info: "bg-teal-50 text-teal-800",
  warn: "bg-orange-50 text-orange-800",
  ink: "bg-stone-100 text-stone-700",
};

export function Badge({ tone = "ink", children }) {
  return <span className={`inline-flex rounded-full px-2.5 py-1 text-xs font-semibold ${tones[tone] || tones.ink}`}>{children}</span>;
}

export function Alert({ tone = "info", children }) {
  const styles = {
    info: "border-teal-200 bg-foam text-tide",
    warn: "border-amber-200 bg-amber-50 text-amber-900",
    error: "border-rose-200 bg-rose-50 text-rose-800",
  };
  return <div className={`mb-4 rounded-xl border px-4 py-3 text-sm leading-6 ${styles[tone] || styles.info}`}>{children}</div>;
}

export function Empty({ title, body, action }) {
  return (
    <Card className="text-center">
      <h2 className="font-display text-2xl">{title}</h2>
      <p className="mx-auto mt-2 max-w-md text-sm text-ink/65">{body}</p>
      {action ? <div className="mt-4">{action}</div> : null}
    </Card>
  );
}

export function Loading() {
  return <p className="text-sm text-ink/60">Loading…</p>;
}
