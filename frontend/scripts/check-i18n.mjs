// Vérifie que toutes les clés de traduction utilisées existent dans ar, fr et en,
// et que les trois fichiers ont exactement la même structure.
import { readFileSync, readdirSync, statSync } from 'node:fs'
import { join } from 'node:path'

const root = new URL('../src/', import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1')
const locales = Object.fromEntries(['ar', 'fr', 'en'].map((l) => [l, JSON.parse(readFileSync(join(root, 'i18n/locales', `${l}.json`), 'utf8'))]))

const flat = (obj, prefix = '') => Object.entries(obj).flatMap(([k, v]) => (typeof v === 'object' ? flat(v, `${prefix}${k}.`) : [`${prefix}${k}`]))
const keys = Object.fromEntries(Object.entries(locales).map(([l, o]) => [l, new Set(flat(o))]))

const files = []
const walk = (dir) => readdirSync(dir).forEach((f) => { const p = join(dir, f); statSync(p).isDirectory() ? walk(p) : /\.jsx?$/.test(f) && files.push(p) })
walk(root)

const used = new Set()
for (const f of files) {
  const src = readFileSync(f, 'utf8')
  for (const m of src.matchAll(/\bt\(\s*['"]([a-zA-Z0-9_.]+)['"]/g)) used.add(m[1])
}

let problems = 0
for (const k of used) for (const l of Object.keys(keys)) if (!keys[l].has(k)) { console.log(`manquante [${l}] ${k}`); problems++ }
for (const l of ['ar', 'en']) {
  for (const k of keys.fr) if (!keys[l].has(k)) { console.log(`absente de ${l} : ${k}`); problems++ }
  for (const k of keys[l]) if (!keys.fr.has(k)) { console.log(`en trop dans ${l} : ${k}`); problems++ }
}
console.log(`${used.size} clés statiques utilisées, ${keys.fr.size} clés par langue, ${problems} problème(s).`)
process.exit(problems ? 1 : 0)
