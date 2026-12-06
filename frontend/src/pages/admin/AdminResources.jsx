import { useEffect, useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import api from '../../api/client'
import { useAuth } from '../../auth/AuthContext'
import CrudTable from '../../components/CrudTable'
import { Badge, PageTitle, Select, cx } from '../../components/ui'
import { ConditionBadges } from '../public/Guide'
import { hhmm, tr } from '../../utils/format'

const DOC_CODES = ['CNIBE', 'PASSPORT', 'DRIVING_LICENSE']
const REQUEST_TYPES = ['FIRST', 'RENEWAL', 'PICKUP']
const names = (t) => [
  { name: 'name_ar', label: t('admin.nameAr'), required: true },
  { name: 'name_fr', label: t('admin.nameFr'), required: true },
  { name: 'name_en', label: t('admin.nameEn'), required: true },
]
const labels = (t) => [
  { name: 'label_ar', label: t('admin.labelAr'), required: true, full: true },
  { name: 'label_fr', label: t('admin.labelFr'), required: true, full: true },
  { name: 'label_en', label: t('admin.labelEn'), required: true, full: true },
]

export function AdminProcedures() {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const docFields = useMemo(() => [
    { name: 'code', label: t('admin.code'), type: 'select', required: true, options: DOC_CODES.map((c) => ({ value: c, label: t(`docs.${c}`) })) },
    ...names(t),
    { name: 'validity_adult_years', label: t('admin.validityAdult'), type: 'number', required: true },
    { name: 'validity_minor_years', label: t('admin.validityMinor'), type: 'number', required: true },
    { name: 'renewal_window_days', label: t('admin.renewalWindow'), type: 'number', required: true },
    { name: 'min_age', label: t('admin.minAge'), type: 'number', required: true },
    { name: 'deposit_scope', label: t('admin.scope'), type: 'select', required: true, options: ['COMMUNE', 'WILAYA'].map((s) => ({ value: s, label: t(`scope.${s}`) })) },
    { name: 'order', label: t('admin.order'), type: 'number' },
  ], [t])
  const procFields = useMemo(() => [
    { name: 'document_type', label: t('fields.document_type'), type: 'select', required: true, numeric: true, optionsUrl: '/admin/document-types/', optionLabel: (d) => tr(d, 'name', lang) },
    { name: 'request_type', label: t('admin.requestType'), type: 'select', required: true, options: REQUEST_TYPES.map((r) => ({ value: r, label: t(`requestTypes.${r}`) })) },
    { name: 'duration_minutes', label: t('admin.duration'), type: 'number', required: true },
    { name: 'duration_minutes_enrolled', label: t('admin.durationEnrolled'), type: 'number' },
    { name: 'fee_info_ar', label: t('admin.feeAr'), full: true },
    { name: 'fee_info_fr', label: t('admin.feeFr'), full: true },
    { name: 'fee_info_en', label: t('admin.feeEn'), full: true },
    { name: 'active', label: t('admin.active'), type: 'checkbox' },
  ], [t, lang])
  return (
    <div className="space-y-6">
      <PageTitle title={t('nav.procedures')} subtitle={t('admin.proceduresHint')} />
      <CrudTable title={t('admin.documentTypes')} endpoint="/admin/document-types/" fields={docFields}
        defaults={{ validity_adult_years: 10, validity_minor_years: 5, renewal_window_days: 90, min_age: 0, deposit_scope: 'COMMUNE', order: 0 }}
        columns={[
          { key: 'code', label: t('admin.code'), render: (r) => tr(r, 'name', lang) },
          { key: 'v', label: t('admin.validity'), render: (r) => `${r.validity_adult_years} / ${r.validity_minor_years}` },
          { key: 'renewal_window_days', label: t('admin.renewalWindow') },
          { key: 'min_age', label: t('admin.minAge') },
          { key: 'deposit_scope', label: t('admin.scope'), render: (r) => t(`scope.${r.deposit_scope}`) },
        ]} />
      <CrudTable title={t('admin.proceduresList')} endpoint="/admin/procedures/" fields={procFields} defaults={{ duration_minutes: 15, active: true }}
        columns={[
          { key: 'document_type_code', label: t('fields.document_type'), render: (r) => t(`docs.${r.document_type_code}`) },
          { key: 'request_type', label: t('admin.requestType'), render: (r) => t(`requestTypes.${r.request_type}`) },
          { key: 'duration_minutes', label: t('admin.duration'), render: (r) => `${r.duration_minutes}${r.duration_minutes_enrolled ? ` / ${r.duration_minutes_enrolled}` : ''} min` },
          { key: 'active', label: t('admin.active') },
        ]} />
    </div>
  )
}

export function AdminRules() {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const [procs, setProcs] = useState([])
  const [proc, setProc] = useState('')
  useEffect(() => { api.get('/admin/procedures/').then(({ data }) => setProcs(data)) }, [])
  const procLabel = (p) => `${t(`docs.${p.document_type_code}`)} – ${t(`requestTypes.${p.request_type}`)}`
  const params = useMemo(() => (proc ? { procedure: proc } : undefined), [proc])
  const fields = useMemo(() => [
    { name: 'procedure', label: t('admin.procedure'), type: 'select', required: true, numeric: true, full: true, options: procs.map((p) => ({ value: p.id, label: procLabel(p) })) },
    ...labels(t),
    { name: 'condition', label: t('admin.condition'), type: 'condition' },
    { name: 'mandatory', label: t('admin.mandatory'), type: 'checkbox' },
    { name: 'order', label: t('admin.order'), type: 'number' },
    { name: 'legal_reference', label: t('admin.legalRef'), full: true },
    { name: 'last_verified', label: t('admin.lastVerified'), type: 'date' },
  ], [t, procs]) // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <div className="space-y-4">
      <PageTitle title={t('nav.rules')} subtitle={t('admin.rulesHint')} />
      <div className="max-w-md">
        <Select value={proc} onChange={(e) => setProc(e.target.value)}>
          <option value="">{t('admin.allProcedures')}</option>
          {procs.map((p) => <option key={p.id} value={p.id}>{procLabel(p)}</option>)}
        </Select>
      </div>
      <CrudTable title={t('admin.rulesList')} endpoint="/admin/rules/" params={params} fields={fields}
        defaults={{ procedure: proc ? Number(proc) : null, condition: {}, mandatory: true, order: 10 }}
        columns={[
          { key: 'procedure_label', label: t('admin.procedure'), render: (r) => { const p = procs.find((x) => x.id === r.procedure); return p ? procLabel(p) : '' } },
          { key: 'label', label: t('admin.label'), render: (r) => tr(r, 'label', lang) },
          { key: 'condition', label: t('admin.condition'), render: (r) => <ConditionBadges condition={r.condition} /> || '—' },
          { key: 'legal_reference', label: t('admin.legalRef'), render: (r) => r.legal_reference ? <Badge color="amber">{r.legal_reference}</Badge> : <Badge color="green">{t('admin.verified')}</Badge> },
        ]} />
    </div>
  )
}

