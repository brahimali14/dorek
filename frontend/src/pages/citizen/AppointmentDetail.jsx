import { CalendarPlus, CheckCircle2, MapPin, PackageCheck, Printer, Star, Users, XCircle } from 'lucide-react'
import { QRCodeSVG } from 'qrcode.react'
import { useCallback, useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import api, { downloadFile } from '../../api/client'
import DocIcon from '../../components/DocIcon'
import { Alert, Button, Card, Field, Input, Modal, Spinner, StatusBadge, cx, documentStage } from '../../components/ui'
import { apiError, formatDate, hhmm, isoDate, tr } from '../../utils/format'

/** Suivi du document après le dépôt : dossier déposé → en fabrication → arrivé à l'APC → retiré. */
function DocumentProgress({ appt }) {
  const { t } = useTranslation()
  const stage = documentStage(appt)
  if (!stage) return null
  const steps = ['deposit', 'production', 'ready', 'pickedUp']
  const current = steps.indexOf(stage)
  const box = { production: 'bg-amber-50 text-amber-900', ready: 'bg-brand-50 text-brand-800', pickedUp: 'bg-slate-50 text-slate-700' }[stage]
  return (
    <div className={cx('border-t border-slate-100 p-6', box)}>
      <h3 className="mb-4 flex items-center gap-2 font-bold"><PackageCheck className="size-5" /> {t('docStage.title')}</h3>
      <ol className="mb-4 grid grid-cols-4 gap-2 text-center text-xs font-semibold sm:text-sm">
        {steps.map((s, i) => (
          <li key={s} className="flex flex-col items-center gap-1">
            <span className={cx('flex size-8 items-center justify-center rounded-full border-2',
              i < current || stage === 'pickedUp' ? 'border-brand-600 bg-brand-600 text-white'
                : i === current ? 'border-current bg-white' : 'border-slate-300 bg-white text-slate-400')}>
              {i < current || stage === 'pickedUp' ? <CheckCircle2 className="size-4" /> : i + 1}
            </span>
            <span className={i > current ? 'text-slate-400' : ''}>{t(`docStage.${s}`)}</span>
          </li>
        ))}
      </ol>
      <p className="text-sm">{t(`docStage.${stage}Hint`)}</p>
      {stage === 'ready' && (
        <Link to="/citizen/book" className="mt-3 inline-block font-semibold underline">{t('ticket.bookPickup')}</Link>
      )}
    </div>
  )
}

function Reschedule({ appt, onDone, onClose }) {
  const { t } = useTranslation()
  const tomorrow = new Date(); tomorrow.setDate(tomorrow.getDate() + 1)
  const [date, setDate] = useState(isoDate(tomorrow))
  const [slots, setSlots] = useState(null)
  const [time, setTime] = useState(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    setSlots(null); setTime(null)
    api.get(`/appointments/${appt.id}/reschedule-slots/`, { params: { date } })
      .then(({ data }) => setSlots(data.slots)).catch((err) => { setError(apiError(err, t)); setSlots([]) })
  }, [appt.id, date, t])

  return (
    <div className="space-y-4">
      <Field label={t('fields.date')}><Input type="date" value={date} min={isoDate(tomorrow)} onChange={(e) => setDate(e.target.value)} /></Field>
      {!slots ? <Spinner /> : slots.length === 0 ? <Alert kind="warning">{t('book.noSlot')}</Alert> : (
        <div className="grid grid-cols-4 gap-2">
          {slots.map((s) => (
            <button key={s.time} onClick={() => setTime(s.time)} className={cx('rounded-lg border py-2 font-mono font-bold', time === s.time ? 'border-brand-600 bg-brand-600 text-white' : 'border-slate-200')}>{s.time}</button>
          ))}
        </div>
      )}
      <Alert>{error}</Alert>
      <div className="flex justify-end gap-2">
        <Button variant="ghost" onClick={onClose}>{t('common.cancel')}</Button>
        <Button disabled={!time} loading={loading} onClick={async () => {
          setLoading(true); setError('')
          try { const { data } = await api.post(`/appointments/${appt.id}/reschedule/`, { date, time }); onDone(data) } catch (err) { setError(apiError(err, t)) } finally { setLoading(false) }
        }}>{t('common.save')}</Button>
      </div>
    </div>
  )
}

