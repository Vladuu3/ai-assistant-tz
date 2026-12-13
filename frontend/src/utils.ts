import type { SessionStatus } from './types'

export const STATUS_LABELS: Record<SessionStatus, string> = {
  collecting: 'Сбор данных',
  ready: 'Готово к структурированию',
  generated: 'ТЗ сформировано',
}

export const STATUS_COLORS: Record<SessionStatus, string> = {
  collecting: 'blue',
  ready: 'yellow',
  generated: 'green',
}

export function formatDate(value: string): string {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return date.toLocaleString('ru-RU', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

export function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} Б`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} КБ`
  return `${(bytes / (1024 * 1024)).toFixed(1)} МБ`
}
