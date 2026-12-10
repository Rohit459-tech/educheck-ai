import { Link } from "react-router-dom";

const roles = [
  ["Students", "Submit photos or PDFs, see only teacher-approved marks, and retake the ideas that slipped."],
  ["Teachers", "Set the model answer and the rubric. Edit every suggestion before a mark is released."],
  ["Parents", "Follow completion and approved scores for the child linked to your account."],
];

const steps = [
  ["01", "Assign", "A teacher writes the questions, the correct answer, and how marks are earned."],
  ["02", "Submit", "A student uploads a page or types the working. Files stay on this computer."],
  ["03", "Review", "A suggestion is labelled demo or Gemini. The teacher changes it and approves it."],
  ["04", "Improve", "Weak concepts become practice questions. A retest shows whether the idea stuck."],
];

export default function Landing() {
  return (
    <div className="min-h-screen">
      <header className="mx-auto flex max-w-6xl items-center justify-between px-5 py-6">
        <div>
          <p className="font-display text-2xl">EDUCHECK AI</p>
          <p className="text-xs uppercase tracking-[0.16em] text-ink/50">Local classroom</p>
        </div>
        <div className="flex gap-2">
          <Link to="/login" className="rounded-xl px-4 py-2 text-sm font-semibold">Sign in</Link>
          <Link to="/register" className="rounded-xl bg-pine px-4 py-2 text-sm font-semibold text-white">Create account</Link>
        </div>
      </header>

      <section className="mx-auto grid max-w-6xl items-center gap-10 px-5 pb-16 pt-6 md:grid-cols-[1.2fr_0.8fr]">
        <div>
          <p className="text-sm font-semibold uppercase tracking-[0.18em] text-tide">Smart Homework. Honest Learning. Better Education.</p>
          <h1 className="mt-3 font-display text-5xl leading-[1.05] text-ink md:text-6xl">
            Marks leave the classroom only after a teacher says so.
          </h1>
          <p className="mt-5 max-w-xl text-lg leading-8 text-ink/75">
            EDUCHECK AI is a homework desk for students, teachers, and parents. Work is stored on this computer. Suggestions can come from Gemini, or from a clearly labelled demo mode when no API key is set.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Link to="/login" className="rounded-xl bg-tide px-5 py-3 text-sm font-semibold text-white">Open a demo account</Link>
            <a href="#cycle" className="rounded-xl border border-line bg-white px-5 py-3 text-sm font-semibold">See the homework cycle</a>
          </div>
        </div>
        <div className="rounded-[28px] border border-line bg-white p-6 shadow-card">
          <div className="flex items-center justify-between">
            <p className="text-xs font-semibold uppercase tracking-[0.16em] text-ink/45">Sample mark slip</p>
            <span className="rounded-full bg-emerald-50 px-2 py-1 text-xs font-semibold text-emerald-800">Teacher approved</span>
          </div>
          <h2 className="mt-4 font-display text-3xl">Fractions checkpoint</h2>
          <p className="mt-1 text-sm text-ink/60">Aarav Mehta · Grade 8 Mathematics</p>
          <p className="mt-6 font-display text-5xl">18<span className="text-2xl text-ink/40">/20</span></p>
          <div className="mt-6 space-y-3 text-sm">
            <div className="flex justify-between border-b border-line py-2"><span>Common denominators</span><span>Secure</span></div>
            <div className="flex justify-between border-b border-line py-2"><span>Dividing fractions</span><span>Needs a fuller sentence</span></div>
            <div className="rounded-xl bg-amber-50 px-3 py-3 text-amber-950">Similar wording was flagged for the teacher. Nobody was accused.</div>
          </div>
        </div>
      </section>

      <section className="mx-auto grid max-w-6xl gap-4 px-5 md:grid-cols-3">
        {roles.map(([title, copy]) => (
          <article key={title} className="rounded-2xl border border-line bg-white p-5">
            <h2 className="font-display text-2xl">{title}</h2>
            <p className="mt-2 text-sm leading-6 text-ink/70">{copy}</p>
          </article>
        ))}
      </section>

      <section id="cycle" className="mx-auto max-w-6xl px-5 py-16">
        <h2 className="font-display text-4xl">One piece of homework, four honest steps</h2>
        <div className="mt-6 grid gap-4 md:grid-cols-4">
          {steps.map(([n, title, copy]) => (
            <article key={n} className="rounded-2xl bg-pine p-5 text-white">
              <p className="text-xs tracking-[0.16em] text-white/50">{n}</p>
              <h3 className="mt-3 font-display text-2xl">{title}</h3>
              <p className="mt-2 text-sm leading-6 text-white/75">{copy}</p>
            </article>
          ))}
        </div>
      </section>

      <section className="mx-auto grid max-w-6xl gap-4 px-5 pb-16 md:grid-cols-2">
        <article className="rounded-2xl border border-line bg-white p-6">
          <h2 className="font-display text-3xl">What the desk keeps track of</h2>
          <ul className="mt-4 space-y-3 text-sm leading-6 text-ink/75">
            <li>Class lists, homework, rubrics, uploads, approvals, and parent links in a local SQLite file.</li>
            <li>PNG, JPG, and PDF uploads in a folder on this computer, with an 8 MB limit.</li>
            <li>PDF text extraction, and image OCR when Tesseract is installed.</li>
            <li>Similarity percentages and shared phrases for teacher review.</li>
            <li>A knowledge map of prerequisite concepts, a confusion radar, and a downloadable marksheet.</li>
          </ul>
        </article>
        <article className="rounded-2xl border border-line bg-[#fffaf1] p-6">
          <h2 className="font-display text-3xl">Try the sample school</h2>
          <p className="mt-2 text-sm leading-6 text-ink/70">Password for every sample account: password123</p>
          <ul className="mt-4 space-y-2 text-sm">
            <li><span className="font-semibold">Teacher</span> teacher@educheck.ai — Priya Sharma</li>
            <li><span className="font-semibold">Student</span> student@educheck.ai — Aarav Mehta</li>
            <li><span className="font-semibold">Parent</span> parent@educheck.ai — Anil Mehta, linked to Aarav</li>
          </ul>
          <p className="mt-4 text-sm text-ink/60">Diya Kapoor (diya@educheck.ai) and Rohan Iyer (rohan@educheck.ai) are also in both classes.</p>
          <Link to="/login" className="mt-5 inline-block rounded-xl bg-gold px-4 py-2.5 text-sm font-semibold text-white">Sign in</Link>
        </article>
      </section>

      <footer className="border-t border-line px-5 py-8 text-center text-sm text-ink/55">
        EDUCHECK AI runs on your machine. No Firebase, Supabase, or cloud file host.
      </footer>
    </div>
  );
}
