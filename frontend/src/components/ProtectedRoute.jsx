import { Navigate, Outlet, useLocation } from 'react-router-dom'
import { homeFor, useAuth } from '../auth/AuthContext'
import CodeVerify from './CodeVerify'
import { Spinner } from './ui'

/** Pages du référentiel national (procédures, pièces, paramètres) : fermées à un administrateur de wilaya. */
export function NationalAdminOnly() {
  const { user } = useAuth()
  return user?.admin_wilaya ? <Navigate to="/admin" replace /> : <Outlet />
}

export default function ProtectedRoute({ role }) {
  const { user, loading, loadMe } = useAuth()
  const location = useLocation()
  if (loading) return <Spinner />
  if (!user) return <Navigate to={`/login?next=${encodeURIComponent(location.pathname + location.search)}`} replace />
  if (role && user.role !== role) return <Navigate to={homeFor(user)} replace />
  // session ouverte avant la vérification : on demande le code une seule fois, puis on continue
  if (!user.email_verified) return <CodeVerify initialEmail={user.email} sendOnMount onVerified={loadMe} />
  return <Outlet />
}
