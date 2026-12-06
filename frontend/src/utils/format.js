const LOCALES = { ar: 'ar-DZ-u-nu-latn', fr: 'fr-FR', en: 'en-GB' }

/** Champ traduit d'un objet de l'API : obj.name_ar / name_fr / name_en. */
export function tr(obj, field, lang) {
  if (!obj) return ''
  return obj[`${field}_${lang}`] || obj[`${field}_fr`] || ''
}

export function formatDate(value, lang, opts = { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' }) {
  if (!value) return ''
  const d = typeof value === 'string' && value.length === 10 ? new Date(`${value}T12:00:00`) : new Date(value)
  return new Intl.DateTimeFormat(LOCALES[lang] || 'fr-FR', opts).format(d)
}

export function formatShortDate(value, lang) {
  return formatDate(value, lang, { day: '2-digit', month: 'short', year: 'numeric' })
}

export function formatDateTime(value, lang) {
  return formatDate(value, lang, { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' })
}

export const hhmm = (t) => (t ? t.slice(0, 5) : '')

export function isoDate(d) {
  const p = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`
}

/** Message d'erreur traduit à partir d'une réponse de l'API. */
export function apiError(err, t) {
  const data = err?.response?.data
  if (!data) return t('errors.network')
  if (data.code) return t(`errors.${data.code}`, { ...data.params, defaultValue: t('errors.generic') })
  if (data.detail) return t(`errors.detail.${data.detail}`, { defaultValue: data.detail })
  if (typeof data === 'object') {
    return Object.entries(data)
      .map(([field, msgs]) => {
        const list = Array.isArray(msgs) ? msgs : [msgs]
        const label = t(`fields.${field}`, { defaultValue: field })
        return `${label} : ${list.map((m) => t(`errors.${String(m).split(':')[0]}`, { defaultValue: String(m) })).join(', ')}`
      })
      .join(' · ')
  }
  return t('errors.generic')
}
