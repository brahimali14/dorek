import i18n from 'i18next'
import { initReactI18next } from 'react-i18next'
import ar from './locales/ar.json'
import fr from './locales/fr.json'
import en from './locales/en.json'

export const LANGS = [
  { code: 'ar', label: 'العربية', dir: 'rtl' },
  { code: 'fr', label: 'Français', dir: 'ltr' },
  { code: 'en', label: 'English', dir: 'ltr' },
]

const saved = localStorage.getItem('lang')
const initial = LANGS.some((l) => l.code === saved) ? saved : 'ar'

export function applyDirection(lang) {
  const def = LANGS.find((l) => l.code === lang) || LANGS[0]
  document.documentElement.lang = def.code
  document.documentElement.dir = def.dir
}

i18n.use(initReactI18next).init({
  resources: { ar: { translation: ar }, fr: { translation: fr }, en: { translation: en } },
  lng: initial,
  fallbackLng: 'fr',
  interpolation: { escapeValue: false },
})

applyDirection(initial)
i18n.on('languageChanged', (lng) => {
  localStorage.setItem('lang', lng)
  applyDirection(lng)
})

export default i18n
