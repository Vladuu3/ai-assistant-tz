import axios from 'axios'
import type {
  DemoCase,
  DocumentItem,
  Health,
  Project,
  ProjectDetail,
  Session,
  Structure,
  TzDocument,
} from '../types'

export const api = axios.create({ baseURL: '/api/v1' })

export interface ProjectInput {
  name: string
  description?: string
  customer?: string
}

export const projectsApi = {
  list: (q?: string) =>
    api.get<Project[]>('/projects', { params: q ? { q } : undefined }).then(r => r.data),
  get: (id: number) => api.get<ProjectDetail>(`/projects/${id}`).then(r => r.data),
  create: (data: ProjectInput) =>
    api.post<Project>('/projects', data).then(r => r.data),
  remove: (id: number) => api.delete(`/projects/${id}`),
  demoCases: () => api.get<DemoCase[]>('/demo-cases').then(r => r.data),
  createDemo: (key: string) =>
    api.post<Project>('/projects/demo', null, { params: { case: key } }).then(r => r.data),
  upload: (projectId: number, files: File[]) => {
    const form = new FormData()
    files.forEach(file => form.append('files', file))
    return api
      .post<DocumentItem[]>(`/projects/${projectId}/documents`, form)
      .then(r => r.data)
  },
  removeDocument: (documentId: number) => api.delete(`/documents/${documentId}`),
}

export const sessionsApi = {
  create: (projectId: number) =>
    api.post<Session>(`/projects/${projectId}/sessions`).then(r => r.data),
  get: (id: number) => api.get<Session>(`/sessions/${id}`).then(r => r.data),
  remove: (id: number) => api.delete(`/sessions/${id}`),
  send: (id: number, content: string) =>
    api.post<{ message: unknown; session: Session }>(`/sessions/${id}/messages`, { content }),
  buildStructure: (id: number) =>
    api.post<Structure>(`/sessions/${id}/structure`).then(r => r.data),
  generate: (id: number) =>
    api.post<TzDocument>(`/sessions/${id}/generate`).then(r => r.data),
}

export const systemApi = {
  health: () => api.get<Health>('/health').then(r => r.data),
}

export function errorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const detail = error.response?.data?.detail
    if (typeof detail === 'string') return detail
    if (Array.isArray(detail)) {
      return detail.map(item => item?.msg ?? String(item)).join('; ')
    }
    if (error.code === 'ERR_NETWORK') {
      return 'Backend недоступен. Запустите сервер на порту 8000.'
    }
    return error.message
  }
  return error instanceof Error ? error.message : 'Неизвестная ошибка'
}
