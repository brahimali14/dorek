import { Loader2, X } from 'lucide-react'
import { useEffect } from 'react'
import { useTranslation } from 'react-i18next'

const cx = (...c) => c.filter(Boolean).join(' ')

export function Button({ variant = 'primary', size = 'md', loading, className, children, ...props }) {
  const variants = {
    primary: 'bg-brand-600 text-white hover:bg-brand-700 disabled:bg-brand-600/50',
    secondary: 'bg-white text-brand-700 border border-brand-200 hover:bg-brand-50',
    danger: 'bg-alert-500 text-white hover:bg-red-700',
    ghost: 'text-slate-600 hover:bg-slate-100',
    dark: 'bg-slate-900 text-white hover:bg-slate-800',
  }
  const sizes = { sm: 'px-3 py-1.5 text-sm', md: 'px-4 py-2.5', lg: 'px-6 py-3.5 text-lg' }
  return (
    <button
      className={cx('inline-flex items-center justify-center gap-2 rounded-xl font-semibold transition disabled:cursor-not-allowed', variants[variant], sizes[size], className)}
      disabled={loading || props.disabled}
      {...props}
    >
      {loading && <Loader2 className="size-4 animate-spin" />}
      {children}
    </button>
  )
}

export function Card({ className, children, ...props }) {
  return <div className={cx('rounded-2xl border border-slate-200 bg-white p-5 shadow-sm', className)} {...props}>{children}</div>
}

export function PageTitle({ title, subtitle, action }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 md:text-3xl">{title}</h1>
        {subtitle && <p className="mt-1 text-slate-500">{subtitle}</p>}
      </div>
      {action}
    </div>
  )
}

export function Field({ label, error, hint, children, className }) {
  return (
    <label className={cx('block', className)}>
      {label && <span className="mb-1 block text-sm font-semibold text-slate-700">{label}</span>}
      {children}
      {hint && !error && <span className="mt-1 block text-xs text-slate-500">{hint}</span>}
      {error && <span className="mt-1 block text-xs text-alert-500">{error}</span>}
    </label>
  )
}

const inputCls = 'w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 outline-none transition focus:border-brand-500 focus:ring-2 focus:ring-brand-100'

export const Input = ({ className, ...props }) => <input className={cx(inputCls, className)} {...props} />
export const Textarea = ({ className, ...props }) => <textarea className={cx(inputCls, className)} rows={3} {...props} />
export function Select({ children, className, ...props }) {
  return <select className={cx(inputCls, className)} {...props}>{children}</select>
}

export function Alert({ kind = 'error', children, className }) {
  const kinds = {
    error: 'border-red-200 bg-red-50 text-red-800',
    success: 'border-brand-200 bg-brand-50 text-brand-800',
    info: 'border-sky-200 bg-sky-50 text-sky-800',
    warning: 'border-amber-200 bg-amber-50 text-amber-800',
  }
  if (!children) return null
  return <div role="alert" className={cx('rounded-xl border px-4 py-3 text-sm', kinds[kind], className)}>{children}</div>
}

export function Badge({ color = 'slate', children }) {
  const colors = {
    slate: 'bg-slate-100 text-slate-700', green: 'bg-brand-100 text-brand-800', red: 'bg-red-100 text-red-700',
    amber: 'bg-amber-100 text-amber-800', blue: 'bg-sky-100 text-sky-800', violet: 'bg-violet-100 text-violet-800',
  }
  return <span className={cx('inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold', colors[color])}>{children}</span>
}

const STATUS_COLORS = {
  CONFIRMED: 'blue', CHECKED_IN: 'violet', IN_SERVICE: 'amber', DONE: 'green', INCOMPLETE: 'red', NO_SHOW: 'red', CANCELLED: 'slate',
}

export function StatusBadge({ status }) {
  const { t } = useTranslation()
  return <Badge color={STATUS_COLORS[status]}>{t(`status.${status}`)}</Badge>
}

/** Étape de la vraie vie après le dépôt : fabrication → arrivé à l'APC → retiré. null si sans objet. */
export function documentStage(appt) {
  if (appt.status !== 'DONE' || appt.procedure_detail?.request_type === 'PICKUP') return null
  if (appt.picked_up) return 'pickedUp'
  return appt.document_ready ? 'ready' : 'production'
}

const STAGE_COLORS = { production: 'amber', ready: 'green', pickedUp: 'slate' }

export function DocumentStageBadge({ appt }) {
  const { t } = useTranslation()
  const stage = documentStage(appt)
  return stage ? <Badge color={STAGE_COLORS[stage]}>{t(`docStage.${stage}`)}</Badge> : null
}

export function Spinner({ className }) {
  return <div className={cx('flex justify-center py-10', className)}><Loader2 className="size-8 animate-spin text-brand-600" /></div>
}

export function Empty({ icon: Icon, children, action }) {
  return (
    <div className="flex flex-col items-center gap-3 rounded-2xl border border-dashed border-slate-300 bg-white px-6 py-12 text-center text-slate-500">
      {Icon && <Icon className="size-10 text-slate-300" />}
      <div>{children}</div>
      {action}
    </div>
  )
}

export function Modal({ open, onClose, title, children, wide }) {
  useEffect(() => {
    if (!open) return
    const onKey = (e) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open, onClose])
  if (!open) return null
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4" onClick={onClose}>
      <div className={cx('max-h-[90vh] w-full overflow-y-auto rounded-2xl bg-white p-6 shadow-xl', wide ? 'max-w-3xl' : 'max-w-lg')} onClick={(e) => e.stopPropagation()}>
        <div className="mb-4 flex items-center justify-between gap-4">
          <h2 className="text-lg font-bold">{title}</h2>
          <button onClick={onClose} className="rounded-lg p-1 text-slate-500 hover:bg-slate-100" aria-label="close"><X className="size-5" /></button>
        </div>
        {children}
      </div>
    </div>
  )
}

export function Stat({ label, value, icon: Icon, tone = 'brand' }) {
  const tones = { brand: 'bg-brand-50 text-brand-700', red: 'bg-red-50 text-red-700', amber: 'bg-amber-50 text-amber-700', sky: 'bg-sky-50 text-sky-700' }
  return (
    <Card className="flex items-center gap-4">
      {Icon && <div className={cx('rounded-xl p-3', tones[tone])}><Icon className="size-6" /></div>}
      <div>
        <div className="text-sm text-slate-500">{label}</div>
        <div className="text-2xl font-bold">{value ?? '—'}</div>
      </div>
    </Card>
  )
}

export { cx }
