import { FileText, Info } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import api from '../../api/client'
import DocIcon from '../../components/DocIcon'
import { Badge, Card, Empty, PageTitle, Spinner } from '../../components/ui'
import { formatShortDate, tr } from '../../utils/format'

const STATE_COLOR = { VALID: 'green', RENEWABLE: 'amber', EXPIRED: 'red' }

/** Consultation seulement : les documents sont enregistrés par l'agent (document produit, ou original présenté au guichet). */
export default function Documents() {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const [items, setItems] = useState(null)
  const [children, setChildren] = useState([])
  useEffect(() => {
    api.get('/my-documents/').then(({ data }) => setItems(data))
    api.get('/dependents/').then(({ data }) => setChildren(data))
  }, [])
  const owner = (d) => (d.dependent ? children.find((c) => c.id === d.dependent)?.first_name : t('book.me'))

  return (
    <div>
      <PageTitle title={t('nav.documents')} subtitle={t('documents.subtitle')} />
      <div className="mb-6 flex items-start gap-3 rounded-xl border border-brand-200 bg-brand-50 p-4 text-sm text-brand-900">
        <Info className="mt-0.5 size-5 shrink-0" />
        <span>{t('documents.byAgent')}</span>
      </div>
      {!items ? <Spinner /> : items.length === 0 ? <Empty icon={FileText}>{t('documents.none')}</Empty> : (
        <div className="grid gap-3 md:grid-cols-2">
          {items.map((d) => (
            <Card key={d.id} className="flex items-center gap-4">
              <div className="rounded-xl bg-sky-50 p-3 text-sky-700"><DocIcon code={d.document_type_detail.code} /></div>
              <div className="flex-1">
                <div className="font-bold">{tr(d.document_type_detail, 'name', lang)}</div>
                <div className="text-sm text-slate-500">{owner(d)} · N° <span dir="ltr">{d.number}</span></div>
                <div className="mt-1 flex flex-wrap items-center gap-2 text-sm">
                  <Badge color={STATE_COLOR[d.state]}>{t(`docState.${d.state}`)}</Badge>
                  <span className="text-slate-500">{t('documents.expires', { date: formatShortDate(d.expiry_date, lang) })}</span>
                </div>
                {d.state === 'VALID' && <div className="mt-1 text-xs text-slate-400">{t('documents.renewFrom', { date: formatShortDate(d.renewal_opens_on, lang) })}</div>}
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  )
}
