import { BrowserRouter, Navigate, Outlet, Route, Routes } from 'react-router-dom'
import { AuthProvider } from './context/AuthContext'
import { TeamDraftProvider } from './context/TeamDraftContext'
import Navbar from './components/Navbar'
import Footer from './components/Footer'
import AdminLayout from './components/AdminLayout'
import StudentLayout from './components/StudentLayout'
import { AdminRoute, StudentRoute } from './components/ProtectedRoute'

import StudentLoginPage from './pages/student/StudentLoginPage'
import RulesPage from './pages/student/RulesPage'
import TeamSizePage from './pages/student/TeamSizePage'
import TeamMembersPage from './pages/student/TeamMembersPage'
import TeamReviewPage from './pages/student/TeamReviewPage'
import TermsPage from './pages/student/TermsPage'
import SubmissionSuccessPage from './pages/student/SubmissionSuccessPage'
import TeamStatusPage from './pages/student/TeamStatusPage'

import AdminLoginPage from './pages/admin/AdminLoginPage'
import AdminDashboardPage from './pages/admin/AdminDashboardPage'
import AdminStudentsPage from './pages/admin/AdminStudentsPage'
import AdminUploadPage from './pages/admin/AdminUploadPage'
import AdminTeamsPage from './pages/admin/AdminTeamsPage'
import AdminTeamDetailsPage from './pages/admin/AdminTeamDetailsPage'
import AdminReportsPage from './pages/admin/AdminReportsPage'
import AdminServerPage from './pages/admin/AdminServerPage'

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
            </Route>

            <Route path="*" element={<Navigate to="/login" replace />} />
          </Routes>
        </TeamDraftProvider>
      </AuthProvider>
    </BrowserRouter>
  )
}
