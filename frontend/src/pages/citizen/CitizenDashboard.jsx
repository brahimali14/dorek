import { AlertTriangle, CalendarPlus, FileText, Users } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import api from '../../api/client'
import { useAuth } from '../../auth/AuthContext'
import AppointmentCard from '../../components/AppointmentCard'
import { Alert, Card, Empty, PageTitle, Spinner } from '../../components/ui'
import { formatShortDate, tr } from '../../utils/format'

export default function CitizenDashboard() {
  const { t, i18n } = useTranslation()
  const { user } = useAuth()
  const [appts, setAppts] = useState(null)
  const [docs, setDocs] = useState([])

  useEffect(() => {
    api.get('/appointments/', { params: { scope: 'upcoming' } }).then(({ data }) => setAppts(data))
    api.get('/my-documents/').then(({ data }) => setDocs(data))
  }, [])

  const alerts = docs.filter((d) => d.state !== 'VALID')
  return (
    <div>
      <PageTitle title={t('dashboard.hello', { name: user.first_name })} subtitle={t('dashboard.subtitle')} />
      {user.is_suspended && <Alert kind="warning" className="mb-4">{t('errors.account_suspended', { until: user.suspended_until?.slice(0, 10) })}</Alert>}

      <div className="mb-8 grid gap-4 md:grid-cols-3">
        <Link to="/citizen/book" className="flex items-center gap-4 rounded-2xl bg-brand-600 p-6 text-white shadow transition hover:bg-brand-700">
          <CalendarPlus className="size-9" />
          <div><div className="text-lg font-bold">{t('nav.book')}</div><div className="text-sm text-white/80">{t('dashboard.bookHint')}</div></div>
        </Link>
        <Link to="/citizen/children" className="flex items-center gap-4 rounded-2xl bg-white p-6 shadow-sm ring-1 ring-slate-200 hover:ring-brand-300">
          <Users className="size-9 text-violet-600" />
          <div><div className="text-lg font-bold">{t('nav.children')}</div><div className="text-sm text-slate-500">{t('dashboard.childrenHint')}</div></div>
        </Link>
        <Link to="/citizen/documents" className="flex items-center gap-4 rounded-2xl bg-white p-6 shadow-sm ring-1 ring-slate-200 hover:ring-brand-300">
          <FileText className="size-9 text-sky-600" />
          <div><div className="text-lg font-bold">{t('nav.documents')}</div><div className="text-sm text-slate-500">{t('dashboard.docsHint')}</div></div>
        </Link>
      </div>

      {alerts.length > 0 && (
        <Card className="mb-8 border-amber-200 bg-amber-50">
          <h2 className="mb-3 flex items-center gap-2 font-bold text-amber-900"><AlertTriangle className="size-5" /> {t('dashboard.expiring')}</h2>
          <ul className="space-y-2">
            {alerts.map((d) => (
              <li key={d.id} className="flex flex-wrap items-center justify-between gap-2 text-amber-900">
                <span>{tr(d.document_type_detail, 'name', i18n.language)} · {t(`docState.${d.state}`)} ({formatShortDate(d.expiry_date, i18n.language)})</span>
                <Link to="/citizen/book" className="font-semibold underline">{t('dashboard.renewNow')}</Link>
              </li>
            ))}
          </ul>
        </Card>
      )}

      <h2 className="mb-4 text-xl font-bold">{t('dashboard.upcoming')}</h2>
      {!appts ? <Spinner /> : appts.length === 0 ? (
        <Empty icon={CalendarPlus} action={<Link to="/citizen/book" className="font-semibold text-brand-700">{t('nav.book')}</Link>}>{t('dashboard.noUpcoming')}</Empty>
      ) : (
        <div className="space-y-3">{appts.map((a) => <AppointmentCard key={a.id} appt={a} />)}</div>
      )}
    </div>
  )
}
