import { Baby, FileText, Pencil, Plus, Search, Trash2, UserRound } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import api from '../../api/client'
import DocIcon from '../../components/DocIcon'
import { Alert, Badge, Button, Card, Empty, Field, Input, Modal, PageTitle, Select } from '../../components/ui'
import { apiError, formatShortDate, tr } from '../../utils/format'

const EMPTY_CHILD = { first_name: '', last_name: '', nin: '', birth_date: '', relation: '' }
const STATE_COLOR = { VALID: 'green', RENEWABLE: 'amber', EXPIRED: 'red' }

/** Dossier du citoyen au guichet : l'agent retrouve le parent par son NIN, contrôle les originaux
 *  (livret de famille, documents) et les enregistre. Le citoyen ne fait que consulter. */
export default function AgentChildren() {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const [nin, setNin] = useState('')
  const [citizen, setCitizen] = useState(null)
  const [types, setTypes] = useState([])
  const [searchError, setSearchError] = useState('')
  const [child, setChild] = useState(null)
  const [doc, setDoc] = useState(null)
  const [error, setError] = useState('')
  const [saved, setSaved] = useState('')

  useEffect(() => { api.get('/guide/').then(({ data }) => setTypes(data)) }, [])

  const lookup = async (value) => {
    const { data } = await api.get('/agent/citizen/', { params: { nin: value } })
    setCitizen(data)
  }

  const search = async (e) => {
    e.preventDefault(); setSearchError(''); setSaved(''); setCitizen(null)
    if (!/^\d{18}$/.test(nin)) return setSearchError(t('errors.nin_format'))
    try { await lookup(nin) } catch (err) { setSearchError(apiError(err, t)) }
  }

  const run = async (fn, message) => {
    setError('')
    try {
      await fn()
      setSaved(message); setChild(null); setDoc(null)
      await lookup(citizen.nin)
    } catch (err) { setError(apiError(err, t)) }
  }

  const saveChild = (e) => {
    e.preventDefault()
    if (!/^\d{18}$/.test(child.nin)) return setError(t('errors.nin_format'))
    run(() => (child.id ? api.put(`/agent/dependents/${child.id}/`, child) : api.post('/agent/dependents/', { ...child, guardian: citizen.id })),
      t('agentChildren.saved', { name: child.first_name }))
  }

  const saveDoc = (e) => {
    e.preventDefault()
    const payload = { ...doc, user: citizen.id, dependent: doc.dependent || null, issue_date: doc.issue_date || null }
    run(() => (doc.id ? api.put(`/agent/citizen-documents/${doc.id}/`, payload) : api.post('/agent/citizen-documents/', payload)),
      t('agentChildren.docSaved'))
  }

  const remove = (url) => window.confirm(t('common.confirmDelete')) && run(() => api.delete(url), '')

  const holder = (d) => (d.dependent ? citizen.dependents.find((c) => c.id === d.dependent)?.first_name : `${citizen.first_name} (${t('agentChildren.parent')})`)
  const setC = (k) => (e) => setChild({ ...child, [k]: e.target.value })
  const setD = (k) => (e) => setDoc({ ...doc, [k]: e.target.type === 'checkbox' ? e.target.checked : e.target.value })

  return (
    <div>
      <PageTitle title={t('agentChildren.title')} subtitle={t('agentChildren.subtitle')} />

      <Card className="mb-6 max-w-xl">
        <form onSubmit={search} className="flex items-end gap-2">
          <Field label={t('agentChildren.parentNin')} className="flex-1">
            <Input required inputMode="numeric" maxLength={18} value={nin} dir="ltr" className="font-mono"
              onChange={(e) => setNin(e.target.value.replace(/\D/g, ''))} />
          </Field>
          <Button type="submit"><Search className="size-4" /> {t('agentChildren.search')}</Button>
        </form>
        <Alert className="mt-3">{searchError}</Alert>
      </Card>

      {citizen && (
        <div className="space-y-6">
          <Card className="flex flex-wrap items-center gap-4">
            <div className="rounded-xl bg-brand-50 p-3 text-brand-700"><UserRound className="size-6" /></div>
            <div className="flex-1">
              <div className="text-xs font-semibold uppercase text-slate-500">{t('agentChildren.parent')}</div>
              <div className="font-bold">{citizen.last_name} {citizen.first_name}</div>
              <div className="font-mono text-sm" dir="ltr">{citizen.nin}</div>
            </div>
          </Card>

          {saved && <Alert kind="success">{saved}</Alert>}

          <section>
            <div className="mb-3 flex items-center justify-between gap-3">
              <h2 className="text-lg font-bold">{t('agentChildren.children')}</h2>
              <Button size="sm" onClick={() => { setError(''); setSaved(''); setChild(EMPTY_CHILD) }}><Plus className="size-4" /> {t('children.add')}</Button>
            </div>
            {citizen.dependents.length === 0 ? <Empty icon={Baby}>{t('children.none')}</Empty> : (
              <div className="grid gap-3 md:grid-cols-2">
                {citizen.dependents.map((c) => (
                  <Card key={c.id} className="flex items-center gap-4">
                    <div className="rounded-xl bg-violet-50 p-3 text-violet-700"><Baby className="size-6" /></div>
                    <div className="flex-1">
                      <div className="font-bold">{c.first_name} {c.last_name}</div>
                      <div className="font-mono text-xs text-slate-500" dir="ltr">{c.nin}</div>
                      <div className="text-sm text-slate-500">{formatShortDate(c.birth_date, lang)} · {t('book.childAge', { age: c.age })} {c.relation && `· ${c.relation}`}</div>
                      {!c.is_minor && <Badge color="amber">{t('children.adult')}</Badge>}
                    </div>
                    <button className="rounded-lg p-2 text-slate-500 hover:bg-slate-100" title={t('common.edit')} onClick={() => { setError(''); setChild(c) }}><Pencil className="size-4" /></button>
                    <button className="rounded-lg p-2 text-red-600 hover:bg-red-50" onClick={() => remove(`/agent/dependents/${c.id}/`)}><Trash2 className="size-4" /></button>
                  </Card>
                ))}
              </div>
            )}
          </section>

          <section>
            <div className="mb-3 flex items-center justify-between gap-3">
              <h2 className="text-lg font-bold">{t('agentChildren.documents')}</h2>
              <Button size="sm" onClick={() => {
                setError(''); setSaved('')
                setDoc({ document_type: types[0]?.id || '', dependent: '', number: '', issue_date: '', expiry_date: '', biometric_captured: true })
              }}><Plus className="size-4" /> {t('agentChildren.addDocument')}</Button>
            </div>
            {citizen.documents.length === 0 ? <Empty icon={FileText}>{t('documents.none')}</Empty> : (
              <div className="grid gap-3 md:grid-cols-2">
                {citizen.documents.map((d) => (
                  <Card key={d.id} className="flex items-center gap-4">
                    <div className="rounded-xl bg-sky-50 p-3 text-sky-700"><DocIcon code={d.document_type_detail.code} /></div>
                    <div className="flex-1">
                      <div className="font-bold">{tr(d.document_type_detail, 'name', lang)}</div>
                      <div className="text-sm text-slate-500">{holder(d)} · N° <span dir="ltr">{d.number}</span></div>
                      <div className="mt-1 flex flex-wrap items-center gap-2 text-sm">
                        <Badge color={STATE_COLOR[d.state]}>{t(`docState.${d.state}`)}</Badge>
                        <span className="text-slate-500">{t('documents.expires', { date: formatShortDate(d.expiry_date, lang) })}</span>
                      </div>
                    </div>
                    <button className="rounded-lg p-2 text-slate-500 hover:bg-slate-100" title={t('common.edit')}
                      onClick={() => { setError(''); setDoc({ ...d, dependent: d.dependent || '', issue_date: d.issue_date || '' }) }}><Pencil className="size-4" /></button>
                    <button className="rounded-lg p-2 text-red-600 hover:bg-red-50" onClick={() => remove(`/agent/citizen-documents/${d.id}/`)}><Trash2 className="size-4" /></button>
                  </Card>
                ))}
              </div>
            )}
          </section>
        </div>
      )}

      <Modal open={!!child} onClose={() => setChild(null)} title={child?.id ? t('common.edit') : t('children.add')}>
        {child && (
          <form onSubmit={saveChild} className="space-y-4">
            <Alert kind="info">{t('agentChildren.checkBooklet')}</Alert>
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label={t('fields.last_name')}><Input required value={child.last_name} onChange={setC('last_name')} /></Field>
              <Field label={t('fields.first_name')}><Input required value={child.first_name} onChange={setC('first_name')} /></Field>
              <Field label={t('fields.nin')}><Input required inputMode="numeric" maxLength={18} value={child.nin} onChange={setC('nin')} dir="ltr" /></Field>
              <Field label={t('fields.birth_date')}><Input type="date" required value={child.birth_date} onChange={setC('birth_date')} /></Field>
            </div>
            <Field label={t('fields.relation')}><Input value={child.relation} onChange={setC('relation')} placeholder={t('children.relationHint')} /></Field>
            <Alert>{error}</Alert>
            <div className="flex justify-end gap-2"><Button variant="ghost" type="button" onClick={() => setChild(null)}>{t('common.cancel')}</Button><Button type="submit">{t('common.save')}</Button></div>
          </form>
        )}
      </Modal>

      <Modal open={!!doc} onClose={() => setDoc(null)} title={doc?.id ? t('common.edit') : t('agentChildren.addDocument')}>
        {doc && (
          <form onSubmit={saveDoc} className="space-y-4">
            <Alert kind="info">{t('agentChildren.checkOriginal')}</Alert>
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label={t('fields.document_type')}>
                <Select required value={doc.document_type} onChange={setD('document_type')}>
                  {types.map((dt) => <option key={dt.id} value={dt.id}>{tr(dt, 'name', lang)}</option>)}
                </Select>
              </Field>
              <Field label={t('fields.holder')}>
                <Select value={doc.dependent} onChange={setD('dependent')}>
                  <option value="">{citizen.first_name} {citizen.last_name}</option>
                  {citizen.dependents.map((c) => <option key={c.id} value={c.id}>{c.first_name} {c.last_name}</option>)}
                </Select>
              </Field>
              <Field label={t('fields.number')}><Input required value={doc.number} onChange={setD('number')} dir="ltr" /></Field>
              <Field label={t('fields.issue_date')}><Input type="date" value={doc.issue_date} onChange={setD('issue_date')} /></Field>
              <Field label={t('fields.expiry_date')}><Input type="date" required value={doc.expiry_date} onChange={setD('expiry_date')} /></Field>
            </div>
            <label className="flex items-center gap-2 text-sm"><input type="checkbox" className="accent-brand-600" checked={doc.biometric_captured} onChange={setD('biometric_captured')} /> {t('fields.biometric_captured')}</label>
            <Alert>{error}</Alert>
            <div className="flex justify-end gap-2"><Button variant="ghost" type="button" onClick={() => setDoc(null)}>{t('common.cancel')}</Button><Button type="submit">{t('common.save')}</Button></div>
          </form>
        )}
      </Modal>
    </div>
  )
}
