import { Pencil, Plus, Trash2 } from 'lucide-react'
import { useCallback, useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import api from '../api/client'
import { apiError } from '../utils/format'
import { Alert, Badge, Button, Card, Empty, Field, Input, Modal, Select, Spinner, Textarea } from './ui'

const REASONS = ['EXPIRATION', 'LOSS_THEFT', 'DAMAGED', 'CIVIL_STATUS', 'MINOR_19']

/** Éditeur structuré de la condition JSON d'une règle de pièce. */
function ConditionEditor({ value, onChange }) {
  const { t } = useTranslation()
  const v = value || {}
  const set = (key, val) => {
    const next = { ...v }
    if (val === '' || val === null || (Array.isArray(val) && val.length === 0)) delete next[key]
    else next[key] = val
    onChange(next)
  }
  const tri = (key) => (
    <Select value={v[key] === undefined ? '' : String(v[key])} onChange={(e) => set(key, e.target.value === '' ? '' : e.target.value === 'true')}>
      <option value="">{t('admin.any')}</option>
      <option value="true">{t('common.yes')}</option>
      <option value="false">{t('common.no')}</option>
    </Select>
  )
  return (
    <div className="space-y-3 rounded-xl bg-slate-50 p-4">
      <div className="grid gap-3 sm:grid-cols-3">
        <Field label={t('admin.cond.is_minor')}>{tri('is_minor')}</Field>
        <Field label={t('admin.cond.has_biometric')}>{tri('has_biometric')}</Field>
        <Field label={t('admin.cond.reason')}>
          <Select value={v.reason || ''} onChange={(e) => set('reason', e.target.value)}>
            <option value="">{t('admin.any')}</option>
            {REASONS.map((r) => <option key={r} value={r}>{t(`reasons.${r}`)}</option>)}
          </Select>
        </Field>
      </div>
      <Field label={t('admin.cond.reason_in')}>
        <div className="flex flex-wrap gap-3">
          {REASONS.map((r) => (
            <label key={r} className="flex items-center gap-1 text-sm">
              <input type="checkbox" className="accent-brand-600" checked={(v.reason_in || []).includes(r)}
                onChange={(e) => set('reason_in', e.target.checked ? [...(v.reason_in || []), r] : (v.reason_in || []).filter((x) => x !== r))} />
              {t(`reasons.${r}`)}
            </label>
          ))}
        </div>
      </Field>
    </div>
  )
}

function FieldInput({ field, value, onChange, options }) {
  const { t } = useTranslation()
  const common = { required: field.required, value: value ?? '', onChange: (e) => onChange(e.target.value) }
  switch (field.type) {
    case 'number': return <Input type="number" min={0} {...common} onChange={(e) => onChange(e.target.value === '' ? null : Number(e.target.value))} />
    case 'date': return <Input type="date" {...common} onChange={(e) => onChange(e.target.value || null)} />
    case 'time': return <Input type="time" {...common} />
    case 'textarea': return <Textarea {...common} />
    case 'checkbox': return <input type="checkbox" className="size-5 accent-brand-600" checked={!!value} onChange={(e) => onChange(e.target.checked)} />
    case 'condition': return <ConditionEditor value={value} onChange={onChange} />
    case 'select':
      return (
        <Select {...common} onChange={(e) => onChange(e.target.value === '' ? null : (field.numeric ? Number(e.target.value) : e.target.value))}>
          {!field.required && <option value="">—</option>}
          {field.required && <option value="">{t('common.choose')}</option>}
          {(options || []).map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
        </Select>
      )
    case 'multi':
      return (
        <div className="grid max-h-48 gap-1 overflow-y-auto rounded-xl border border-slate-200 p-3 sm:grid-cols-2">
          {(options || []).map((o) => (
            <label key={o.value} className="flex items-center gap-2 text-sm">
              <input type="checkbox" className="accent-brand-600" checked={(value || []).includes(o.value)}
                onChange={(e) => onChange(e.target.checked ? [...(value || []), o.value] : (value || []).filter((x) => x !== o.value))} />
              {o.label}
            </label>
          ))}
        </div>
      )
    default: return <Input type={field.type || 'text'} {...common} dir={field.ltr ? 'ltr' : undefined} />
  }
}

/**
 * Table CRUD générique pour l'administration.
 * fields: [{ name, label, type, required, options | optionsUrl + optionLabel, numeric, full }]
 */
export default function CrudTable({ title, endpoint, columns, fields, defaults = {}, params, deleteLabel, rowActions, canCreate = true, canDelete = true }) {
  const { t } = useTranslation()
  const [rows, setRows] = useState(null)
  const [form, setForm] = useState(null)
  const [error, setError] = useState('')
  const [options, setOptions] = useState({})

  const load = useCallback(() => api.get(endpoint, { params }).then(({ data }) => setRows(data.results || data)), [endpoint, params])
  useEffect(() => { setRows(null); load() }, [load])
  // les options distantes ne sont rechargées que si la liste des URL change (pas à chaque rendu)
  const fieldsRef = useRef(fields)
  fieldsRef.current = fields
  const optionKey = fields.filter((f) => f.optionsUrl).map((f) => `${f.name}:${f.optionsUrl}`).join('|')
  useEffect(() => {
    fieldsRef.current.filter((f) => f.optionsUrl).forEach((f) => {
      api.get(f.optionsUrl).then(({ data }) => setOptions((o) => ({
        ...o, [f.name]: (data.results || data).map((x) => ({ value: x.id, label: fieldsRef.current.find((g) => g.name === f.name).optionLabel(x) })),
      })))
    })
  }, [optionKey])

  const save = async (e) => {
    e.preventDefault(); setError('')
    try {
      if (form.id) await api.put(`${endpoint}${form.id}/`, form)
      else await api.post(endpoint, form)
      setForm(null); load()
    } catch (err) { setError(apiError(err, t)) }
  }
  const remove = async (row) => {
    if (!window.confirm(t('common.confirmDelete'))) return
    try { await api.delete(`${endpoint}${row.id}/`); load() } catch (err) { setError(apiError(err, t)) }
  }

  return (
    <Card className="p-0">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-5 py-4">
        <h2 className="text-lg font-bold">{title}</h2>
        {canCreate && <Button size="sm" onClick={() => { setError(''); setForm({ ...defaults }) }}><Plus className="size-4" /> {t('common.add')}</Button>}
      </div>
      {!form && <Alert className="m-4">{error}</Alert>}
      {!rows ? <Spinner /> : rows.length === 0 ? <div className="p-5"><Empty>{t('common.empty')}</Empty></div> : (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-slate-50 text-start text-xs uppercase text-slate-500">
              <tr>{columns.map((c) => <th key={c.key} className="px-4 py-3 text-start font-semibold">{c.label}</th>)}<th /></tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {rows.map((row) => (
                <tr key={row.id} className="hover:bg-slate-50">
                  {columns.map((c) => (
                    <td key={c.key} className="px-4 py-3">
                      {c.render ? c.render(row) : typeof row[c.key] === 'boolean' ? <Badge color={row[c.key] ? 'green' : 'slate'}>{row[c.key] ? t('common.yes') : t('common.no')}</Badge> : row[c.key]}
                    </td>
                  ))}
                  <td className="whitespace-nowrap px-4 py-3 text-end">
                    {rowActions?.(row, load)}
                    <button className="rounded-lg p-2 text-slate-500 hover:bg-slate-100" onClick={() => { setError(''); setForm(row) }}><Pencil className="size-4" /></button>
                    {canDelete && <button className="rounded-lg p-2 text-red-600 hover:bg-red-50" title={deleteLabel} onClick={() => remove(row)}><Trash2 className="size-4" /></button>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <Modal open={!!form} onClose={() => setForm(null)} title={form?.id ? t('common.edit') : t('common.add')} wide>
        {form && (
          <form onSubmit={save} className="space-y-4">
            <div className="grid gap-4 sm:grid-cols-2">
              {fields.map((f) => (
                <Field key={f.name} label={f.label} className={f.full || ['condition', 'multi', 'textarea'].includes(f.type) ? 'sm:col-span-2' : ''}>
                  <FieldInput field={f} value={form[f.name]} options={f.options || options[f.name]} onChange={(v) => setForm((x) => ({ ...x, [f.name]: v }))} />
                </Field>
              ))}
            </div>
            <Alert>{error}</Alert>
            <div className="flex justify-end gap-2">
              <Button type="button" variant="ghost" onClick={() => setForm(null)}>{t('common.cancel')}</Button>
              <Button type="submit">{t('common.save')}</Button>
            </div>
          </form>
        )}
      </Modal>
    </Card>
  )
}
