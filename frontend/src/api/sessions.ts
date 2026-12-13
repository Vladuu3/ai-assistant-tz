import axios from 'axios'
import type { Health, Session, SessionSummary } from '../types'

const api = axios.create({ baseURL: '/api' })
const chain = axios.create({ timeout: 180_000 })

function fileToBase64(file: File) {
  return new Promise<string>((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => {
      const value = String(reader.result || '')
      resolve(value.includes(',') ? value.split(',')[1] : value)
    }
    reader.onerror = () => reject(reader.error)
    reader.readAsDataURL(file)
  })
}

export const sessionApi = {
  health: () => api.get<Health>('/health').then((response) => response.data),
  list: () => api.get<SessionSummary[]>('/sessions').then((response) => response.data),
  create: (title?: string) =>
    api.post<Session>('/sessions', title ? { title } : {}).then((response) => response.data),
  get: (id: string) => api.get<Session>(`/sessions/${id}`).then((response) => response.data),
  upload: async (id: string, file: File) => {
    const contentBase64 = await fileToBase64(file)
    const response = await chain.post<Session>('/webhook/tz-upload', {
      sessionId: id,
      filename: file.name,
      contentBase64,
    })
    return response.data
  },
  answer: (id: string, text: string) =>
    chain.post<Session>('/webhook/tz-message', { sessionId: id, text }).then((response) => response.data),
  generate: (id: string) =>
    chain.post<Session>('/webhook/tz-generate', { sessionId: id }).then((response) => response.data),
  remove: (id: string) => api.delete(`/sessions/${id}`),
}

export function documentUrl(id: string) {
  return `/api/sessions/${id}/document`
}

export function errorText(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const detail = error.response?.data?.detail
    if (typeof detail === 'string') return detail
    const message = error.response?.data?.message
    if (typeof message === 'string' && message) return message
    if (error.response?.status === 404) return 'N8N не запущен или схема «Собрать задание» не включена.'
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