export function AdminTerritory() {
  const { t, i18n } = useTranslation()
  const { user } = useAuth()
  const lang = i18n.language
  const [tab, setTab] = useState('communes')
  const [procs, setProcs] = useState([])
  useEffect(() => { api.get('/admin/procedures/').then(({ data }) => setProcs(data)) }, [])
  const communeOpt = { optionsUrl: '/admin/communes/', optionLabel: (c) => tr(c, 'name', lang), numeric: true }
  const WEEKDAYS = [0, 1, 2, 3, 4, 5, 6]
  // administrateur de wilaya : ses communes (coordonnées seulement), ses guichets et ses horaires
  const scoped = !!user?.admin_wilaya
  const tabs = scoped ? ['communes', 'guichets', 'hours'] : ['communes', 'guichets', 'hours', 'holidays', 'wilayas']

  const config = {
    wilayas: {
      endpoint: '/admin/wilayas/', fields: [{ name: 'code', label: t('admin.code'), required: true }, ...names(t)],
      columns: [{ key: 'code', label: t('admin.code') }, { key: 'n', label: t('admin.name'), render: (r) => tr(r, 'name', lang) }],
    },
    communes: {
      endpoint: '/admin/communes/', canCreate: !scoped, canDelete: !scoped,
      fields: [{ name: 'wilaya', label: t('fields.wilaya'), type: 'select', required: true, numeric: true, optionsUrl: '/admin/wilayas/', optionLabel: (w) => `${w.code} – ${tr(w, 'name', lang)}` },
        { name: 'code', label: t('admin.code'), required: true }, ...names(t),
        { name: 'address', label: t('admin.address'), full: true }, { name: 'phone', label: t('fields.phone') }],
      columns: [{ key: 'code', label: t('admin.code') }, { key: 'n', label: t('admin.name'), render: (r) => tr(r, 'name', lang) },
        { key: 'w', label: t('fields.wilaya'), render: (r) => tr(r.wilaya_detail, 'name', lang) },
        { key: 'd', label: t('admin.display'), render: (r) => <a className="text-brand-700 underline" href={`/display/${r.id}`} target="_blank" rel="noreferrer">{t('admin.openDisplay')}</a> }],
    },
    guichets: {
      endpoint: '/admin/guichets/',
      fields: [{ name: 'commune', label: t('fields.commune'), type: 'select', required: true, ...communeOpt },
        { name: 'number', label: t('admin.number'), type: 'number', required: true }, { name: 'label', label: t('admin.label') },
        { name: 'procedures', label: t('admin.proceduresHandled'), type: 'multi', options: procs.map((p) => ({ value: p.id, label: `${t(`docs.${p.document_type_code}`)} – ${t(`requestTypes.${p.request_type}`)}` })) },
        { name: 'active', label: t('admin.active'), type: 'checkbox' }],
      defaults: { procedures: [], active: true },
      columns: [{ key: 'commune_name', label: t('fields.commune') }, { key: 'number', label: t('admin.number') },
        { key: 'p', label: t('admin.proceduresHandled'), render: (r) => r.procedures.length }, { key: 'active', label: t('admin.active') }],
    },
    hours: {
      endpoint: '/admin/working-hours/',
      fields: [{ name: 'commune', label: t('fields.commune'), type: 'select', required: true, ...communeOpt },
        { name: 'weekday', label: t('admin.weekday'), type: 'select', required: true, numeric: true, options: WEEKDAYS.map((d) => ({ value: d, label: t(`weekdays.${d}`) })) },
        { name: 'start', label: t('admin.start'), type: 'time', required: true }, { name: 'end', label: t('admin.end'), type: 'time', required: true },
        { name: 'period_start', label: t('admin.periodStart'), type: 'date' }, { name: 'period_end', label: t('admin.periodEnd'), type: 'date' },
        { name: 'period_label', label: t('admin.periodLabel'), full: true }],
      columns: [{ key: 'commune_name', label: t('fields.commune') }, { key: 'weekday', label: t('admin.weekday'), render: (r) => t(`weekdays.${r.weekday}`) },
        { key: 'h', label: t('admin.hours'), render: (r) => `${hhmm(r.start)} – ${hhmm(r.end)}` },
        { key: 'p', label: t('admin.period'), render: (r) => r.period_start ? <Badge color="violet">{r.period_label || `${r.period_start} → ${r.period_end}`}</Badge> : t('admin.normal') }],
    },
    holidays: {
      endpoint: '/admin/holidays/',
      fields: [{ name: 'date', label: t('fields.date'), type: 'date', required: true }, ...labels(t),
        { name: 'commune', label: t('admin.communeEmptyNational'), type: 'select', ...communeOpt }, { name: 'recurring', label: t('admin.recurring'), type: 'checkbox' }],
      columns: [{ key: 'date', label: t('fields.date') }, { key: 'l', label: t('admin.label'), render: (r) => tr(r, 'label', lang) },
        { key: 'c', label: t('fields.commune'), render: (r) => r.commune ? r.commune : <Badge color="green">{t('admin.national')}</Badge> }, { key: 'recurring', label: t('admin.recurring') }],
    },
  }
  const c = config[tab]
  return (
    <div className="space-y-4">
      <PageTitle title={t('nav.territory')} subtitle={scoped ? t('admin.wilayaScope', { name: tr(user.admin_wilaya, 'name', lang) }) : undefined} />
      <div className="inline-flex flex-wrap rounded-xl bg-slate-100 p-1">
        {tabs.map((k) => <button key={k} onClick={() => setTab(k)} className={cx('rounded-lg px-4 py-2 text-sm font-semibold', tab === k ? 'bg-white shadow' : 'text-slate-600')}>{t(`admin.tabs.${k}`)}</button>)}
      </div>
      <CrudTable key={tab} title={t(`admin.tabs.${tab}`)} {...c} />
    </div>
  )
}

