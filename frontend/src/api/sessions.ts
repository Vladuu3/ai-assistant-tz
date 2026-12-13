import axios from 'axios'
import type { Health, Session, SessionSummary } from '../types'

const api = axios.create({ baseURL: '/api' })

export const sessionApi = {
  health: () => api.get<Health>('/health').then((response) => response.data),
  list: () => api.get<SessionSummary[]>('/sessions').then((response) => response.data),
  create: (title?: string) =>
    api.post<Session>('/sessions', title ? { title } : {}).then((response) => response.data),
  get: (id: string) => api.get<Session>(`/sessions/${id}`).then((response) => response.data),
  upload: (id: string, file: File) => {
    const body = new FormData()
    body.append('file', file)
    return api
      .post<Session>(`/sessions/${id}/files`, body, { timeout: 180_000 })
      .then((response) => response.data)
  },
  analyze: (id: string) =>
    api.post<Session>(`/sessions/${id}/analyze`, null, { timeout: 180_000 }).then((response) => response.data),
  answer: (id: string, text: string) =>
    api.post<Session>(`/sessions/${id}/messages`, { text }).then((response) => response.data),
  generate: (id: string) =>
    api.post<Session>(`/sessions/${id}/generate`, null, { timeout: 180_000 }).then((response) => response.data),
  remove: (id: string) => api.delete(`/sessions/${id}`),
}

export function documentUrl(id: string) {
  return `/api/sessions/${id}/document`
}

export function errorText(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const detail = error.response?.data?.detail
    if (typeof detail === 'string') return detail
    if (Array.isArray(detail)) {
      const messages = detail
        .map((item) => (typeof item?.msg === 'string' ? item.msg : ''))
        .filter(Boolean)
      if (messages.length) return messages.join('; ')
    }
    if (!error.response) return 'Сервер не запущен. Поднимите API на порту 8000.'
  }
  return 'Не удалось выполнить запрос'
}
