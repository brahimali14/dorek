import { BellRing, CalendarCheck, ClipboardCheck, QrCode, ShieldCheck, Timer } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { homeFor, useAuth } from '../../auth/AuthContext'
import DocIcon from '../../components/DocIcon'

const DOCS = ['CNIBE', 'PASSPORT', 'DRIVING_LICENSE']

export default function Home() {
  const { t } = useTranslation()
  const { user } = useAuth()
  const steps = [
    [ClipboardCheck, 'home.step1'], [CalendarCheck, 'home.step2'], [QrCode, 'home.step3'], [BellRing, 'home.step4'],
  ]
  return (
    <div className="space-y-16">
      <section className="overflow-hidden rounded-3xl bg-gradient-to-br from-brand-700 via-brand-600 to-brand-500 px-6 py-14 text-white shadow-lg md:px-12">
        <div className="max-w-2xl">
          <span className="inline-flex items-center gap-2 rounded-full bg-white/15 px-3 py-1 text-sm font-semibold">
            <ShieldCheck className="size-4" /> {t('home.badge')}
          </span>
          <h1 className="mt-5 text-4xl font-extrabold leading-tight md:text-5xl">{t('home.title')}</h1>
          <p className="mt-4 text-lg text-white/85">{t('home.subtitle')}</p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Link to={user ? (user.role === 'CITIZEN' ? '/citizen/book' : homeFor(user)) : '/register'}
              className="rounded-xl bg-white px-6 py-3.5 text-lg font-bold text-brand-700 shadow hover:bg-brand-50">
              {t('home.cta')}
            </Link>
            <Link to="/guide" className="rounded-xl border border-white/40 px-6 py-3.5 text-lg font-semibold hover:bg-white/10">
              {t('home.ctaGuide')}
            </Link>
          </div>
        </div>
      </section>

      <section>
        <h2 className="mb-6 text-2xl font-bold">{t('home.docsTitle')}</h2>
        <div className="grid gap-4 md:grid-cols-3">
          {DOCS.map((code) => (
            <div key={code} className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm transition hover:-translate-y-0.5 hover:shadow-md">
              <div className="mb-4 inline-flex rounded-xl bg-brand-50 p-3 text-brand-700"><DocIcon code={code} className="size-8" /></div>
              <h3 className="text-lg font-bold">{t(`docs.${code}`)}</h3>
              <p className="mt-1 text-sm text-slate-500">{t('home.docsHint')}</p>
            </div>
          ))}
        </div>
      </section>

      <section>
        <h2 className="mb-6 text-2xl font-bold">{t('home.howTitle')}</h2>
        <ol className="grid gap-4 md:grid-cols-4">
          {steps.map(([Icon, key], i) => (
            <li key={key} className="relative rounded-2xl bg-white p-6 shadow-sm ring-1 ring-slate-200">
              <span className="absolute -top-3 start-5 rounded-full bg-brand-600 px-3 py-0.5 text-sm font-bold text-white">{i + 1}</span>
              <Icon className="mb-3 size-7 text-brand-600" />
              <h3 className="font-bold">{t(`${key}.title`)}</h3>
              <p className="mt-1 text-sm text-slate-500">{t(`${key}.text`)}</p>
            </li>
          ))}
        </ol>
      </section>

      <section className="grid gap-4 md:grid-cols-3">
        {[[Timer, 'home.f1'], [QrCode, 'home.f2'], [BellRing, 'home.f3']].map(([Icon, key]) => (
          <div key={key} className="flex gap-4 rounded-2xl bg-brand-50 p-6">
            <Icon className="size-7 shrink-0 text-brand-700" />
            <div>
              <h3 className="font-bold text-brand-800">{t(`${key}.title`)}</h3>
              <p className="mt-1 text-sm text-brand-800/80">{t(`${key}.text`)}</p>
            </div>
          </div>
        ))}
      </section>
    </div>
  )
}
