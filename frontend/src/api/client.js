import axios from 'axios'
import i18n from '../i18n'

const api = axios.create({ baseURL: '/api' })

export const tokens = {
  get access() { return localStorage.getItem('access') },
  get refresh() { return localStorage.getItem('refresh') },
  set(access, refresh) {
    if (access) localStorage.setItem('access', access)
    if (refresh) localStorage.setItem('refresh', refresh)
  },
  clear() { localStorage.removeItem('access'); localStorage.removeItem('refresh') },
}

api.interceptors.request.use((config) => {
  if (tokens.access) config.headers.Authorization = `Bearer ${tokens.access}`
  config.headers['Accept-Language'] = i18n.language
  return config
})

let refreshing = null
api.interceptors.response.use(
  (r) => r,
  async (error) => {
    const original = error.config
    if (error.response?.status === 401 && tokens.refresh && !original._retry && !original.url.includes('/auth/')) {
      original._retry = true
      try {
        refreshing = refreshing || axios.post('/api/auth/refresh/', { refresh: tokens.refresh })
        const { data } = await refreshing
        tokens.set(data.access, data.refresh)
        original.headers.Authorization = `Bearer ${data.access}`
        return api(original)
      } catch {
        tokens.clear()
        window.dispatchEvent(new Event('dorek:logout'))
      } finally {
        refreshing = null
      }
    }
    return Promise.reject(error)
  },
)

/** Télécharge une ressource protégée (PDF, .ics, PNG) avec le jeton. */
export async function downloadFile(url, filename) {
  const { data } = await api.get(url, { responseType: 'blob' })
  const href = URL.createObjectURL(data)
  const a = document.createElement('a')
  a.href = href
  a.download = filename
  a.click()
  URL.revokeObjectURL(href)
}

export default api
