import { Camera, CameraOff, CheckCircle2, Megaphone, RefreshCw, ScanLine, ShieldCheck, UserRound, XCircle } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import api from '../../api/client'
import DocIcon from '../../components/DocIcon'
import QrScanner from '../../components/QrScanner'
import { Alert, Badge, Button, Card, Empty, Field, Input, PageTitle, Spinner, StatusBadge, Textarea, cx } from '../../components/ui'
import { apiError, formatShortDate, hhmm, tr } from '../../utils/format'

function AppointmentPanel({ appt, onChange }) {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const [checked, setChecked] = useState({})
  const [note, setNote] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(null)
  useEffect(() => { setChecked({}); setNote(''); setError('') }, [appt.id])

  const act = async (name, body) => {
    setLoading(name); setError('')
    try { const { data } = await api.post(`/agent/appointments/${appt.id}/${name}/`, body); onChange(data) } catch (err) { setError(apiError(err, t)) } finally { setLoading(null) }
  }
  // seules les pièces obligatoires bloquent : l'agent les contrôle, le citoyen ne coche rien
  const checkedIds = appt.checklist.filter((c) => checked[c.id]).map((c) => c.id)
  const missing = appt.checklist.filter((c) => c.mandatory !== false && !checked[c.id]).map((c) => c.id)
  const a = appt.applicant
  const dt = appt.procedure_detail.document_type

  return (
    <Card className="space-y-5">
      <div className="flex items-start justify-between gap-3">
        <div>
          <div className="font-mono text-2xl font-extrabold" dir="ltr">{appt.code}</div>
          <div className="text-sm text-slate-500">{hhmm(appt.start_time)} · {t('ticket.counter', { n: appt.guichet_number })}</div>
        </div>
        <StatusBadge status={appt.status} />
      </div>

      <div className="flex items-center gap-3 rounded-xl bg-brand-50 p-4">
        <DocIcon code={dt.code} className="size-7 text-brand-700" />
        <div>
          <div className="font-bold">{tr(dt, 'name', lang)}</div>
          <div className="text-sm text-brand-800">{t(`requestTypes.${appt.procedure_detail.request_type}`)}{appt.renewal_reason && ` · ${t(`reasons.${appt.renewal_reason}`)}`}</div>
        </div>
      </div>

      <div className="grid gap-3 sm:grid-cols-2">
        <div className="rounded-xl border border-slate-200 p-4">
          <div className="mb-1 flex items-center gap-2 text-xs font-semibold uppercase text-slate-500"><UserRound className="size-4" /> {t('agent.applicant')}</div>
          <div className="font-bold">{a.last_name} {a.first_name}</div>
          <div className="font-mono text-sm" dir="ltr">{a.nin}</div>
          <div className="text-sm text-slate-500">{formatShortDate(a.birth_date, lang)} · {a.age} {t('agent.years')}</div>
          {a.is_minor && <Badge color="violet">{t('rules.ifMinor')}</Badge>}
        </div>
        {appt.guardian && (
          <div className="rounded-xl border border-violet-200 bg-violet-50 p-4">
            <div className="mb-1 text-xs font-semibold uppercase text-violet-700">{t('agent.guardian')}</div>
            <div className="font-bold">{appt.guardian.last_name} {appt.guardian.first_name}</div>
            <div className="font-mono text-sm" dir="ltr">{appt.guardian.nin}</div>
            <div className="text-sm text-violet-700">{appt.guardian.relation}</div>
          </div>
        )}
      </div>

      <div>
        <h3 className="mb-2 font-bold">{t('agent.checklist')}</h3>
        <ul className="space-y-2">
          {appt.checklist.map((c) => (
            <li key={c.id}>
              <label className={cx('flex items-center gap-3 rounded-xl border p-3', checked[c.id] ? 'border-brand-400 bg-brand-50' : 'border-slate-200',
                appt.status !== 'IN_SERVICE' && 'opacity-60')}>
                <input type="checkbox" className="size-5 accent-brand-600" disabled={appt.status !== 'IN_SERVICE'}
                  checked={!!checked[c.id]} onChange={(e) => setChecked({ ...checked, [c.id]: e.target.checked })} />
                <span className="flex-1">{tr(c, 'label', lang)}</span>
                {c.mandatory === false && <Badge>{t('book.optional')}</Badge>}
              </label>
            </li>
          ))}
        </ul>
      </div>

      {appt.status === 'IN_SERVICE' && <Field label={t('agent.note')}><Textarea value={note} onChange={(e) => setNote(e.target.value)} /></Field>}
      <Alert>{error}</Alert>

      <div className="flex flex-wrap gap-2">
        {appt.status === 'CHECKED_IN' && <Button size="lg" loading={loading === 'call'} onClick={() => act('call')}><Megaphone className="size-5" /> {t('agent.call')}</Button>}
        {appt.status === 'IN_SERVICE' && (
          <>
            <Button size="lg" disabled={missing.length > 0} loading={loading === 'complete'} onClick={() => act('complete', { note, checked: checkedIds })}>
              <CheckCircle2 className="size-5" /> {t('agent.complete')}
            </Button>
            <Button size="lg" variant="danger" disabled={missing.length === 0} loading={loading === 'incomplete'} onClick={() => act('incomplete', { missing, note })}>
              <XCircle className="size-5" /> {t('agent.incomplete', { n: missing.length })}
            </Button>
          </>
        )}
      </div>
      {appt.status === 'INCOMPLETE' && (
        <Alert kind="warning">{t('ticket.missing')} : {appt.missing_documents.map((m) => tr(m, 'label', lang)).join(', ')}</Alert>
      )}
    </Card>
  )
}

