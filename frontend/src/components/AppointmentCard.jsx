import { CalendarClock, MapPin } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { formatDate, hhmm, tr } from '../utils/format'
import DocIcon from './DocIcon'
import { DocumentStageBadge, StatusBadge } from './ui'

export default function AppointmentCard({ appt }) {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const dt = appt.procedure_detail.document_type
  return (
    <Link to={`/citizen/appointments/${appt.id}`} className="flex items-center gap-4 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm transition hover:border-brand-300 hover:shadow">
      <div className="rounded-xl bg-brand-50 p-3 text-brand-700"><DocIcon code={dt.code} /></div>
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-2">
          <span className="font-bold">{tr(dt, 'name', lang)}</span>
          <span className="text-sm text-slate-500">· {t(`requestTypes.${appt.procedure_detail.request_type}`)}</span>
          {appt.dependent_detail && <span className="text-sm text-violet-700">· {appt.dependent_detail.first_name}</span>}
        </div>
        <div className="mt-1 flex flex-wrap gap-x-4 gap-y-1 text-sm text-slate-600">
          <span className="inline-flex items-center gap-1"><CalendarClock className="size-4" /> {formatDate(appt.date, lang)} · {hhmm(appt.start_time)}</span>
          <span className="inline-flex items-center gap-1"><MapPin className="size-4" /> {tr(appt.commune_detail, 'name', lang)} · {t('ticket.counter', { n: appt.guichet_number })}</span>
        </div>
      </div>
      <div className="flex flex-col items-end gap-1">
        <StatusBadge status={appt.status} />
        <DocumentStageBadge appt={appt} />
        <span className="font-mono text-xs text-slate-500" dir="ltr">{appt.code}</span>
      </div>
    </Link>
  )
}
