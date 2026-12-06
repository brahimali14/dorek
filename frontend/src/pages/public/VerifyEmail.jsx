import { CheckCircle2, XCircle } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useSearchParams } from 'react-router-dom'
import api from '../../api/client'
import CodeVerify from '../../components/CodeVerify'
import { Alert, Button, Card, Field, Input, Spinner } from '../../components/ui'
import { apiError } from '../../utils/format'

export default function VerifyEmail() {
  const { t } = useTranslation()
  const [params] = useSearchParams()
  const [state, setState] = useState('loading')
  const [error, setError] = useState('')
  const [email, setEmail] = useState('')
  const [sent, setSent] = useState(false)
  const once = useRef(false)

  const token = params.get('token')
  useEffect(() => {
    if (once.current || !token) return
    once.current = true
    api.post('/auth/verify-email/', { token })
      .then(() => setState('ok'))
      .catch((err) => { setError(apiError(err, t)); setState('error') })
  }, [token, t])

  if (!token) return <CodeVerify initialEmail={params.get('email') || ''} />
  if (state === 'loading') return <Spinner />
  return (
    <Card className="mx-auto max-w-lg p-10 text-center">
      {state === 'ok' ? (
        <>
          <CheckCircle2 className="mx-auto mb-4 size-14 text-brand-600" />
          <h1 className="text-2xl font-bold">{t('auth.verified')}</h1>
          <Link to="/login" className="mt-6 inline-block rounded-xl bg-brand-600 px-6 py-3 font-bold text-white">{t('auth.login')}</Link>
        </>
      ) : (
        <>
          <XCircle className="mx-auto mb-4 size-14 text-alert-500" />
          <Alert>{error}</Alert>
          <form className="mt-6 space-y-3 text-start" onSubmit={async (e) => {
            e.preventDefault()
            await api.post('/auth/resend-verification/', { email })
            setSent(true)
          }}>
            <Field label={t('fields.email')}><Input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} dir="ltr" /></Field>
            <Button type="submit" className="w-full">{t('auth.resend')}</Button>
            {sent && <Alert kind="success">{t('auth.resent')}</Alert>}
          </form>
        </>
      )}
    </Card>
  )
}
