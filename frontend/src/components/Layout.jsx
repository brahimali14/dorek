import { Bell, Globe, LogOut, Menu, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import api from '../api/client'
import { homeFor, useAuth } from '../auth/AuthContext'
import { LANGS } from '../i18n'
import { cx } from './ui'

const NAV = {
  CITIZEN: [
    ['/citizen', 'nav.dashboard', true], ['/citizen/book', 'nav.book'], ['/citizen/appointments', 'nav.appointments'],
    ['/citizen/children', 'nav.children'], ['/citizen/documents', 'nav.documents'],
  ],
  AGENT: [['/agent', 'nav.counter', true], ['/agent/ready', 'nav.ready'], ['/agent/citizens', 'nav.agentChildren']],
  // 4e valeur : page du référentiel national, masquée à un administrateur de wilaya
  ADMIN: [
    ['/admin', 'nav.stats', true], ['/admin/procedures', 'nav.procedures', false, true], ['/admin/rules', 'nav.rules', false, true],
    ['/admin/territory', 'nav.territory'], ['/admin/agents', 'nav.agents'], ['/admin/suspended', 'nav.suspended'],
    ['/admin/audit', 'nav.audit'], ['/admin/settings', 'nav.settings', false, true],
  ],
}

export function Logo({ light }) {
  return (
    <Link to="/" className="flex items-center gap-2">
      <img src="/favicon.svg" alt="" className="size-9" />
      <span className={cx('text-xl font-extrabold leading-none', light ? 'text-white' : 'text-brand-700')}>
        دورك <span className="font-semibold opacity-70">Dorek</span>
      </span>
    </Link>
  )
}

export function LanguageSwitcher() {
  const { i18n } = useTranslation()
  const { changeLanguage } = useAuth()
  return (
    <div className="flex items-center gap-1 rounded-xl bg-white/10 p-1">
      <Globe className="mx-1 size-4 opacity-80" />
      {LANGS.map((l) => (
        <button
          key={l.code}
          onClick={() => changeLanguage(l.code)}
          className={cx('rounded-lg px-2 py-1 text-sm font-semibold transition', i18n.language === l.code ? 'bg-white text-brand-700' : 'hover:bg-white/20')}
        >
          {l.code === 'ar' ? 'ع' : l.code.toUpperCase()}
        </button>
      ))}
    </div>
  )
}

function NotificationBell() {
  const [count, setCount] = useState(0)
  const location = useLocation()
  useEffect(() => {
    api.get('/notifications/unread-count/').then(({ data }) => setCount(data.count)).catch(() => {})
  }, [location.pathname])
  return (
    <Link to="/citizen/notifications" className="relative rounded-lg p-2 hover:bg-white/15" aria-label="notifications">
      <Bell className="size-5" />
      {count > 0 && <span className="absolute -top-0.5 -end-0.5 rounded-full bg-alert-500 px-1.5 text-[10px] font-bold">{count}</span>}
    </Link>
  )
}

export default function Layout() {
  const { t } = useTranslation()
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const [open, setOpen] = useState(false)
  const location = useLocation()
  useEffect(() => setOpen(false), [location.pathname])
  const items = user ? (NAV[user.role] || []).filter(([, , , national]) => !(national && user.admin_wilaya)) : []

  return (
    <div className="flex min-h-screen flex-col">
      <header className="no-print sticky top-0 z-40 bg-brand-700 text-white shadow">
        <div className="h-1 bg-gradient-to-r from-brand-500 via-white to-alert-500" />
        <div className="mx-auto flex max-w-7xl items-center gap-4 px-4 py-3">
          <Logo light />
          <nav className="hidden flex-1 items-center gap-1 lg:flex">
            {items.map(([to, key, end]) => (
              <NavLink key={to} to={to} end={end}
                className={({ isActive }) => cx('rounded-lg px-3 py-2 text-sm font-semibold transition', isActive ? 'bg-white/20' : 'hover:bg-white/10')}>
                {t(key)}
              </NavLink>
            ))}
          </nav>
          <div className="ms-auto flex items-center gap-2">
            <LanguageSwitcher />
            {user ? (
              <>
                {user.role === 'CITIZEN' && <NotificationBell />}
                <Link to={user.role === 'CITIZEN' ? '/citizen/profile' : homeFor(user)} className="hidden rounded-lg px-2 py-1 text-sm hover:bg-white/10 md:block">
                  {user.first_name || user.email}
                </Link>
                <button onClick={() => { logout(); navigate('/') }} className="rounded-lg p-2 hover:bg-white/15" title={t('nav.logout')}>
                  <LogOut className="size-5" />
                </button>
                {items.length > 0 && (
                  <button className="rounded-lg p-2 hover:bg-white/15 lg:hidden" onClick={() => setOpen(!open)} aria-label="menu">
                    {open ? <X className="size-5" /> : <Menu className="size-5" />}
                  </button>
                )}
              </>
            ) : (
              <>
                <Link to="/login" className="rounded-lg px-3 py-2 text-sm font-semibold hover:bg-white/10">{t('nav.login')}</Link>
                <Link to="/register" className="hidden rounded-lg bg-white px-3 py-2 text-sm font-bold text-brand-700 sm:block">{t('nav.register')}</Link>
              </>
            )}
          </div>
        </div>
        {open && (
          <nav className="flex flex-col gap-1 border-t border-white/10 px-4 py-3 lg:hidden">
            {items.map(([to, key, end]) => (
              <NavLink key={to} to={to} end={end} className={({ isActive }) => cx('rounded-lg px-3 py-2 font-semibold', isActive ? 'bg-white/20' : '')}>
                {t(key)}
              </NavLink>
            ))}
          </nav>
        )}
      </header>
      <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-8">
        <Outlet />
      </main>
      <footer className="no-print border-t border-slate-200 bg-white py-6 text-center text-sm text-slate-500">
        {t('footer.text')} · <Link to="/guide" className="text-brand-700 hover:underline">{t('nav.guide')}</Link>
      </footer>
    </div>
  )
}