export default function AgentCounter() {
  const { t } = useTranslation()
  const [data, setData] = useState(null)
  const [selected, setSelected] = useState(null)
  const [code, setCode] = useState('')
  const [camera, setCamera] = useState(false)
  const [result, setResult] = useState(null)

  const load = useCallback(() => api.get('/agent/today/').then(({ data }) => setData(data)), [])
  useEffect(() => {
    load()
    const timer = setInterval(load, 15000)
    return () => clearInterval(timer)
  }, [load])

  const verify = useCallback(async (value) => {
    if (!value) return
    setResult(null)
    try {
      const { data } = await api.post('/agent/verify/', { value: value.trim() })
      setResult({ kind: 'success', text: t('agent.verified', { code: data.code }) })
      setSelected(data)
      setCode('')
      setCamera(false)
      load()
    } catch (err) {
      setResult({ kind: 'error', text: apiError(err, t) })
    }
  }, [load, t])

  const onChange = (appt) => { setSelected(appt); load() }
  const list = data?.appointments || []
  const current = (selected && list.find((a) => a.id === selected.id && a.status === selected.status)) || selected

  return (
    <div>
      <PageTitle title={t('agent.title')} subtitle={data && t('agent.subtitle', { commune: data.commune, n: data.guichet })}
        action={<Button variant="secondary" size="sm" onClick={load}><RefreshCw className="size-4" /> {t('common.refresh')}</Button>} />

      {data && (
        <div className="mb-6 grid grid-cols-2 gap-3 md:grid-cols-5">
          {['CONFIRMED', 'CHECKED_IN', 'IN_SERVICE', 'DONE', 'NO_SHOW'].map((s) => (
            <div key={s} className="rounded-xl bg-white p-3 text-center shadow-sm ring-1 ring-slate-200">
              <div className="text-2xl font-bold">{data.counts[s]}</div>
              <div className="text-xs text-slate-500">{t(`status.${s}`)}</div>
            </div>
          ))}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-[380px_1fr]">
        <div className="space-y-6">
          <Card>
            <h2 className="mb-3 flex items-center gap-2 font-bold"><ScanLine className="size-5" /> {t('agent.verifyTitle')}</h2>
            <Button variant={camera ? 'secondary' : 'dark'} className="mb-3 w-full" onClick={() => setCamera(!camera)}>
              {camera ? <><CameraOff className="size-4" /> {t('agent.stopCamera')}</> : <><Camera className="size-4" /> {t('agent.scan')}</>}
            </Button>
            {camera && <QrScanner onScan={verify} />}
            <form className="mt-3 flex gap-2" onSubmit={(e) => { e.preventDefault(); verify(code) }}>
              <Input placeholder="RDV-XXXX-XXXX" value={code} onChange={(e) => setCode(e.target.value.toUpperCase())} dir="ltr" className="font-mono" />
              <Button type="submit"><ShieldCheck className="size-4" /></Button>
            </form>
            {result && <Alert kind={result.kind} className="mt-3">{result.text}</Alert>}
          </Card>

          <Card className="p-0">
            <h2 className="border-b border-slate-100 px-5 py-4 font-bold">{t('agent.today')}</h2>
            {!data ? <Spinner /> : list.length === 0 ? <div className="p-5"><Empty>{t('agent.noneToday')}</Empty></div> : (
              <ul className="max-h-[60vh] divide-y divide-slate-100 overflow-y-auto">
                {list.map((a) => (
                  <li key={a.id}>
                    <button onClick={() => setSelected(a)} className={cx('flex w-full items-center gap-3 px-5 py-3 text-start hover:bg-slate-50', selected?.id === a.id && 'bg-brand-50')}>
                      <span className="w-12 font-mono font-bold">{hhmm(a.start_time)}</span>
                      <span className="min-w-0 flex-1">
                        <span className="block truncate font-semibold">{a.applicant.last_name} {a.applicant.first_name}</span>
                        <span className="block font-mono text-xs text-slate-500" dir="ltr">{a.code}</span>
                      </span>
                      <StatusBadge status={a.status} />
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </div>
        <div>{current ? <AppointmentPanel appt={current} onChange={onChange} /> : <Empty icon={ScanLine}>{t('agent.selectHint')}</Empty>}</div>
      </div>
    </div>
  )
}
