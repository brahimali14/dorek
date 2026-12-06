import { Download, ShieldAlert, UserCog } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate } from 'react-router-dom'
import api, { downloadFile } from '../../api/client'
import { useAuth } from '../../auth/AuthContext'
import CommunePicker from '../../components/CommunePicker'
import { Alert, Button, Card, Field, Input, Modal, PageTitle } from '../../components/ui'
import { apiError, formatShortDate } from '../../utils/format'

export default function Profile() {
  const { t, i18n } = useTranslation()
  const { user, setUser, logout } = useAuth()
  const navigate = useNavigate()
  const [form, setForm] = useState({ phone: user.phone, commune: user.commune, priority_declared: user.priority_declared })
  const [msg, setMsg] = useState(null)
  const [confirmDelete, setConfirmDelete] = useState(false)

  const save = async (e) => {
    e.preventDefault(); setMsg(null)
    try { const { data } = await api.patch('/auth/me/', form); setUser(data); setMsg({ kind: 'success', text: t('common.saved') }) } catch (err) { setMsg({ kind: 'error', text: apiError(err, t) }) }
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <PageTitle title={t('profile.title')} />
      <Card>
        <h2 className="mb-4 flex items-center gap-2 font-bold"><UserCog className="size-5" /> {t('profile.identity')}</h2>
        <dl className="grid gap-3 text-sm sm:grid-cols-2">
          <div><dt className="text-slate-500">{t('fields.last_name')} / {t('fields.first_name')}</dt><dd className="font-semibold">{user.last_name} {user.first_name}</dd></div>
          <div><dt className="text-slate-500">{t('fields.nin')}</dt><dd className="font-mono font-semibold" dir="ltr">{user.nin}</dd></div>
          <div><dt className="text-slate-500">{t('fields.birth_date')}</dt><dd className="font-semibold">{formatShortDate(user.birth_date, i18n.language)}</dd></div>
          <div><dt className="text-slate-500">{t('fields.email')}</dt><dd className="font-semibold" dir="ltr">{user.email}</dd></div>
        </dl>
        <p className="mt-3 text-xs text-slate-500">{t('profile.identityHint')}</p>
      </Card>
      <Card>
        <form onSubmit={save} className="space-y-4">
          <Field label={t('fields.phone')}><Input value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} dir="ltr" /></Field>
          <CommunePicker value={form.commune} onChange={(v) => setForm((f) => ({ ...f, commune: v }))} initialWilaya={user.commune_detail?.wilaya} />
          <label className="flex items-start gap-3 rounded-xl bg-slate-50 p-4 text-sm">
            <input type="checkbox" className="mt-1 accent-brand-600" checked={form.priority_declared} onChange={(e) => setForm({ ...form, priority_declared: e.target.checked })} />
            <span>{t('profile.priority')}</span>
          </label>
          {msg && <Alert kind={msg.kind}>{msg.text}</Alert>}
          <Button type="submit">{t('common.save')}</Button>
        </form>
      </Card>
      <Card>
        <h2 className="mb-2 flex items-center gap-2 font-bold"><ShieldAlert className="size-5" /> {t('profile.privacy')}</h2>
        <p className="mb-4 text-sm text-slate-600">{t('profile.privacyText')}</p>
        <div className="flex flex-wrap gap-2">
          <Button variant="secondary" onClick={() => downloadFile('/auth/me/export/', 'mes-donnees-dorek.json')}><Download className="size-4" /> {t('profile.export')}</Button>
          <Button variant="danger" onClick={() => setConfirmDelete(true)}>{t('profile.delete')}</Button>
        </div>
      </Card>
      <Modal open={confirmDelete} onClose={() => setConfirmDelete(false)} title={t('profile.delete')}>
        <p className="mb-6 text-slate-600">{t('profile.deleteConfirm')}</p>
        <div className="flex justify-end gap-2">
          <Button variant="ghost" onClick={() => setConfirmDelete(false)}>{t('common.cancel')}</Button>
          <Button variant="danger" onClick={async () => { await api.delete('/auth/me/'); logout(); navigate('/') }}>{t('profile.delete')}</Button>
        </div>
      </Modal>
    </div>
  )
}
