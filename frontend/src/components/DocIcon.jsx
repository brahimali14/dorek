import { BookOpen, Car, IdCard } from 'lucide-react'

const ICONS = { CNIBE: IdCard, PASSPORT: BookOpen, DRIVING_LICENSE: Car }

export default function DocIcon({ code, className = 'size-6' }) {
  const Icon = ICONS[code] || IdCard
  return <Icon className={className} />
}
