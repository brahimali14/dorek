import { Html5Qrcode } from 'html5-qrcode'
import { useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'

/** Lecteur QR par caméra. Appelle onScan(texte) une fois par code lu. */
export default function QrScanner({ onScan }) {
  const { t } = useTranslation()
  const ref = useRef(null)
  const [error, setError] = useState('')
  const last = useRef({ text: '', at: 0 })

  useEffect(() => {
    const id = 'qr-reader'
    const scanner = new Html5Qrcode(id)
    ref.current = scanner
    scanner
      .start({ facingMode: 'environment' }, { fps: 10, qrbox: { width: 240, height: 240 } }, (text) => {
        const now = Date.now()
        if (text === last.current.text && now - last.current.at < 4000) return
        last.current = { text, at: now }
        onScan(text)
      })
      .catch(() => setError(t('agent.cameraError')))
    return () => {
      if (scanner.isScanning) scanner.stop().then(() => scanner.clear()).catch(() => {})
    }
  }, [onScan, t])

  return (
    <div>
      <div id="qr-reader" className="overflow-hidden rounded-xl bg-slate-900" />
      {error && <p className="mt-2 text-sm text-alert-500">{error}</p>}
    </div>
  )
}
