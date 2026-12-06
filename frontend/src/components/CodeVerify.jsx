import { CheckCircle2, MailCheck } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import api from '../api/client'
import { apiError } from '../utils/format'
import { Alert, Button, Card, Field, Input } from './ui'

/** Saisie du code de vérification à 6 chiffres reçu par e-mail. */
export default function CodeVerify({ initialEmail = '', onVerified, sendOnMount = false }) {
  const { t } = useTranslation()
  const [email, setEmail] = useState(initialEmail)
  const [code, setCode] = useState('')
  const [msg, setMsg] = useState(null)
  const [loading, setLoading] = useState(false)
  const [done, setDone] = useState(false)
  const sent = useRef(false)

  // aucun code n'a encore été envoyé dans ce cas (session déjà ouverte) : on l'envoie à l'affichage
  useEffect(() => {
    if (!sendOnMount || sent.current || !initialEmail) return
    sent.current = true
    api.post('/auth/resend-verification/', { email: initialEmail }).catch(() => {})
  }, [sendOnMount, initialEmail])

  const verify = async (e) => {
    e.preventDefault()
    setLoading(true); setMsg(null)
    try {
      await api.post('/auth/verify-email/', { email, code })
      if (onVerified) return await onVerified() // connexion directe, sans repasser par la page de connexion
      setDone(true)
    } catch (err) {
      setMsg({ kind: 'error', text: apiError(err, t) })
    } finally {
      setLoading(false)
    }
  }

  const resend = async () => {
    setMsg(null)
    await api.post('/auth/resend-verification/', { email }).catch(() => {})
    setCode('')
    setMsg({ kind: 'success', text: t('auth.codeResent') })
  }

  if (done) {
    return (
      <Card className="mx-auto max-w-lg p-10 text-center">
        <CheckCircle2 className="mx-auto mb-4 size-14 text-brand-600" />
        <h1 className="text-2xl font-bold">{t('auth.verified')}</h1>
        <Link to="/login" className="mt-6 inline-block rounded-xl bg-brand-600 px-6 py-3 font-bold text-white">{t('auth.login')}</Link>
      </Card>
    )
  }

  return (
    <Card className="mx-auto max-w-lg p-8">
      <div className="mb-6 text-center">
        <MailCheck className="mx-auto mb-3 size-14 text-brand-600" />
        <h1 className="text-2xl font-bold">{t('auth.codeTitle')}</h1>
        <p className="mt-2 text-slate-600">{t('auth.codeText', { email: email || '…' })}</p>
      </div>
      <form onSubmit={verify} className="space-y-4">
        {!initialEmail && (
          <Field label={t('fields.email')}><Input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} dir="ltr" /></Field>
        )}
        <Field label={t('auth.codeLabel')}>
          <Input required inputMode="numeric" autoComplete="one-time-code" maxLength={6} pattern="\d{6}" autoFocus
            value={code} onChange={(e) => setCode(e.target.value.replace(/\D/g, ''))} dir="ltr"
            className="text-center font-mono text-3xl tracking-[0.5em]" placeholder="••••••" />
        </Field>
        {msg && <Alert kind={msg.kind}>{msg.text}</Alert>}
        <Button type="submit" size="lg" className="w-full" loading={loading} disabled={code.length !== 6}>{t('auth.verify')}</Button>
      </form>
      <button type="button" onClick={resend} disabled={!email} className="mt-4 w-full text-center text-sm font-semibold text-brand-700 hover:underline">
        {t('auth.resendCode')}
      </button>
    </Card>
  )
}
