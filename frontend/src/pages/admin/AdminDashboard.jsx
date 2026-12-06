import { CalendarCheck2, Clock3, Star, UserX } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import api from '../../api/client'
import { useAuth } from '../../auth/AuthContext'
import { Card, Field, Input, PageTitle, Select, Spinner, Stat } from '../../components/ui'
import { formatDate, isoDate, tr } from '../../utils/format'

export default function AdminDashboard() {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const today = new Date()
  const from = new Date(); from.setDate(today.getDate() - 30)
  const to = new Date(); to.setDate(today.getDate() + 30)
  const [filters, setFilters] = useState({ from: isoDate(from), to: isoDate(to), commune: '' })
  const [communes, setCommunes] = useState([])
  const [data, setData] = useState(null)

  const { user } = useAuth()
  const wilaya = user?.admin_wilaya
  // liste filtrée par l'API : un administrateur de wilaya ne reçoit que ses communes
  useEffect(() => { api.get('/admin/communes/').then(({ data }) => setCommunes(data.results || data)) }, [])
  useEffect(() => {
    setData(null)
    api.get('/admin/stats/', { params: { ...filters, commune: filters.commune || undefined } }).then(({ data }) => setData(data))
  }, [filters])

  const perDay = (data?.per_day || []).map((d) => ({ ...d, label: formatDate(d.date, lang, { day: '2-digit', month: '2-digit' }) }))
  const perProc = (data?.per_procedure || []).map((p) => ({
    name: `${t(`docsShort.${p.procedure__document_type__code}`)} · ${t(`requestTypes.${p.procedure__request_type}`)}`, total: p.total,
  }))
  const pct = (v) => (v === null || v === undefined ? '—' : `${Math.round(v * 100)} %`)

  return (
    <div className="space-y-6">
      <PageTitle title={t('admin.statsTitle')}
        subtitle={wilaya ? t('admin.wilayaScope', { name: tr(wilaya, 'name', lang) }) : t('admin.nationalScope')} />
      <Card className="grid gap-4 sm:grid-cols-3">
        <Field label={t('admin.from')}><Input type="date" value={filters.from} onChange={(e) => setFilters({ ...filters, from: e.target.value })} /></Field>
        <Field label={t('admin.to')}><Input type="date" value={filters.to} onChange={(e) => setFilters({ ...filters, to: e.target.value })} /></Field>
        <Field label={t('fields.commune')}>
          <Select value={filters.commune} onChange={(e) => setFilters({ ...filters, commune: e.target.value })}>
            <option value="">{t('admin.allCommunes')}</option>
            {communes.map((c) => <option key={c.id} value={c.id}>{tr(c, 'name', lang)}</option>)}
          </Select>
        </Field>
      </Card>
      {!data ? <Spinner /> : (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Stat icon={CalendarCheck2} label={t('admin.totalAppointments')} value={data.total} />
            <Stat icon={UserX} tone="red" label={t('admin.noShowRate')} value={pct(data.no_show_rate)} />
            <Stat icon={Clock3} tone="amber" label={t('admin.avgWait')} value={data.avg_wait_minutes !== null ? `${data.avg_wait_minutes} min` : '—'} />
            <Stat icon={Star} tone="sky" label={t('admin.avgRating', { n: data.ratings_count })} value={data.avg_rating ? data.avg_rating.toFixed(1) : '—'} />
          </div>
          <Card>
            <h2 className="mb-4 font-bold">{t('admin.perDay')}</h2>
            <div className="h-72" dir="ltr">
              <ResponsiveContainer>
                <LineChart data={perDay}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="label" fontSize={12} />
                  <YAxis allowDecimals={false} fontSize={12} />
                  <Tooltip />
                  <Legend />
                  <Line type="monotone" dataKey="total" name={t('admin.total')} stroke="#1f6f43" strokeWidth={2} dot={false} />
                  <Line type="monotone" dataKey="done" name={t('status.DONE')} stroke="#0284c7" strokeWidth={2} dot={false} />
                  <Line type="monotone" dataKey="no_show" name={t('status.NO_SHOW')} stroke="#d62828" strokeWidth={2} dot={false} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </Card>
          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <h2 className="mb-4 font-bold">{t('admin.perProcedure')}</h2>
              <div className="h-72" dir="ltr">
                <ResponsiveContainer>
                  <BarChart data={perProc} layout="vertical" margin={{ left: 40 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis type="number" allowDecimals={false} fontSize={12} />
                    <YAxis type="category" dataKey="name" width={150} fontSize={12} />
                    <Tooltip />
                    <Bar dataKey="total" name={t('admin.total')} fill="#2e8b57" radius={[0, 6, 6, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>
            <Card>
              <h2 className="mb-4 font-bold">{t('admin.byStatus')}</h2>
              <ul className="space-y-2">
                {Object.entries(data.by_status).map(([s, n]) => (
                  <li key={s} className="flex items-center gap-3">
                    <span className="w-36 text-sm">{t(`status.${s}`)}</span>
                    <div className="h-3 flex-1 overflow-hidden rounded-full bg-slate-100">
                      <div className="h-full bg-brand-500" style={{ width: `${(n / Math.max(1, data.total)) * 100}%` }} />
                    </div>
                    <span className="w-10 text-end font-bold">{n}</span>
                  </li>
                ))}
              </ul>
              <h3 className="mb-2 mt-6 font-bold">{t('admin.topCommunes')}</h3>
              <ul className="divide-y divide-slate-100 text-sm">
                {data.per_commune.map((c) => (
                  <li key={c.commune__id} className="flex justify-between py-2"><span>{c[`commune__name_${lang}`] || c.commune__name_fr}</span><span className="font-bold">{c.total}</span></li>
                ))}
              </ul>
              <p className="mt-4 text-sm text-slate-500">{t('admin.waitlistWaiting', { n: data.waitlist_waiting })} · {t('admin.avgService')} : {data.avg_service_minutes ?? '—'} min</p>
            </Card>
          </div>
        </>
      )}
    </div>
  )
}
