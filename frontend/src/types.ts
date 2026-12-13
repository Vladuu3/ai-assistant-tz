export type Status = 'interview' | 'ready' | 'generated'
export type ParameterKind = 'temperature' | 'pressure' | 'time'

export interface Parameter {
  kind: ParameterKind
  raw: string
  context: string
}

export interface Suggestions {
  summary: string
  manualOperations: string[]
}

export interface ChatMessage {
  role: 'user' | 'assistant'
  text: string
  createdAt: string
}

export interface SessionFile {
  filename: string
  charCount: number
  ocrPages: number
  warnings: string[]
}

export interface Session {
  id: string
  title: string
  createdAt: string
  status: Status
  questionIndex: number
  questionCount: number
  currentQuestion: string | null
  slots: Record<string, string>
  parameters: Parameter[]
  suggestions: Suggestions
  messages: ChatMessage[]
  files: SessionFile[]
  excerpt: string
  hasDocument: boolean
  modelWarning: string | null
  activeAgent: string | null
}

export interface SessionSummary {
  id: string
  title: string
  createdAt: string
  status: Status
  fileCount: number
  hasDocument: boolean
}

export interface Health {
  ok: boolean
  ollama: boolean
  model: string
  tesseract: boolean
  ocrLanguages: string[]
}
