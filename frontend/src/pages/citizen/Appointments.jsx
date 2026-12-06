import { CalendarX2, Hourglass } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import api from '../../api/client'
import AppointmentCard from '../../components/AppointmentCard'
import { Badge, Button, Card, Empty, PageTitle, Spinner, cx } from '../../components/ui'
import { formatDate, tr } from '../../utils/format'

export default function Appointments() {
  const { t, i18n } = useTranslation()
  const [scope, setScope] = useState('upcoming')
  const [items, setItems] = useState(null)
  const [waitlist, setWaitlist] = useState([])

  const loadWaitlist = () => api.get('/waitlist/').then(({ data }) => setWaitlist(data.filter((w) => ['WAITING', 'NOTIFIED'].includes(w.status))))
  useEffect(() => { setItems(null); api.get('/appointments/', { params: { scope } }).then(({ data }) => setItems(data)) }, [scope])
  useEffect(() => { loadWaitlist() }, [])

  return (
    <div>
      <PageTitle title={t('nav.appointments')} />
      <div className="mb-5 inline-flex rounded-xl bg-slate-100 p-1">
        {['upcoming', 'past'].map((s) => (
          <button key={s} onClick={() => setScope(s)} className={cx('rounded-lg px-4 py-2 text-sm font-semibold', scope === s ? 'bg-white shadow' : 'text-slate-600')}>
            {t(`appointments.${s}`)}
          </button>
        ))}
      </div>
      {!items ? <Spinner /> : items.length === 0 ? <Empty icon={CalendarX2}>{t('appointments.none')}</Empty> : (
        <div className="space-y-3">{items.map((a) => <AppointmentCard key={a.id} appt={a} />)}</div>
      )}

      {waitlist.length > 0 && (
        <div className="mt-10">
          <h2 className="mb-3 flex items-center gap-2 text-xl font-bold"><Hourglass className="size-5" /> {t('appointments.waitlist')}</h2>
          <div className="space-y-2">
            {waitlist.map((w) => (
              <Card key={w.id} className="flex flex-wrap items-center justify-between gap-3 py-4">
                <div>
                  <span className="font-bold">{tr(w.procedure_detail.document_type, 'name', i18n.language)}</span>
                  <span className="text-slate-500"> · {tr(w.commune_detail, 'name', i18n.language)} · {formatDate(w.desired_date, i18n.language)}</span>
                </div>
                <div className="flex items-center gap-2">
                  <Badge color={w.status === 'NOTIFIED' ? 'green' : 'amber'}>{t(`waitlist.${w.status}`)}</Badge>
                  <Button size="sm" variant="ghost" onClick={() => api.delete(`/waitlist/${w.id}/`).then(loadWaitlist)}>{t('appointments.leave')}</Button>
                </div>
              </Card>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
