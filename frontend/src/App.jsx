import { Navigate, Route, Routes } from 'react-router-dom'
import Layout from './components/Layout'
import ProtectedRoute, { NationalAdminOnly } from './components/ProtectedRoute'
import AdminAudit from './pages/admin/AdminAudit'
import AdminDashboard from './pages/admin/AdminDashboard'
import { AdminAgents, AdminProcedures, AdminRules, AdminTerritory } from './pages/admin/AdminResources'
import AdminSettings from './pages/admin/AdminSettings'
import AdminSuspended from './pages/admin/AdminSuspended'
import AgentChildren from './pages/agent/AgentChildren'
import AgentCounter from './pages/agent/AgentCounter'
import AgentReady from './pages/agent/AgentReady'
import AppointmentDetail from './pages/citizen/AppointmentDetail'
import Appointments from './pages/citizen/Appointments'
import BookingWizard from './pages/citizen/BookingWizard'
import Children from './pages/citizen/Children'
import CitizenDashboard from './pages/citizen/CitizenDashboard'
import Documents from './pages/citizen/Documents'
import Notifications from './pages/citizen/Notifications'
import Profile from './pages/citizen/Profile'
import Display from './pages/public/Display'
import { ForgotPassword, ResetPassword } from './pages/public/PasswordPages'
import Guide from './pages/public/Guide'
import Home from './pages/public/Home'
import Login from './pages/public/Login'
import Register from './pages/public/Register'
import VerifyEmail from './pages/public/VerifyEmail'

export default function App() {
  return (
    <Routes>
      <Route path="/display/:communeId" element={<Display />} />
      <Route element={<Layout />}>
        <Route index element={<Home />} />
        <Route path="guide" element={<Guide />} />
        <Route path="login" element={<Login />} />
        <Route path="register" element={<Register />} />
        <Route path="verify-email" element={<VerifyEmail />} />
        <Route path="forgot-password" element={<ForgotPassword />} />
        <Route path="reset-password" element={<ResetPassword />} />

        <Route path="citizen" element={<ProtectedRoute role="CITIZEN" />}>
          <Route index element={<CitizenDashboard />} />
          <Route path="book" element={<BookingWizard />} />
          <Route path="appointments" element={<Appointments />} />
          <Route path="appointments/:id" element={<AppointmentDetail />} />
          <Route path="children" element={<Children />} />
          <Route path="documents" element={<Documents />} />
          <Route path="notifications" element={<Notifications />} />
          <Route path="profile" element={<Profile />} />
        </Route>

        <Route path="agent" element={<ProtectedRoute role="AGENT" />}>
          <Route index element={<AgentCounter />} />
          <Route path="ready" element={<AgentReady />} />
          <Route path="citizens" element={<AgentChildren />} />
          <Route path="children" element={<Navigate to="/agent/citizens" replace />} />
        </Route>

        <Route path="admin" element={<ProtectedRoute role="ADMIN" />}>
          <Route index element={<AdminDashboard />} />
          <Route path="territory" element={<AdminTerritory />} />
          <Route path="agents" element={<AdminAgents />} />
          <Route path="suspended" element={<AdminSuspended />} />
          <Route path="audit" element={<AdminAudit />} />
          <Route element={<NationalAdminOnly />}>
            <Route path="procedures" element={<AdminProcedures />} />
            <Route path="rules" element={<AdminRules />} />
            <Route path="settings" element={<AdminSettings />} />
          </Route>
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  )
}
