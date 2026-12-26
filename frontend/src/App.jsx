import { Suspense, lazy } from 'react'
import { BrowserRouter, Navigate, Outlet, Route, Routes } from 'react-router-dom'
import { AuthProvider } from './context/AuthContext'
import { TeamDraftProvider } from './context/TeamDraftContext'
import Navbar from './components/Navbar'
import Footer from './components/Footer'
import AdminLayout from './components/AdminLayout'
import StudentLayout from './components/StudentLayout'
import { AdminRoute, StudentRoute } from './components/ProtectedRoute'

const StudentLoginPage = lazy(() => import('./pages/student/StudentLoginPage'))
const RulesPage = lazy(() => import('./pages/student/RulesPage'))
const TeamSizePage = lazy(() => import('./pages/student/TeamSizePage'))
const TeamMembersPage = lazy(() => import('./pages/student/TeamMembersPage'))
const TeamReviewPage = lazy(() => import('./pages/student/TeamReviewPage'))
const TermsPage = lazy(() => import('./pages/student/TermsPage'))
const SubmissionSuccessPage = lazy(() => import('./pages/student/SubmissionSuccessPage'))
const TeamStatusPage = lazy(() => import('./pages/student/TeamStatusPage'))
const FacultyGuidePage = lazy(() => import('./pages/student/FacultyGuidePage'))

const AdminLoginPage = lazy(() => import('./pages/admin/AdminLoginPage'))
const AdminDashboardPage = lazy(() => import('./pages/admin/AdminDashboardPage'))
const AdminStudentsPage = lazy(() => import('./pages/admin/AdminStudentsPage'))
const AdminUploadPage = lazy(() => import('./pages/admin/AdminUploadPage'))
const AdminTeamsPage = lazy(() => import('./pages/admin/AdminTeamsPage'))
const AdminTeamDetailsPage = lazy(() => import('./pages/admin/AdminTeamDetailsPage'))
const AdminReportsPage = lazy(() => import('./pages/admin/AdminReportsPage'))
const AdminServerPage = lazy(() => import('./pages/admin/AdminServerPage'))
const AdminFacultyPage = lazy(() => import('./pages/admin/AdminFacultyPage'))
const AdminFacultyDetailsPage = lazy(() => import('./pages/admin/AdminFacultyDetailsPage'))
const AdminEmailNotificationsPage = lazy(() => import('./pages/admin/AdminEmailNotificationsPage'))

function RouteLoadingFallback() {
  return (
    <div className="mx-auto max-w-5xl px-4 py-12 sm:px-6">
      <div className="portal-card p-6 space-y-4">
        <div className="skeleton h-6 w-48 rounded-lg" />
        <div className="skeleton h-4 w-full rounded-md" />
        <div className="skeleton h-4 w-3/4 rounded-md" />
      </div>
    </div>
  )
}

function PublicLayout() {
  return (
    <div className="min-h-screen flex flex-col bg-[#F5F7FC]">
      <Navbar />
      <main className="flex-1">
        <Outlet />
      </main>
      <Footer />
    </div>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <TeamDraftProvider>
          <Suspense fallback={<RouteLoadingFallback />}>
            <Routes>
            {/* Public Routes (Top Navbar Layout) */}
            <Route element={<PublicLayout />}>
              <Route path="/" element={<Navigate to="/login" replace />} />
              <Route path="/login" element={<StudentLoginPage />} />
              <Route path="/admin/login" element={<AdminLoginPage />} />
            </Route>

            {/* Authenticated Student Routes (Left Vertical Sidebar Layout) */}
            <Route
              element={
                <StudentRoute>
                  <StudentLayout />
                </StudentRoute>
              }
            >
              <Route
                path="/rules"
                element={
                  <StudentRoute requireNoTeam>
                    <RulesPage />
                  </StudentRoute>
                }
              />
              <Route
                path="/student"
                element={<Navigate to="/rules" replace />}
              />
              <Route
                path="/register"
                element={<Navigate to="/rules" replace />}
              />
              <Route
                path="/register/team-size"
                element={
                  <StudentRoute requireNoTeam>
                    <TeamSizePage />
                  </StudentRoute>
                }
              />
              <Route
                path="/register/members"
                element={
                  <StudentRoute requireNoTeam>
                    <TeamMembersPage />
                  </StudentRoute>
                }
              />
              <Route
                path="/register/review"
                element={
                  <StudentRoute requireNoTeam>
                    <TeamReviewPage />
                  </StudentRoute>
                }
              />
              <Route path="/register/terms" element={<TermsPage />} />
              <Route path="/terms" element={<TermsPage />} />
              <Route path="/register/success" element={<SubmissionSuccessPage />} />
              <Route path="/status" element={<TeamStatusPage />} />
              <Route path="/faculty-guide" element={<FacultyGuidePage />} />
            </Route>

            {/* Authenticated Admin Routes (Left Vertical Sidebar Layout) */}
            <Route
              element={
                <AdminRoute>
                  <AdminLayout />
                </AdminRoute>
              }
            >
              <Route path="/admin/dashboard" element={<AdminDashboardPage />} />
              <Route path="/admin/students" element={<AdminStudentsPage />} />
              <Route path="/admin/upload" element={<AdminUploadPage />} />
              <Route path="/admin/teams" element={<AdminTeamsPage />} />
              <Route path="/admin/teams/:teamId" element={<AdminTeamDetailsPage />} />
              <Route path="/admin/reports" element={<AdminReportsPage />} />
              <Route path="/admin/server" element={<AdminServerPage />} />
              <Route path="/admin/faculty" element={<AdminFacultyPage />} />
              <Route path="/admin/faculty/:facultyId" element={<AdminFacultyDetailsPage />} />
              <Route path="/admin/emails" element={<AdminEmailNotificationsPage />} />
            </Route>

            <Route path="*" element={<Navigate to="/login" replace />} />
            </Routes>
          </Suspense>
        </TeamDraftProvider>
      </AuthProvider>
    </BrowserRouter>
  )
}
