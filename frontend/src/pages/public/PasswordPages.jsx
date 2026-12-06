import { KeyRound } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useSearchParams } from 'react-router-dom'
import api from '../../api/client'
import { Alert, Button, Card, Field, Input } from '../../components/ui'
import { apiError } from '../../utils/format'

function Shell({ title, children }) {
  return (
    <Card className="mx-auto max-w-md p-8">
      <div className="mb-6 text-center">
        <div className="mx-auto mb-3 inline-flex rounded-2xl bg-brand-50 p-3 text-brand-700"><KeyRound className="size-7" /></div>
        <h1 className="text-2xl font-bold">{title}</h1>
      </div>
      {children}
    </Card>
  )
}

export function ForgotPassword() {
  const { t } = useTranslation()
  const [email, setEmail] = useState('')
  const [sent, setSent] = useState(false)
  const [loading, setLoading] = useState(false)
  return (
    <Shell title={t('auth.forgotTitle')}>
      {sent ? <Alert kind="success">{t('auth.resetSent')}</Alert> : (
        <form className="space-y-4" onSubmit={async (e) => {
          e.preventDefault(); setLoading(true)
          await api.post('/auth/password-reset/', { email }).finally(() => setLoading(false))
          setSent(true)
        }}>
          <Field label={t('fields.email')}><Input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} dir="ltr" /></Field>
          <Button type="submit" loading={loading} className="w-full">{t('auth.sendLink')}</Button>
        </form>
      )}
    </Shell>
  )
}

export function ResetPassword() {
  const { t } = useTranslation()
  const [params] = useSearchParams()
  const [password, setPassword] = useState('')
  const [done, setDone] = useState(false)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  return (
    <Shell title={t('auth.resetTitle')}>
      {done ? (
        <div className="text-center">
          <Alert kind="success">{t('auth.resetDone')}</Alert>
          <Link to="/login" className="mt-4 inline-block font-semibold text-brand-700">{t('auth.login')}</Link>
        </div>
      ) : (
        <form className="space-y-4" onSubmit={async (e) => {
          e.preventDefault(); setLoading(true); setError('')
          try {
            await api.post('/auth/password-reset/confirm/', { uid: params.get('uid'), token: params.get('token'), password })
            setDone(true)
          } catch (err) { setError(apiError(err, t)) } finally { setLoading(false) }
        }}>
          <Field label={t('fields.password')} hint={t('auth.passwordHint')}>
            <Input type="password" required minLength={8} value={password} onChange={(e) => setPassword(e.target.value)} dir="ltr" />
          </Field>
          <Alert>{error}</Alert>
          <Button type="submit" loading={loading} className="w-full">{t('auth.savePassword')}</Button>
        </form>
      )}
    </Shell>
  )
}
