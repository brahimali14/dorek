import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import api from '../../api/client'
import { Button, Card, Input, PageTitle, Spinner } from '../../components/ui'
import { formatDateTime } from '../../utils/format'

const LIMIT = 50

export default function AdminAudit() {
  const { t, i18n } = useTranslation()
  const [filters, setFilters] = useState({ action: '', actor: '' })
  const [offset, setOffset] = useState(0)
  const [data, setData] = useState(null)

  useEffect(() => {
    setData(null)
    api.get('/admin/audit/', { params: { ...filters, limit: LIMIT, offset } }).then(({ data }) => setData(data))
  }, [filters, offset])

  return (
    <div>
      <PageTitle title={t('nav.audit')} subtitle={t('admin.auditHint')} />
      <div className="mb-4 grid max-w-2xl gap-3 sm:grid-cols-2">
        <Input placeholder={t('admin.filterAction')} value={filters.action} onChange={(e) => { setOffset(0); setFilters({ ...filters, action: e.target.value }) }} />
        <Input placeholder={t('admin.filterActor')} value={filters.actor} onChange={(e) => { setOffset(0); setFilters({ ...filters, actor: e.target.value }) }} />
      </div>
      <Card className="overflow-x-auto p-0">
        {!data ? <Spinner /> : (
          <table className="w-full text-sm">
            <thead className="bg-slate-50 text-xs uppercase text-slate-500">
              <tr>{['date', 'actor', 'action', 'object', 'ip'].map((k) => <th key={k} className="px-4 py-3 text-start">{t(`admin.audit.${k}`)}</th>)}</tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {data.results.map((r) => (
                <tr key={r.id}>
                  <td className="whitespace-nowrap px-4 py-2">{formatDateTime(r.created_at, i18n.language)}</td>
                  <td className="px-4 py-2" dir="ltr">{r.actor_email || t('admin.system')}</td>
                  <td className="px-4 py-2 font-mono text-xs">{r.action}</td>
                  <td className="px-4 py-2">{r.object_type} #{r.object_id}</td>
                  <td className="px-4 py-2 font-mono text-xs">{r.ip_address}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
      {data && (
        <div className="mt-4 flex items-center justify-between text-sm text-slate-500">
          <span>{t('admin.results', { n: data.count })}</span>
          <div className="flex gap-2">
            <Button size="sm" variant="secondary" disabled={offset === 0} onClick={() => setOffset(offset - LIMIT)}>{t('common.previous')}</Button>
            <Button size="sm" variant="secondary" disabled={offset + LIMIT >= data.count} onClick={() => setOffset(offset + LIMIT)}>{t('common.next')}</Button>
          </div>
        </div>
      )}
    </div>
  )
}
