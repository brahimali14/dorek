import { UserCheck } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import api from '../../api/client'
import { Button, Card, Empty, PageTitle, Spinner } from '../../components/ui'
import { formatDateTime } from '../../utils/format'

export default function AdminSuspended() {
  const { t, i18n } = useTranslation()
  const [items, setItems] = useState(null)
  const load = () => api.get('/admin/suspended-users/').then(({ data }) => setItems(data))
  useEffect(() => { load() }, [])
  return (
    <div>
      <PageTitle title={t('nav.suspended')} subtitle={t('admin.suspendedHint')} />
      {!items ? <Spinner /> : items.length === 0 ? <Empty icon={UserCheck}>{t('admin.noSuspended')}</Empty> : (
        <div className="space-y-2">
          {items.map((u) => (
            <Card key={u.id} className="flex flex-wrap items-center justify-between gap-3 py-4">
              <div>
                <div className="font-bold">{u.last_name} {u.first_name} <span className="text-sm text-slate-500" dir="ltr">{u.email}</span></div>
                <div className="text-sm text-slate-500">{t('admin.suspendedUntil', { date: formatDateTime(u.suspended_until, i18n.language) })}</div>
              </div>
              <Button variant="secondary" onClick={() => api.post(`/admin/suspended-users/${u.id}/lift/`).then(load)}>{t('admin.lift')}</Button>
            </Card>
          ))}
        </div>
      )}
    </div>
  )
}
