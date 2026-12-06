import { Users } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import api from '../../api/client'
import i18n, { applyDirection } from '../../i18n'

/** Écran de salle : trilingue en permanence, rafraîchi toutes les 5 secondes, sans connexion. */
export default function Display() {
  const { communeId } = useParams()
  const [data, setData] = useState(null)
  const [now, setNow] = useState(new Date())

  useEffect(() => {
    document.documentElement.dir = 'ltr'
    const load = () => api.get(`/display/${communeId}/`).then(({ data }) => setData(data)).catch(() => {})
    load()
    const poll = setInterval(load, 5000)
    const clock = setInterval(() => setNow(new Date()), 1000)
    return () => { clearInterval(poll); clearInterval(clock); applyDirection(i18n.language) }
  }, [communeId])

  const latest = data?.serving?.[0]
  return (
    <div className="flex min-h-screen flex-col bg-slate-950 text-white">
      <header className="flex items-center justify-between bg-brand-700 px-10 py-5">
        <div className="flex items-center gap-4">
          <img src="/favicon.svg" alt="" className="size-14" />
          <div>
            <div className="text-3xl font-extrabold">{data?.commune.name_ar} · {data?.commune.name_fr}</div>
            <div className="text-lg text-white/70">دورك · Dorek</div>
          </div>
        </div>
        <div className="text-5xl font-bold tabular-nums">{now.toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' })}</div>
      </header>
      <main className="grid flex-1 gap-8 p-10 lg:grid-cols-3">
        <section className="pulse-ring flex flex-col items-center justify-center rounded-3xl bg-brand-600 p-10 text-center lg:col-span-2">
          <div className="text-2xl text-white/80">الرقم المنادى · Numéro appelé · Now serving</div>
          {latest ? (
            <>
              <div className="my-6 whitespace-nowrap font-mono text-5xl font-extrabold tracking-wider md:text-7xl xl:text-8xl" dir="ltr">{latest.code}</div>
              <div className="text-5xl font-bold">الشباك · Guichet · Counter {latest.guichet}</div>
            </>
          ) : <div className="my-10 text-5xl font-bold text-white/60">—</div>}
        </section>
        <section className="flex flex-col gap-4">
          <div className="rounded-3xl bg-slate-800 p-6">
            <div className="mb-2 flex items-center gap-3 text-xl text-white/70"><Users className="size-7" /> في الانتظار · En attente · Waiting</div>
            <div className="text-7xl font-extrabold">{data?.waiting ?? '—'}</div>
          </div>
          <div className="flex-1 rounded-3xl bg-slate-800 p-6">
            <div className="mb-4 text-xl text-white/70">قيد الخدمة · En cours · In progress</div>
            <ul className="space-y-3">
              {(data?.serving || []).map((s) => (
                <li key={s.code} className="flex items-center justify-between rounded-xl bg-slate-700 px-4 py-3 text-2xl">
                  <span className="font-mono font-bold">{s.code}</span>
                  <span className="rounded-lg bg-brand-600 px-3 py-1 font-bold">{s.guichet}</span>
                </li>
              ))}
            </ul>
          </div>
        </section>
      </main>
    </div>
  )
}
