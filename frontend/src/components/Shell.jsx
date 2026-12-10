import { useEffect, useState } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { api } from "../api";
import { useAuth } from "../auth";

const NAV = {
  student: [
    ["/student", "Dashboard", true],
    ["/student/homework", "Homework", false],
    ["/student/progress", "Progress", false],
    ["/student/practice", "Practice and retests", false],
    ["/student/map", "Knowledge map", false],
    ["/student/report", "Marksheet", false],
    ["/student/notifications", "Notifications", false],
  ],
  teacher: [
    ["/teacher", "Dashboard", true],
    ["/teacher/classes", "Classes", false],
    ["/teacher/homework/new", "New homework", false],
    ["/teacher/reviews", "Reviews", false],
    ["/teacher/performance", "Performance", false],
    ["/teacher/radar", "Confusion radar", false],
    ["/teacher/map", "Knowledge map", false],
    ["/teacher/notifications", "Notifications", false],
  ],
  parent: [
    ["/parent", "Dashboard", true],
    ["/parent/homework", "Homework", false],
    ["/parent/progress", "Progress", false],
    ["/parent/map", "Knowledge map", false],
    ["/parent/report", "Marksheet", false],
    ["/parent/notifications", "Notifications", false],
  ],
};

export default function Shell() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [open, setOpen] = useState(false);
  const [unread, setUnread] = useState(0);
  const [demo, setDemo] = useState(false);

  useEffect(() => {
    setOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    api("/api/notifications").then((data) => setUnread(data.unread)).catch(() => {});
    api("/api/health").then((data) => setDemo(data.evaluation_mode !== "gemini")).catch(() => {});
  }, [location.pathname]);

  const links = NAV[user.role] || [];

  return (
    <div className="min-h-screen md:flex">
      <aside className={`fixed inset-y-0 left-0 z-30 w-72 overflow-y-auto bg-pine text-white transition md:static md:translate-x-0 ${open ? "translate-x-0" : "-translate-x-full"}`}>
        <div className="flex min-h-full flex-col px-5 py-6">
          <button onClick={() => navigate("/")} className="text-left">
            <p className="font-display text-2xl">EDUCHECK</p>
            <p className="text-xs uppercase tracking-[0.18em] text-white/60">Smart homework</p>
          </button>
          <nav className="mt-8 flex flex-1 flex-col gap-1">
            {links.map(([to, label, end]) => (
              <NavLink
                key={to}
                to={to}
                end={end}
                className={({ isActive }) =>
                  `rounded-xl px-3 py-2.5 text-sm font-medium ${isActive ? "bg-white text-pine" : "text-white/80 hover:bg-white/10"}`
                }
              >
                {label}
                {label === "Notifications" && unread > 0 ? ` (${unread})` : ""}
              </NavLink>
            ))}
          </nav>
          <div className="border-t border-white/10 pt-4">
            <p className="text-sm font-semibold">{user.name}</p>
            <p className="text-xs capitalize text-white/60">{user.role}</p>
            <button
              className="mt-3 text-sm text-white/80 underline"
              onClick={() => {
                logout();
                navigate("/");
              }}
            >
              Sign out
            </button>
          </div>
        </div>
      </aside>
      {open ? <button className="fixed inset-0 z-20 bg-black/40 md:hidden" onClick={() => setOpen(false)} aria-label="Close menu" /> : null}
      <div className="min-w-0 flex-1">
        <header className="flex items-center justify-between px-4 py-4 md:px-8">
          <button className="rounded-lg border border-line bg-white px-3 py-2 text-sm md:hidden" onClick={() => setOpen(true)}>
            Menu
          </button>
          <p className="hidden text-sm text-ink/60 md:block">Local classroom workspace</p>
          <p className="text-sm text-ink/70">{user.email}</p>
        </header>
        <main className="mx-auto w-full max-w-6xl px-4 pb-12 md:px-8">
          {demo ? (
            <div className="mb-5 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm leading-6 text-amber-950">
              Demo evaluation mode is active. Suggestions on this computer are local comparisons, not Gemini results. Add <span className="font-semibold">GEMINI_API_KEY</span> to <span className="font-semibold">backend/.env</span> and restart the backend to use Gemini.
            </div>
          ) : (
            <div className="mb-5 rounded-xl border border-teal-200 bg-foam px-4 py-3 text-sm text-tide">
              Gemini is configured. Teacher-approved marks are still the marks students and parents see.
            </div>
          )}
          <Outlet />
        </main>
      </div>
    </div>
  );
}
