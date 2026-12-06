import { UserPlus } from 'lucide-react'
import CodeVerify from '../../components/CodeVerify'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate } from 'react-router-dom'
import api from '../../api/client'
import { homeFor, useAuth } from '../../auth/AuthContext'
import CommunePicker from '../../components/CommunePicker'
import { Alert, Button, Card, Field, Input } from '../../components/ui'
import { apiError } from '../../utils/format'

export default function Register() {
  const { t, i18n } = useTranslation()
  const { login } = useAuth()
  const navigate = useNavigate()
  const [form, setForm] = useState({
    first_name: '', last_name: '', nin: '', birth_date: '', phone: '', email: '', password: '', password2: '', commune: '', consent: false,
  })
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const [done, setDone] = useState(false)
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.type === 'checkbox' ? e.target.checked : e.target.value })

  const submit = async (e) => {
    e.preventDefault()
    setError('')
    if (!/^\d{18}$/.test(form.nin)) return setError(t('errors.nin_format'))
    if (form.password !== form.password2) return setError(t('errors.password_mismatch'))
    setLoading(true)
    try {
      const { password2, ...payload } = form
      await api.post('/auth/register/', { ...payload, language: i18n.language })
      setDone(true)
    } catch (err) {
      setError(apiError(err, t))
    } finally {
      setLoading(false)
    }
  }

  // après le code, le citoyen est connecté directement : la vérification ne se fait qu'une fois
  const enter = async () => {
    const user = await login(form.email, form.password)
    navigate(homeFor(user))
  }

  if (done) return <CodeVerify initialEmail={form.email.toLowerCase()} onVerified={enter} />

  return (
    <div className="mx-auto max-w-2xl">
      <Card className="p-8">
        <div className="mb-6 flex items-center gap-3">
          <div className="rounded-2xl bg-brand-50 p-3 text-brand-700"><UserPlus className="size-7" /></div>
          <div>
            <h1 className="text-2xl font-bold">{t('auth.registerTitle')}</h1>
            <p className="text-slate-500">{t('auth.registerSubtitle')}</p>
          </div>
        </div>
        <form onSubmit={submit} className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label={t('fields.last_name')}><Input required value={form.last_name} onChange={set('last_name')} /></Field>
            <Field label={t('fields.first_name')}><Input required value={form.first_name} onChange={set('first_name')} /></Field>
            <Field label={t('fields.nin')} hint={t('auth.ninHint')}>
              <Input required inputMode="numeric" maxLength={18} value={form.nin} onChange={set('nin')} dir="ltr" />
            </Field>
            <Field label={t('fields.birth_date')}><Input type="date" required value={form.birth_date} onChange={set('birth_date')} /></Field>
            <Field label={t('fields.phone')}><Input type="tel" value={form.phone} onChange={set('phone')} dir="ltr" /></Field>
            <Field label={t('fields.email')}><Input type="email" required value={form.email} onChange={set('email')} dir="ltr" /></Field>
            <Field label={t('fields.password')} hint={t('auth.passwordHint')}>
              <Input type="password" required minLength={8} value={form.password} onChange={set('password')} dir="ltr" />
            </Field>
            <Field label={t('fields.password2')}><Input type="password" required value={form.password2} onChange={set('password2')} dir="ltr" /></Field>
          </div>
          <CommunePicker required value={form.commune} onChange={(v) => setForm((f) => ({ ...f, commune: v }))} />
          <label className="flex items-start gap-3 rounded-xl bg-slate-50 p-4 text-sm">
            <input type="checkbox" className="mt-1 size-4 accent-brand-600" checked={form.consent} onChange={set('consent')} required />
            <span>{t('auth.consent')}</span>
          </label>
          <Alert>{error}</Alert>
          <Button type="submit" loading={loading} className="w-full" size="lg">{t('auth.register')}</Button>
        </form>
        <p className="mt-6 text-center text-sm">
          {t('auth.haveAccount')} <Link to="/login" className="font-semibold text-brand-700 hover:underline">{t('auth.login')}</Link>
        </p>
      </Card>
    </div>
  )
}
