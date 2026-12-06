import { ArrowLeft, ArrowRight, Baby, CalendarDays, Check, Clock, FileText, Home as HomeIcon, Info, MapPin, User } from 'lucide-react'
import { useEffect, useMemo, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate, useSearchParams } from 'react-router-dom'
import api from '../../api/client'
import { useAuth } from '../../auth/AuthContext'
import DocIcon from '../../components/DocIcon'
import { Alert, Badge, Button, Card, PageTitle, Spinner, cx } from '../../components/ui'
import { apiError, formatDate, tr } from '../../utils/format'

const REASONS = ['EXPIRATION', 'LOSS_THEFT', 'DAMAGED', 'CIVIL_STATUS', 'MINOR_19']
const STEPS = ['who', 'document', 'type', 'checklist', 'place', 'confirm']

function Choice({ selected, onClick, children, disabled }) {
  return (
    <button type="button" disabled={disabled} onClick={onClick}
      className={cx('flex w-full items-center gap-4 rounded-2xl border-2 bg-white p-5 text-start transition',
        selected ? 'border-brand-600 ring-4 ring-brand-100' : 'border-slate-200 hover:border-brand-300',
        disabled && 'cursor-not-allowed opacity-50')}>
      {children}
      {selected && <Check className="ms-auto size-6 shrink-0 text-brand-600" />}
    </button>
  )
}

