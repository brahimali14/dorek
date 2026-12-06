import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import api from '../api/client'
import { tr } from '../utils/format'
import { Field, Select } from './ui'

/** Choix wilaya → commune. value = id de commune. */
export default function CommunePicker({ value, onChange, required, initialWilaya }) {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const [wilayas, setWilayas] = useState([])
  const [wilaya, setWilaya] = useState(initialWilaya || '')
  const [communes, setCommunes] = useState([])

  useEffect(() => { api.get('/wilayas/').then(({ data }) => setWilayas(data)) }, [])
  useEffect(() => {
    if (!wilaya) { setCommunes([]); return }
    api.get('/communes/', { params: { wilaya } }).then(({ data }) => setCommunes(data))
  }, [wilaya])
  useEffect(() => { if (initialWilaya) setWilaya(initialWilaya) }, [initialWilaya])

  return (
    <div className="grid gap-4 sm:grid-cols-2">
      <Field label={t('fields.wilaya')}>
        <Select value={wilaya} required={required} onChange={(e) => { setWilaya(e.target.value); onChange('') }}>
          <option value="">{t('common.choose')}</option>
          {wilayas.map((w) => <option key={w.id} value={w.id}>{w.code} – {tr(w, 'name', lang)}</option>)}
        </Select>
      </Field>
      <Field label={t('fields.commune')}>
        <Select value={value || ''} required={required} disabled={!wilaya} onChange={(e) => onChange(e.target.value)}>
          <option value="">{t('common.choose')}</option>
          {communes.map((c) => <option key={c.id} value={c.id}>{tr(c, 'name', lang)}</option>)}
        </Select>
      </Field>
    </div>
  )
}
