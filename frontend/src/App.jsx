import { Navigate, Outlet, Route, Routes } from "react-router-dom";
import { homeFor } from "./api";
import Shell from "./components/Shell";
import { useAuth } from "./auth";
import Login, { Register } from "./pages/AuthPages";
import Landing from "./pages/Landing";
import ParentHomework, { ParentHome, ParentProgress } from "./pages/ParentPages";
import { KnowledgePage, NotificationsPage, ReportPage } from "./pages/SharedPages";
import HomeworkList, { HomeworkWork, PracticePage, ProgressPage, StudentHome, StudentSubmission } from "./pages/StudentPages";
import ClassesPage, { ClassDetail, ConfusionPage, EvaluationPage, HomeworkForm, HomeworkView, PerformancePage, ReviewQueue, TeacherHome } from "./pages/TeacherPages";

function Require({ role }) {
  const { user, ready } = useAuth();
  if (!ready) return <p className="p-10 text-sm text-ink/60">Loading…</p>;
  if (!user) return <Navigate to="/login" replace />;
  if (user.role !== role) return <Navigate to={homeFor(user.role)} replace />;
  return <Outlet />;
}

function Guest({ children }) {
  const { user, ready } = useAuth();
  if (!ready) return <p className="p-10 text-sm text-ink/60">Loading…</p>;
  if (user) return <Navigate to={homeFor(user.role)} replace />;
  return children;
}

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Landing />} />
      <Route path="/login" element={<Guest><Login /></Guest>} />
      <Route path="/register" element={<Guest><Register /></Guest>} />

      <Route element={<Require role="student" />}>
        <Route element={<Shell />}>
          <Route path="/student" element={<StudentHome />} />
          <Route path="/student/homework" element={<HomeworkList />} />
          <Route path="/student/homework/:id" element={<HomeworkWork />} />
          <Route path="/student/submissions/:id" element={<StudentSubmission />} />
          <Route path="/student/progress" element={<ProgressPage />} />
          <Route path="/student/practice" element={<PracticePage />} />
          <Route path="/student/map" element={<KnowledgePage />} />
          <Route path="/student/report" element={<ReportPage />} />
          <Route path="/student/notifications" element={<NotificationsPage />} />
        </Route>
      </Route>

      <Route element={<Require role="teacher" />}>
        <Route element={<Shell />}>
          <Route path="/teacher" element={<TeacherHome />} />
          <Route path="/teacher/classes" element={<ClassesPage />} />
          <Route path="/teacher/classes/:id" element={<ClassDetail />} />
          <Route path="/teacher/homework/new" element={<HomeworkForm />} />
          <Route path="/teacher/homework/:id" element={<HomeworkView />} />
          <Route path="/teacher/reviews" element={<ReviewQueue />} />
          <Route path="/teacher/reviews/:id" element={<EvaluationPage />} />
          <Route path="/teacher/performance" element={<PerformancePage />} />
          <Route path="/teacher/radar" element={<ConfusionPage />} />
          <Route path="/teacher/map" element={<KnowledgePage />} />
          <Route path="/teacher/report" element={<ReportPage />} />
          <Route path="/teacher/notifications" element={<NotificationsPage />} />
        </Route>
      </Route>

      <Route element={<Require role="parent" />}>
        <Route element={<Shell />}>
          <Route path="/parent" element={<ParentHome />} />
          <Route path="/parent/homework" element={<ParentHomework />} />
          <Route path="/parent/submissions/:id" element={<StudentSubmission />} />
          <Route path="/parent/progress" element={<ParentProgress />} />
          <Route path="/parent/map" element={<KnowledgePage />} />
          <Route path="/parent/report" element={<ReportPage />} />
          <Route path="/parent/notifications" element={<NotificationsPage />} />
        </Route>
      </Route>

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
