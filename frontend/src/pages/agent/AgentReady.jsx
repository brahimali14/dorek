import { PackageCheck } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import api from '../../api/client'
import { Alert, Button, Card, Empty, Input, PageTitle, Spinner } from '../../components/ui'
import { apiError, formatShortDate, tr } from '../../utils/format'

/** Document arrivé à l'APC : l'agent saisit son numéro, il est enregistré au nom du demandeur et le citoyen est prévenu. */
export default function AgentReady() {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const [items, setItems] = useState(null)
  const [numbers, setNumbers] = useState({})
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(null)
  const load = () => api.get('/agent/appointments/ready-candidates/').then(({ data }) => setItems(data))
  useEffect(() => { load() }, [])

  const markReady = async (a) => {
    setError(''); setBusy(a.id)
    try {
      await api.post(`/agent/appointments/${a.id}/ready/`, { number: numbers[a.id] || '' })
      load()
    } catch (err) { setError(apiError(err, t)) } finally { setBusy(null) }
  }

  return (
    <div>
      <PageTitle title={t('agent.readyTitle')} subtitle={t('agent.readySubtitle')} />
      <Alert className="mb-4">{error}</Alert>
      {!items ? <Spinner /> : items.length === 0 ? <Empty icon={PackageCheck}>{t('agent.noReady')}</Empty> : (
        <div className="space-y-2">
          {items.map((a) => (
            <Card key={a.id} className="flex flex-wrap items-center gap-4 py-4">
              <div className="min-w-60 flex-1">
                <div className="font-bold">{a.applicant.last_name} {a.applicant.first_name} <span className="font-mono text-sm text-slate-500" dir="ltr">{a.code}</span></div>
                <div className="text-sm text-slate-500">{tr(a.procedure_detail.document_type, 'name', lang)} · {t(`requestTypes.${a.procedure_detail.request_type}`)} · {t('agent.depositedOn', { date: formatShortDate(a.date, lang) })}</div>
              </div>
              <form className="flex items-center gap-2" onSubmit={(e) => { e.preventDefault(); markReady(a) }}>
                <Input required placeholder={t('agent.documentNumber')} value={numbers[a.id] || ''} dir="ltr" className="w-48 font-mono placeholder:font-sans"
                  onChange={(e) => setNumbers({ ...numbers, [a.id]: e.target.value.toUpperCase() })} />
                <Button type="submit" loading={busy === a.id}><PackageCheck className="size-4" /> {t('agent.markReady')}</Button>
              </form>
            </Card>
          ))}
        </div>
      )}
    </div>
  )
}