export function AdminAgents() {
  const { t } = useTranslation()
  const fields = useMemo(() => [
    { name: 'last_name', label: t('fields.last_name'), required: true }, { name: 'first_name', label: t('fields.first_name'), required: true },
    { name: 'email', label: t('fields.email'), type: 'email', required: true, ltr: true }, { name: 'phone', label: t('fields.phone'), ltr: true },
    { name: 'guichet', label: t('admin.guichet'), type: 'select', required: true, numeric: true, optionsUrl: '/admin/guichets/', optionLabel: (g) => `${g.commune_name} – ${g.number}` },
    { name: 'language', label: t('admin.language'), type: 'select', required: true, options: [{ value: 'ar', label: 'العربية' }, { value: 'fr', label: 'Français' }, { value: 'en', label: 'English' }] },
    { name: 'active', label: t('admin.active'), type: 'checkbox' },
  ], [t])
  return (
    <div className="space-y-4">
      <PageTitle title={t('nav.agents')} subtitle={t('admin.agentsHint')} />
      <CrudTable title={t('nav.agents')} endpoint="/admin/agents/" fields={fields} defaults={{ language: 'ar', active: true }} deleteLabel={t('admin.deactivate')}
        columns={[
          { key: 'n', label: t('admin.name'), render: (r) => `${r.last_name} ${r.first_name}` },
          { key: 'email', label: t('fields.email') },
          { key: 'guichet_label', label: t('admin.guichet') },
          { key: 'active', label: t('admin.active') },
        ]} />
    </div>
  )
}
