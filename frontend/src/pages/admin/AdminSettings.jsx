import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import api from '../../api/client'
import { Alert, Button, Card, Field, Input, PageTitle, Spinner } from '../../components/ui'
import { apiError } from '../../utils/format'

const KEYS = [
  'booking_min_days', 'booking_max_days', 'cancel_min_hours', 'checkin_before_minutes', 'checkin_after_minutes',
  'no_show_limit', 'no_show_window_days', 'suspension_days', 'waitlist_offer_hours', 'priority_every', 'priority_age',
  'reminder_hours', 'expiry_alert_days',
]

export default function AdminSettings() {
  const { t } = useTranslation()
  const [form, setForm] = useState(null)
  const [msg, setMsg] = useState(null)
  useEffect(() => { api.get('/admin/settings/').then(({ data }) => setForm(data)) }, [])
  if (!form) return <Spinner />
  return (
    <div className="mx-auto max-w-4xl">
      <PageTitle title={t('nav.settings')} subtitle={t('admin.settingsHint')} />
      <Card>
        <form className="space-y-6" onSubmit={async (e) => {
          e.preventDefault(); setMsg(null)
          try { const { data } = await api.put('/admin/settings/', form); setForm(data); setMsg({ kind: 'success', text: t('common.saved') }) } catch (err) { setMsg({ kind: 'error', text: apiError(err, t) }) }
        }}>
          <div className="grid gap-4 sm:grid-cols-2">
            {KEYS.map((k) => (
              <Field key={k} label={t(`settings.${k}`)}>
                <Input type="number" min={0} required value={form[k]} onChange={(e) => setForm({ ...form, [k]: Number(e.target.value) })} />
              </Field>
            ))}
          </div>
          {msg && <Alert kind={msg.kind}>{msg.text}</Alert>}
          <Button type="submit">{t('common.save')}</Button>
        </form>
      </Card>
    </div>
  )
}
