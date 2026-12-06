import { Bell } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import api from '../../api/client'
import { Button, Card, Empty, PageTitle, Spinner, cx } from '../../components/ui'
import { formatDateTime } from '../../utils/format'

export default function Notifications() {
  const { t, i18n } = useTranslation()
  const [items, setItems] = useState(null)
  const load = () => api.get('/notifications/').then(({ data }) => setItems(data))
  useEffect(() => { load() }, [])
  return (
    <div className="mx-auto max-w-3xl">
      <PageTitle title={t('notifications.title')} action={items?.some((n) => !n.read) && (
        <Button variant="secondary" size="sm" onClick={() => api.post('/notifications/mark-all-read/').then(load)}>{t('notifications.markRead')}</Button>
      )} />
      {!items ? <Spinner /> : items.length === 0 ? <Empty icon={Bell}>{t('notifications.none')}</Empty> : (
        <div className="space-y-3">
          {items.map((n) => (
            <Card key={n.id} className={cx(!n.read && 'border-brand-300 bg-brand-50/40')}>
              <div className="flex items-start justify-between gap-3">
                <h3 className="font-bold">{n.title}</h3>
                <span className="shrink-0 text-xs text-slate-500">{formatDateTime(n.created_at, i18n.language)}</span>
              </div>
              <p className="mt-2 whitespace-pre-line text-sm text-slate-600">{n.message}</p>
            </Card>
          ))}
        </div>
      )}
    </div>
  )
}
