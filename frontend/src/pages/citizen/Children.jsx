import { Baby, Info } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import api from '../../api/client'
import { Badge, Card, Empty, PageTitle, Spinner } from '../../components/ui'
import { formatShortDate } from '../../utils/format'

/** Consultation seulement : les enfants sont ajoutés par l'agent de guichet, sur présentation du livret de famille. */
export default function Children() {
  const { t, i18n } = useTranslation()
  const [items, setItems] = useState(null)
  useEffect(() => { api.get('/dependents/').then(({ data }) => setItems(data)) }, [])

  return (
    <div>
      <PageTitle title={t('nav.children')} subtitle={t('children.subtitle')} />
      <div className="mb-6 flex items-start gap-3 rounded-xl border border-brand-200 bg-brand-50 p-4 text-sm text-brand-900">
        <Info className="mt-0.5 size-5 shrink-0" />
        <span>{t('children.byAgent')}</span>
      </div>
      {!items ? <Spinner /> : items.length === 0 ? <Empty icon={Baby}>{t('children.none')}</Empty> : (
        <div className="grid gap-3 md:grid-cols-2">
          {items.map((c) => (
            <Card key={c.id} className="flex items-center gap-4">
              <div className="rounded-xl bg-violet-50 p-3 text-violet-700"><Baby className="size-6" /></div>
              <div className="flex-1">
                <div className="font-bold">{c.first_name} {c.last_name}</div>
                <div className="text-sm text-slate-500">{formatShortDate(c.birth_date, i18n.language)} · {t('book.childAge', { age: c.age })} {c.relation && `· ${c.relation}`}</div>
                {!c.is_minor && <Badge color="amber">{t('children.adult')}</Badge>}
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  )
}