export default function AppointmentDetail() {
  const { id } = useParams()
  const [params] = useSearchParams()
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const [appt, setAppt] = useState(null)
  const [queue, setQueue] = useState(null)
  const [error, setError] = useState('')
  const [modal, setModal] = useState(null)

  const load = useCallback(() => api.get(`/appointments/${id}/`).then(({ data }) => setAppt(data)), [id])
  useEffect(() => { load() }, [load])

  const isToday = appt && appt.date === isoDate(new Date())
  useEffect(() => {
    if (!isToday || !['CONFIRMED', 'CHECKED_IN'].includes(appt.status)) return
    const poll = () => api.get(`/appointments/${id}/queue/`).then(({ data }) => {
      setQueue(data)
      if (data.status !== appt.status) load()
    })
    poll()
    const timer = setInterval(poll, 15000)
    return () => clearInterval(timer)
  }, [isToday, appt?.status, id, load]) // eslint-disable-line react-hooks/exhaustive-deps

  if (!appt) return <Spinner />
  const dt = appt.procedure_detail.document_type
  const active = ['CONFIRMED', 'CHECKED_IN', 'IN_SERVICE'].includes(appt.status)

  const cancel = async () => {
    setError('')
    try { const { data } = await api.post(`/appointments/${id}/cancel/`); setAppt({ ...appt, ...data, qr_token: null }); setModal(null) } catch (err) { setError(apiError(err, t)); setModal(null) }
  }
  const rate = async (n) => {
    try { const { data } = await api.post(`/appointments/${id}/rate/`, { rating: n }); setAppt({ ...appt, ...data }) } catch (err) { setError(apiError(err, t)) }
  }

  return (
    <div className="mx-auto max-w-3xl">
      {params.get('new') && <Alert kind="success" className="no-print mb-4"><CheckCircle2 className="me-2 inline size-5" />{t('ticket.booked')}</Alert>}
      <Alert className="mb-4">{error}</Alert>

      <Card className="overflow-hidden p-0">
        <div className="flex items-center justify-between bg-brand-700 px-6 py-4 text-white">
          <div className="flex items-center gap-3">
            <DocIcon code={dt.code} className="size-7" />
            <div>
              <div className="text-lg font-bold">{tr(dt, 'name', lang)}</div>
              <div className="text-sm text-white/80">{t(`requestTypes.${appt.procedure_detail.request_type}`)}{appt.renewal_reason && ` · ${t(`reasons.${appt.renewal_reason}`)}`}</div>
            </div>
          </div>
          <StatusBadge status={appt.status} />
        </div>

        <div className="grid gap-6 p-6 md:grid-cols-[auto_1fr]">
          {appt.qr_token && (
            <div className="flex flex-col items-center gap-2">
              <div className="rounded-2xl border-4 border-brand-600 bg-white p-3"><QRCodeSVG value={appt.qr_token} size={200} level="M" /></div>
              <div className="font-mono text-2xl font-extrabold tracking-wider" dir="ltr">{appt.code}</div>
              <div className="text-center text-xs text-slate-500">{t('ticket.showQr')}</div>
            </div>
          )}
          <div className="space-y-4">
            {appt.dependent_detail && <div className="flex items-center gap-2 text-violet-700"><Users className="size-5" /> {appt.dependent_detail.first_name} {appt.dependent_detail.last_name}</div>}
            <div>
              <div className="text-sm text-slate-500">{t('book.when')}</div>
              <div className="text-xl font-bold">{formatDate(appt.date, lang)}</div>
              <div className="text-3xl font-extrabold text-brand-700">{hhmm(appt.start_time)}</div>
            </div>
            <div className="flex gap-2">
              <MapPin className="mt-1 size-5 shrink-0 text-brand-600" />
              <div>
                <div className="font-bold">{tr(appt.commune_detail, 'name', lang)} · {t('ticket.counter', { n: appt.guichet_number })}</div>
                <div className="text-sm text-slate-500">{appt.commune_detail.address}</div>
              </div>
            </div>
            {queue && queue.position !== null && (
              <div className="rounded-xl bg-amber-50 p-4 text-amber-900">
                <div className="font-bold">{t('ticket.queue', { n: queue.position })}</div>
                <div className="text-sm">{t('ticket.wait', { min: queue.estimated_minutes })}</div>
              </div>
            )}
          </div>
        </div>

        {appt.status === 'INCOMPLETE' && (
          <div className="border-t border-slate-100 bg-red-50 p-6">
            <h3 className="mb-2 font-bold text-red-800">{t('ticket.missing')}</h3>
            <ul className="list-inside list-disc text-red-800">{appt.missing_documents.map((m) => <li key={m.id}>{tr(m, 'label', lang)}</li>)}</ul>
            <Link to="/citizen/book" className="mt-3 inline-block font-semibold text-red-800 underline">{t('ticket.rebook')}</Link>
          </div>
        )}

        <DocumentProgress appt={appt} />

        <div className="border-t border-slate-100 p-6">
          <h3 className="mb-3 font-bold">{t('ticket.bring')}</h3>
          <ul className="grid gap-2 sm:grid-cols-2">
            {appt.checklist.map((c) => (
              <li key={c.id} className="flex items-start gap-2 text-sm"><CheckCircle2 className="mt-0.5 size-4 shrink-0 text-brand-600" /> {tr(c, 'label', lang)}</li>
            ))}
          </ul>
        </div>

        {appt.status === 'DONE' && (
          <div className="no-print border-t border-slate-100 p-6">
            <h3 className="mb-2 font-bold">{t('ticket.rate')}</h3>
            <div className="flex gap-1">
              {[1, 2, 3, 4, 5].map((n) => (
                <button key={n} disabled={!!appt.rating} onClick={() => rate(n)} aria-label={`${n}`}>
                  <Star className={cx('size-8', (appt.rating || 0) >= n ? 'fill-amber-400 text-amber-400' : 'text-slate-300 hover:text-amber-400')} />
                </button>
              ))}
            </div>
            {appt.rating && <p className="mt-2 text-sm text-slate-500">{t('ticket.thanks')}</p>}
          </div>
        )}
      </Card>

      {active && (
        <div className="no-print mt-4 flex flex-wrap gap-2">
          <Button variant="secondary" onClick={() => window.print()}><Printer className="size-4" /> {t('ticket.print')}</Button>
          <Button variant="secondary" onClick={() => downloadFile(`/appointments/${id}/ics/`, `${appt.code}.ics`)}><CalendarPlus className="size-4" /> {t('ticket.calendar')}</Button>
          {appt.can_modify && (
            <>
              <Button variant="secondary" onClick={() => setModal('reschedule')}>{t('ticket.reschedule')}</Button>
              <Button variant="danger" onClick={() => setModal('cancel')}><XCircle className="size-4" /> {t('ticket.cancel')}</Button>
            </>
          )}
        </div>
      )}

      <Modal open={modal === 'cancel'} onClose={() => setModal(null)} title={t('ticket.cancelTitle')}>
        <p className="mb-6 text-slate-600">{t('ticket.cancelConfirm')}</p>
        <div className="flex justify-end gap-2">
          <Button variant="ghost" onClick={() => setModal(null)}>{t('common.back')}</Button>
          <Button variant="danger" onClick={cancel}>{t('ticket.cancel')}</Button>
        </div>
      </Modal>
      <Modal open={modal === 'reschedule'} onClose={() => setModal(null)} title={t('ticket.reschedule')}>
        <Reschedule appt={appt} onClose={() => setModal(null)} onDone={(data) => { setAppt(data); setModal(null) }} />
      </Modal>
    </div>
  )
}
