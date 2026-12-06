import { LogIn } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { homeFor, useAuth } from '../../auth/AuthContext'
import CodeVerify from '../../components/CodeVerify'
import { Alert, Button, Card, Field, Input } from '../../components/ui'
import { apiError } from '../../utils/format'

export default function Login() {
  const { t } = useTranslation()
  const { login } = useAuth()
  const navigate = useNavigate()
  const [params] = useSearchParams()
  const [form, setForm] = useState({ email: '', password: '' })
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const [needsCode, setNeedsCode] = useState(false)

  const signIn = async () => {
    const user = await login(form.email, form.password)
    const next = params.get('next')
    navigate(next && next.startsWith(homeFor(user)) ? next : homeFor(user))
  }

  const submit = async (e) => {
    e.preventDefault()
    setLoading(true)
    setError('')
    try {
      await signIn()
    } catch (err) {
      // compte jamais vérifié : on demande le code une seule fois, puis on entre directement
      if (err.response?.data?.code === 'email_not_verified') setNeedsCode(true)
      else setError(err.response?.status === 401 ? t('errors.bad_credentials') : apiError(err, t))
    } finally {
      setLoading(false)
    }
  }

  if (needsCode) return <CodeVerify initialEmail={form.email.toLowerCase()} onVerified={signIn} />

  return (
    <div className="mx-auto max-w-md">
      <Card className="p-8">
        <div className="mb-6 text-center">
          <div className="mx-auto mb-3 inline-flex rounded-2xl bg-brand-50 p-3 text-brand-700"><LogIn className="size-7" /></div>
          <h1 className="text-2xl font-bold">{t('auth.loginTitle')}</h1>
          <p className="text-slate-500">{t('auth.loginSubtitle')}</p>
        </div>
        <form onSubmit={submit} className="space-y-4">
          <Field label={t('fields.email')}>
            <Input type="email" required autoComplete="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} dir="ltr" />
          </Field>
          <Field label={t('fields.password')}>
            <Input type="password" required autoComplete="current-password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} dir="ltr" />
          </Field>
          <Alert>{error}</Alert>
          <Button type="submit" loading={loading} className="w-full" size="lg">{t('auth.login')}</Button>
        </form>
        <div className="mt-6 flex justify-between text-sm">
          <Link to="/forgot-password" className="text-brand-700 hover:underline">{t('auth.forgot')}</Link>
          <Link to="/register" className="font-semibold text-brand-700 hover:underline">{t('auth.noAccount')}</Link>
        </div>
        <Link to="/verify-email" className="mt-3 block text-center text-sm text-slate-500 hover:text-brand-700 hover:underline">{t('auth.haveCode')}</Link>
      </Card>
    </div>
  )
}