export default function BookingWizard() {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const { user } = useAuth()
  const navigate = useNavigate()
  const [params] = useSearchParams()
  const [step, setStep] = useState(0)
  const [guide, setGuide] = useState(null)
  const [dependents, setDependents] = useState([])
  const [who, setWho] = useState(params.get('dependent') || 'me')
  const [docId, setDocId] = useState(null)
  const [procId, setProcId] = useState(null)
  const [reason, setReason] = useState(params.get('reason') || '')
  const [decision, setDecision] = useState(null)
  const [communes, setCommunes] = useState(null)
  const [communeId, setCommuneId] = useState(params.get('commune') ? Number(params.get('commune')) : null)
  const [days, setDays] = useState(null)
  const [date, setDate] = useState(params.get('date') || null)
  const [slots, setSlots] = useState(null)
  const [time, setTime] = useState(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const [waitlisted, setWaitlisted] = useState(false)
  const prefilled = useRef(false)

  const doc = guide?.find((d) => d.id === docId)
  const proc = doc?.procedures.find((p) => p.id === procId)
  const dependentId = who === 'me' ? null : Number(who)
  const applicant = who === 'me' ? user : dependents.find((d) => d.id === dependentId)
  const baseParams = useMemo(() => ({
    procedure: procId, ...(dependentId ? { dependent: dependentId } : {}), ...(reason && proc?.request_type === 'RENEWAL' ? { reason } : {}),
  }), [procId, dependentId, reason, proc])

  useEffect(() => {
    api.get('/guide/').then(({ data }) => setGuide(data))
    api.get('/dependents/').then(({ data }) => setDependents(data))
  }, [])

  // Lien depuis un e-mail (liste d'attente, expiration, document prêt) : on préremplit et on saute à la checklist.
  useEffect(() => {
    if (!guide || prefilled.current || !params.get('procedure')) return
    prefilled.current = true
    const pid = Number(params.get('procedure'))
    const d = guide.find((g) => g.procedures.some((p) => p.id === pid))
    if (!d) return
    setDocId(d.id)
    setProcId(pid)
    checkEligibility(pid, d.procedures.find((p) => p.id === pid).request_type)
  }, [guide]) // eslint-disable-line react-hooks/exhaustive-deps

  const checkEligibility = async (pid = procId, rt = proc?.request_type) => {
    setError('')
    setLoading(true)
    try {
      const payload = { procedure: pid, dependent: dependentId, reason: rt === 'RENEWAL' ? reason || null : null }
      const { data } = await api.post('/eligibility/', payload)
      setDecision(data)
      setStep(3)
    } catch (err) {
      setError(apiError(err, t))
    } finally {
      setLoading(false)
    }
  }

  // Étape 5 : communes, jours, créneaux
  useEffect(() => {
    if (step !== 4 || !procId) return
    api.get('/allowed-communes/', { params: { procedure: procId } }).then(({ data }) => {
      setCommunes(data)
      if (!communeId && data.length === 1) setCommuneId(data[0].id)
    })
  }, [step, procId]) // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (step !== 4 || !communeId) return
    setDays(null)
    api.get('/availability/days/', { params: { ...baseParams, commune: communeId } })
      .then(({ data }) => setDays(data))
      .catch((err) => setError(apiError(err, t)))
  }, [step, communeId, baseParams, t])

  useEffect(() => {
    if (step !== 4 || !communeId || !date) return
    setSlots(null)
    setTime(null)
    setWaitlisted(false)
    api.get('/availability/', { params: { ...baseParams, commune: communeId, date } })
      .then(({ data }) => setSlots(data.slots))
      .catch((err) => setError(apiError(err, t)))
  }, [step, communeId, date, baseParams, t])

  const commune = communes?.find((c) => c.id === communeId)

  const confirm = async () => {
    setLoading(true)
    setError('')
    try {
      const { data } = await api.post('/appointments/', {
        procedure: procId, commune: communeId, date, time, dependent: dependentId,
        reason: proc.request_type === 'RENEWAL' ? reason : null,
      })
      navigate(`/citizen/appointments/${data.id}?new=1`)
    } catch (err) {
      setError(apiError(err, t))
      if (err.response?.status === 409) { setStep(4); setTime(null) }
    } finally {
      setLoading(false)
    }
  }

  const joinWaitlist = async () => {
    setError('')
    try {
      await api.post('/waitlist/', { procedure: procId, commune: communeId, desired_date: date, dependent: dependentId,
        renewal_reason: proc.request_type === 'RENEWAL' ? reason : '' })
      setWaitlisted(true)
    } catch (err) { setError(apiError(err, t)) }
  }

  if (!guide || !user) return <Spinner />
  if (user.is_suspended) return <Alert kind="warning">{t('errors.account_suspended', { until: user.suspended_until?.slice(0, 10) })}</Alert>

  const next = () => { setError(''); setStep(step + 1) }
  const back = () => { setError(''); setStep(Math.max(0, step - 1)) }

  return (
    <div className="mx-auto max-w-4xl">
      <PageTitle title={t('book.title')} subtitle={t('book.subtitle')} />

      <ol className="mb-8 grid grid-cols-6 gap-2">
        {STEPS.map((s, i) => (
          <li key={s} className="text-center">
            <div className={cx('mx-auto mb-1 flex size-9 items-center justify-center rounded-full text-sm font-bold',
              i < step ? 'bg-brand-600 text-white' : i === step ? 'bg-brand-100 text-brand-800 ring-2 ring-brand-600' : 'bg-slate-200 text-slate-500')}>
              {i < step ? <Check className="size-4" /> : i + 1}
            </div>
            <div className={cx('hidden text-xs font-semibold sm:block', i === step ? 'text-brand-700' : 'text-slate-500')}>{t(`book.steps.${s}`)}</div>
          </li>
        ))}
      </ol>

      <Alert className="mb-4">{error}</Alert>

      {step === 0 && (
        <Card>
          <h2 className="mb-4 text-xl font-bold">{t('book.whoTitle')}</h2>
          <div className="space-y-3">
            <Choice selected={who === 'me'} onClick={() => setWho('me')}>
              <User className="size-7 text-brand-600" />
              <div><div className="font-bold">{t('book.me')}</div><div className="text-sm text-slate-500">{user.first_name} {user.last_name}</div></div>
            </Choice>
            {dependents.map((d) => (
              <Choice key={d.id} selected={who === String(d.id)} onClick={() => setWho(String(d.id))} disabled={!d.is_minor}>
                <Baby className="size-7 text-violet-600" />
                <div><div className="font-bold">{d.first_name} {d.last_name}</div><div className="text-sm text-slate-500">{t('book.childAge', { age: d.age })}</div></div>
              </Choice>
            ))}
          </div>
          <p className="mt-4 text-sm text-slate-500">{t('children.byAgent')}</p>
          <div className="mt-6 flex justify-end"><Button onClick={next}>{t('common.next')} <ArrowRight className="size-4 rtl:rotate-180" /></Button></div>
        </Card>
      )}

      {step === 1 && (
        <Card>
          <h2 className="mb-4 text-xl font-bold">{t('book.docTitle')}</h2>
          <div className="grid gap-3 md:grid-cols-3">
            {guide.map((d) => (
              <button key={d.id} type="button" onClick={() => { setDocId(d.id); setProcId(null); setReason('') }}
                className={cx('rounded-2xl border-2 p-6 text-center transition', docId === d.id ? 'border-brand-600 bg-brand-50 ring-4 ring-brand-100' : 'border-slate-200 bg-white hover:border-brand-300')}>
                <div className="mx-auto mb-3 inline-flex rounded-2xl bg-white p-4 text-brand-700 shadow-sm"><DocIcon code={d.code} className="size-10" /></div>
                <div className="font-bold">{tr(d, 'name', lang)}</div>
              </button>
            ))}
          </div>
          <Nav back={back} next={next} canNext={!!docId} t={t} />
        </Card>
      )}

      {step === 2 && doc && (
        <Card>
          <h2 className="mb-4 text-xl font-bold">{t('book.typeTitle')}</h2>
          <div className="space-y-3">
            {doc.procedures.map((p) => (
              <Choice key={p.id} selected={procId === p.id} onClick={() => setProcId(p.id)}>
                <DocIcon code={doc.code} className="size-6 text-brand-600" />
                <div>
                  <div className="font-bold">{t(`requestTypes.${p.request_type}`)}</div>
                  <div className="text-sm text-slate-500">{t(`book.typeHint.${p.request_type}`)}</div>
                </div>
              </Choice>
            ))}
          </div>
          {proc?.request_type === 'RENEWAL' && (
            <div className="mt-5">
              <h3 className="mb-2 font-bold">{t('book.reasonTitle')}</h3>
              <div className="grid gap-2 sm:grid-cols-2">
                {REASONS.filter((r) => r !== 'MINOR_19' || doc.code === 'CNIBE').map((r) => (
                  <label key={r} className={cx('flex cursor-pointer items-center gap-3 rounded-xl border p-3', reason === r ? 'border-brand-600 bg-brand-50' : 'border-slate-200')}>
                    <input type="radio" name="reason" className="accent-brand-600" checked={reason === r} onChange={() => setReason(r)} />
                    {t(`reasons.${r}`)}
                  </label>
                ))}
              </div>
            </div>
          )}
          <Nav back={back} t={t} next={() => checkEligibility()} loading={loading}
            canNext={!!procId && (proc?.request_type !== 'RENEWAL' || !!reason)} nextLabel={t('book.checkEligibility')} />
        </Card>
      )}

      {step === 3 && decision && (
        <Card>
          <h2 className="mb-1 text-xl font-bold">{t('book.checklistTitle')}</h2>
          <p className="mb-4 text-slate-500">{t('book.checklistHint', { name: applicant ? `${applicant.first_name} ${applicant.last_name}` : '' })}</p>
          <ul className="space-y-2">
            {decision.checklist.map((c) => (
              <li key={c.id} className="flex items-center gap-3 rounded-xl border border-slate-200 p-4">
                <FileText className="size-5 shrink-0 text-brand-600" />
                <span className="flex-1 font-medium">{tr(c, 'label', lang)}</span>
                {c.mandatory === false && <Badge>{t('book.optional')}</Badge>}
              </li>
            ))}
          </ul>
          <Alert kind="info" className="mt-4">{t('book.agentChecks')}</Alert>
          <div className="mt-4 flex flex-wrap gap-4 rounded-xl bg-slate-50 p-4 text-sm text-slate-600">
            <span className="inline-flex items-center gap-1"><Clock className="size-4" /> {t('guide.duration', { min: decision.duration })}</span>
            {proc && tr(proc, 'fee_info', lang) && <span className="inline-flex items-center gap-1"><Info className="size-4" /> {tr(proc, 'fee_info', lang)}</span>}
            {decision.context.has_biometric && <Badge color="green">{t('book.alreadyEnrolled')}</Badge>}
          </div>
          <Nav back={() => setStep(2)} next={next} canNext t={t} />
        </Card>
      )}

      {step === 4 && (
        <Card>
          <h2 className="mb-4 text-xl font-bold">{t('book.placeTitle')}</h2>
          {!communes ? <Spinner /> : communes.length === 0 ? <Alert>{t('errors.residence_missing')}</Alert> : (
            <div className="grid gap-3 sm:grid-cols-2">
              {communes.map((c) => (
                <Choice key={c.id} selected={communeId === c.id} onClick={() => { setCommuneId(c.id); setDate(null) }}>
                  <MapPin className="size-6 shrink-0 text-brand-600" />
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-2 font-bold">{tr(c, 'name', lang)} {c.is_residence && <Badge color="green"><HomeIcon className="me-1 size-3" />{t('book.residence')}</Badge>}</div>
                    <div className="truncate text-xs text-slate-500">{c.address}</div>
                    {c.occupancy !== null && (
                      <div className="mt-2 flex items-center gap-2 text-xs text-slate-500">
                        <div className="h-1.5 w-24 overflow-hidden rounded-full bg-slate-200">
                          <div className={cx('h-full', c.occupancy > 0.7 ? 'bg-alert-500' : c.occupancy > 0.4 ? 'bg-amber-500' : 'bg-brand-500')} style={{ width: `${Math.max(5, c.occupancy * 100)}%` }} />
                        </div>
                        {t('book.occupancy', { pct: Math.round(c.occupancy * 100) })}
                      </div>
                    )}
                  </div>
                </Choice>
              ))}
            </div>
          )}

          {communeId && (
            <div className="mt-6">
              <h3 className="mb-3 flex items-center gap-2 font-bold"><CalendarDays className="size-5" /> {t('book.dateTitle')}</h3>
              {!days ? <Spinner /> : (
                <div className="grid grid-cols-4 gap-2 sm:grid-cols-7">
                  {days.map((d) => (
                    <button key={d.date} type="button" disabled={!d.open} onClick={() => setDate(d.date)}
                      className={cx('rounded-xl border p-2 text-center text-sm transition',
                        !d.open ? 'cursor-not-allowed border-slate-100 bg-slate-50 text-slate-300'
                          : date === d.date ? 'border-brand-600 bg-brand-600 text-white'
                            : d.free === 0 ? 'border-red-200 bg-red-50 text-red-700' : 'border-slate-200 bg-white hover:border-brand-400')}>
                      <div className="text-xs opacity-80">{formatDate(d.date, lang, { weekday: 'short' })}</div>
                      <div className="text-lg font-bold">{formatDate(d.date, lang, { day: 'numeric' })}</div>
                      <div className="text-[10px]">{d.open ? (d.free ? t('book.freeCount', { n: d.free }) : t('book.full')) : t('book.closed')}</div>
                    </button>
                  ))}
                </div>
              )}
            </div>
          )}

          {date && (
            <div className="mt-6">
              <h3 className="mb-3 flex items-center gap-2 font-bold"><Clock className="size-5" /> {formatDate(date, lang)}</h3>
              {!slots ? <Spinner /> : slots.length === 0 ? (
                <div className="space-y-3">
                  <Alert kind="warning">{t('book.noSlot')}</Alert>
                  {waitlisted ? <Alert kind="success">{t('book.waitlisted')}</Alert> : <Button variant="secondary" onClick={joinWaitlist}>{t('book.joinWaitlist')}</Button>}
                </div>
              ) : (
                <div className="grid grid-cols-3 gap-2 sm:grid-cols-6">
                  {slots.map((s) => (
                    <button key={s.time} type="button" onClick={() => setTime(s.time)}
                      className={cx('rounded-xl border px-2 py-3 font-mono font-bold transition', time === s.time ? 'border-brand-600 bg-brand-600 text-white' : 'border-slate-200 bg-white hover:border-brand-400')}>
                      {s.time}
                    </button>
                  ))}
                </div>
              )}
            </div>
          )}
          <Nav back={back} next={next} canNext={!!time} t={t} />
        </Card>
      )}

      {step === 5 && (
        <Card>
          <h2 className="mb-4 text-xl font-bold">{t('book.confirmTitle')}</h2>
          <dl className="grid gap-3 rounded-2xl bg-slate-50 p-5 sm:grid-cols-2">
            <Row label={t('book.applicant')} value={applicant ? `${applicant.first_name} ${applicant.last_name}` : ''} />
            <Row label={t('book.document')} value={`${tr(doc, 'name', lang)} – ${t(`requestTypes.${proc.request_type}`)}`} />
            {proc.request_type === 'RENEWAL' && <Row label={t('book.reason')} value={t(`reasons.${reason}`)} />}
            <Row label={t('fields.commune')} value={tr(commune, 'name', lang)} />
            <Row label={t('book.when')} value={`${formatDate(date, lang)} · ${time}`} />
            <Row label={t('book.duration')} value={t('guide.duration', { min: decision.duration })} />
          </dl>
          <p className="mt-4 text-sm text-slate-500">{t('book.confirmHint')}</p>
          <Nav back={back} next={confirm} canNext loading={loading} t={t} nextLabel={t('book.confirm')} />
        </Card>
      )}
    </div>
  )
}

function Row({ label, value }) {
  return (
    <div>
      <dt className="text-xs font-semibold uppercase text-slate-500">{label}</dt>
      <dd className="font-semibold">{value}</dd>
    </div>
  )
}

function Nav({ back, next, canNext, loading, t, nextLabel }) {
  return (
    <div className="mt-6 flex justify-between gap-3">
      <Button variant="ghost" onClick={back}><ArrowLeft className="size-4 rtl:rotate-180" /> {t('common.back')}</Button>
      <Button onClick={next} disabled={!canNext} loading={loading}>{nextLabel || t('common.next')} <ArrowRight className="size-4 rtl:rotate-180" /></Button>
    </div>
  )
}
