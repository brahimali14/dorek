import { Clock, Info } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import api from '../../api/client'
import DocIcon from '../../components/DocIcon'
import { Badge, Card, PageTitle, Spinner, cx } from '../../components/ui'
import { tr } from '../../utils/format'

export function ConditionBadges({ condition }) {
  const { t } = useTranslation()
  const c = condition || {}
  const out = []
  if (c.is_minor === true) out.push(<Badge key="m" color="violet">{t('rules.ifMinor')}</Badge>)
  if (c.has_biometric === false) out.push(<Badge key="b" color="amber">{t('rules.ifNoBiometric')}</Badge>)
  if (c.reason) out.push(<Badge key="r" color="blue">{t(`reasons.${c.reason}`)}</Badge>)
  if (c.reason_in) out.push(<Badge key="ri" color="blue">{c.reason_in.map((r) => t(`reasons.${r}`)).join(' / ')}</Badge>)
  return out.length ? <span className="flex flex-wrap gap-1">{out}</span> : null
}

export default function Guide() {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const [docs, setDocs] = useState(null)
  const [active, setActive] = useState({})

  useEffect(() => { api.get('/guide/').then(({ data }) => setDocs(data)) }, [])
  if (!docs) return <Spinner />

  return (
    <div>
      <PageTitle title={t('guide.title')} subtitle={t('guide.subtitle')} />
      <div className="space-y-6">
        {docs.map((doc) => {
          const current = active[doc.id] || doc.procedures[0]?.id
          const proc = doc.procedures.find((p) => p.id === current)
          return (
            <Card key={doc.id}>
              <div className="mb-4 flex flex-wrap items-center gap-3">
                <div className="rounded-xl bg-brand-50 p-3 text-brand-700"><DocIcon code={doc.code} className="size-7" /></div>
                <div>
                  <h2 className="text-xl font-bold">{tr(doc, 'name', lang)}</h2>
                  <p className="text-sm text-slate-500">
                    {t('guide.validity', { adult: doc.validity_adult_years, minor: doc.validity_minor_years })}
                    {' · '}{t(`scope.${doc.deposit_scope}`)}
                    {doc.min_age > 0 && <> · {t('guide.minAge', { age: doc.min_age })}</>}
                  </p>
                </div>
              </div>
              <div className="mb-4 flex flex-wrap gap-2">
                {doc.procedures.map((p) => (
                  <button key={p.id} onClick={() => setActive({ ...active, [doc.id]: p.id })}
                    className={cx('rounded-xl px-4 py-2 text-sm font-semibold transition', p.id === current ? 'bg-brand-600 text-white' : 'bg-slate-100 hover:bg-slate-200')}>
                    {t(`requestTypes.${p.request_type}`)}
                  </button>
                ))}
              </div>
              {proc && (
                <div>
                  <div className="mb-3 flex flex-wrap gap-4 text-sm text-slate-600">
                    <span className="inline-flex items-center gap-1"><Clock className="size-4" /> {t('guide.duration', { min: proc.duration_minutes })}</span>
                    {tr(proc, 'fee_info', lang) && <span className="inline-flex items-center gap-1"><Info className="size-4" /> {tr(proc, 'fee_info', lang)}</span>}
                  </div>
                  <ul className="divide-y divide-slate-100 rounded-xl border border-slate-200">
                    {proc.rules.map((r) => (
                      <li key={r.id} className="flex flex-wrap items-center justify-between gap-2 px-4 py-3">
                        <span>{tr(r, 'label', lang)}</span>
                        <span className="flex flex-wrap gap-1">
                          <ConditionBadges condition={r.condition} />
                          {r.legal_reference && <Badge color="slate">{t('guide.toConfirm')}</Badge>}
                        </span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </Card>
          )
        })}
      </div>
      <p className="mt-6 text-sm text-slate-500">{t('guide.disclaimer')}</p>
    </div>
  )
}
