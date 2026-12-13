export type SessionStatus = 'collecting' | 'ready' | 'generated'

export interface Project {
  id: number
  name: string
  description: string
  customer: string
  documentCount: number
  sessionCount: number
  createdAt: string
  updatedAt: string
}

export interface DocumentItem {
  id: number
  projectId: number
  filename: string
  contentType: string
  size: number
  charCount: number
  pages: number
  warnings: string[]
  createdAt: string
}

export interface Message {
  id: number
  role: 'user' | 'assistant' | 'system'
  content: string
  createdAt: string
}

export interface Progress {
  filled: number
  total: number
  percent: number
}

export interface SessionSummary {
  id: number
  projectId: number
  status: SessionStatus
  progress: Progress
  currentQuestion: string | null
  createdAt: string
  updatedAt: string
}

export interface AsIsStep {
  id: number
  name: string
  description: string
  actor: string
  equipment: string
  inputs: string
  outputs: string
  duration: string
  manual: boolean
  painPoints: string[]
  source: string
}

export interface AsIs {
  summary: string
  steps: AsIsStep[]
  painPoints: string[]
}

export interface ToBeChange {
  stepId: number | null
  change: string
  automation: string
  effect: string
}

export interface ToBe {
  goal: string
  changes: ToBeChange[]
  automatedFunctions: string[]
}

export interface Structure {
  asIs: AsIs
  toBe: ToBe
  manualOperations: string[]
  openQuestions: string[]
  specialists: string[]
}

export interface TzDocument {
  id: number
  sessionId: number
  version: number
  filename: string
  downloadUrl: string
  createdAt: string
}

export interface Session extends SessionSummary {
  messages: Message[]
  brief: Record<string, unknown>
  structure: Structure | null
  tzDocuments: TzDocument[]
}

export interface ProjectDetail extends Project {
  documents: DocumentItem[]
  sessions: SessionSummary[]
}

export interface DemoCase {
  key: string
  title: string
  description: string
}

export interface Health {
  status: string
  version: string
  llmProvider: string
}
