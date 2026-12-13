import { useEffect, useRef, useState } from 'react'
import { useParams } from 'react-router-dom'
import {
  Alert, Badge, Button, Group, Loader, Paper, Progress, Stack, Text, Textarea, Title,
} from '@mantine/core'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { documentUrl, errorText, sessionApi } from '../api/sessions'
import type { ParameterKind, Session } from '../types'

const KIND: Record<ParameterKind, string> = {
  temperature: 'Температура',
  pressure: 'Давление',
  time: 'Время',
}

const AGENTS: { id: string; label: string }[] = [
  { id: 'parser', label: 'Парсер' },
  { id: 'detective', label: 'Детектив' },
  { id: 'classifier', label: 'Классификатор' },
  { id: 'facilitator', label: 'Фасилитатор' },
  { id: 'structurer', label: 'Структурировщик' },
  { id: 'minimizer', label: 'Минимайзер' },
  { id: 'translator', label: 'Переводчик' },
  { id: 'documentalist', label: 'Документалист' },
]

export function SessionPage() {
  const { id = '' } = useParams()
  const queryClient = useQueryClient()
  const [draft, setDraft] = useState('')
  const [localError, setLocalError] = useState('')
  const [waiting, setWaiting] = useState(false)
  const bottomRef = useRef<HTMLDivElement>(null)
  const fileRef = useRef<HTMLInputElement>(null)

  const session = useQuery({
    queryKey: ['session', id],
    queryFn: () => sessionApi.get(id),
    enabled: Boolean(id),
    refetchInterval: waiting ? 1000 : false,
  })

  const refresh = (next: Session) => {
    queryClient.setQueryData(['session', id], next)
    queryClient.invalidateQueries({ queryKey: ['sessions'] })
  }

  const upload = useMutation({
    mutationFn: (file: File) => sessionApi.upload(id, file),
    onMutate: () => setWaiting(true),
    onSuccess: (next) => {
      refresh(next)
      setLocalError('')
    },
    onError: (error) => setLocalError(errorText(error)),
    onSettled: () => setWaiting(false),
  })

  const answer = useMutation({
    mutationFn: (text: string) => sessionApi.answer(id, text),
    onMutate: () => setWaiting(true),
    onSuccess: (next) => {
      refresh(next)
      setDraft('')
      setLocalError('')
    },
    onError: (error) => setLocalError(errorText(error)),
    onSettled: () => setWaiting(false),
  })

  const generate = useMutation({
    mutationFn: () => sessionApi.generate(id),
    onMutate: () => setWaiting(true),
    onSuccess: (next) => {
      refresh(next)
      setLocalError('')
    },
    onError: (error) => setLocalError(errorText(error)),
    onSettled: () => setWaiting(false),
  })

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }, [session.data?.messages.length])

  const sendFile = (file: File) => upload.mutate(file)
  const data = session.data
  const warnings = data?.files.flatMap((file) => file.warnings) ?? []

  if (session.isLoading) return <Loader mt="xl" color="copper" />
  if (session.isError || !data) {
    return <Alert color="red" mt="xl">{errorText(session.error)}</Alert>
  }

  const progress = (data.questionIndex / data.questionCount) * 100

  return (
    <div className="workspace">
      <Stack gap="md">
        <Stack gap={4}>
          <Text size="xs" tt="uppercase" fw={700} c="ink.6" style={{ letterSpacing: '0.12em' }}>
            Вопрос {Math.min(data.questionIndex + 1, data.questionCount)} из {data.questionCount}
          </Text>
          <Title order={2}>{data.title}</Title>
          <Group gap="xs">
            {AGENTS.map((agent) => (
              <Badge
                key={agent.id}
                variant={data.activeAgent === agent.id ? 'filled' : 'light'}
                color={data.activeAgent === agent.id ? 'copper' : 'ink'}
              >
                {agent.label}
              </Badge>
            ))}
          </Group>
          {waiting && (
            <Text size="sm">
              Сейчас работает: {AGENTS.find((agent) => agent.id === data.activeAgent)?.label || 'цепочка N8N'}
            </Text>
          )}
          <Progress value={progress} color="copper" />
        </Stack>

        <Paper p="md" style={{ background: 'rgba(255,255,255,0.78)' }}>
          <Stack gap="sm">
            {data.messages.map((message, index) => (
              <Group key={`${message.createdAt}-${index}`} justify={message.role === 'user' ? 'flex-end' : 'flex-start'}>
                <Paper
                  p="sm"
                  maw="88%"
                  style={{
                    background: message.role === 'user' ? '#1f4e5f' : '#fffdf8',
                    border: message.role === 'user' ? 'none' : '1px solid #e0d9cc',
                  }}
                >
                  <Text size="sm" c={message.role === 'user' ? '#f3efe4' : '#1c2430'} style={{ whiteSpace: 'pre-wrap' }}>
                    {message.text}
                  </Text>
                </Paper>
              </Group>
            ))}
            <div ref={bottomRef} />
          </Stack>
        </Paper>

        {data.status === 'interview' && (
          <Stack gap="xs">
            <Textarea
              autosize
              minRows={3}
              placeholder="Ответ технолога"
              value={draft}
              onChange={(event) => setDraft(event.currentTarget.value)}
              onKeyDown={(event) => {
                if (event.key === 'Enter' && !event.shiftKey) {
                  event.preventDefault()
                  if (draft.trim()) answer.mutate(draft)
                }
              }}
            />
            <Group justify="space-between">
              <Text size="xs" c="dimmed">Enter отправляет ответ, Shift+Enter переносит строку.</Text>
              <Button loading={answer.isPending} disabled={!draft.trim()} onClick={() => answer.mutate(draft)}>
                Ответить
              </Button>
            </Group>
          </Stack>
        )}

        {data.status !== 'interview' && (
          <Group>
            <Button loading={generate.isPending} onClick={() => generate.mutate()}>
              {data.hasDocument ? 'Собрать заново' : 'Собрать документ'}
            </Button>
            {data.hasDocument && (
              <Button component="a" href={documentUrl(data.id)} variant="default">
                Скачать DOCX
              </Button>
            )}
          </Group>
        )}

        {(localError || data.modelWarning) && (
          <Alert color={localError ? 'red' : 'yellow'}>{localError || data.modelWarning}</Alert>
        )}
      </Stack>

      <Stack gap="md">
        <Paper
          p="md"
          withBorder
          onDragOver={(event) => event.preventDefault()}
          onDrop={(event) => {
            event.preventDefault()
            const file = event.dataTransfer.files?.[0]
            if (file) sendFile(file)
          }}
          style={{ background: 'rgba(255,255,255,0.78)', borderStyle: 'dashed' }}
        >
          <Stack gap="xs">
            <Text fw={700}>Документы</Text>
            <Text size="sm" c="dimmed">PDF, DOCX или TXT. Скан тоже можно перетащить сюда.</Text>
            <input
              ref={fileRef}
              hidden
              type="file"
              accept=".pdf,.docx,.txt,application/pdf"
              onChange={(event) => {
                const file = event.target.files?.[0]
                if (file) sendFile(file)
                event.target.value = ''
              }}
            />
            <Button variant="default" loading={upload.isPending} onClick={() => fileRef.current?.click()}>
              Выбрать файл
            </Button>
            {data.files.map((file) => (
              <Text key={file.filename} size="sm">
                {file.filename} · {file.charCount} симв.
                {file.ocrPages ? ` · OCR ${file.ocrPages}` : ''}
              </Text>
            ))}
            {warnings.map((warning) => (
              <Text key={warning} size="sm" c="orange.9">{warning}</Text>
            ))}
          </Stack>
        </Paper>

        <Paper p="md" style={{ background: 'rgba(255,255,255,0.78)' }}>
          <Stack gap="xs">
            <Text fw={700}>Режимные параметры</Text>
            {!data.parameters.length && <Text size="sm" c="dimmed">Пока не найдены.</Text>}
            {data.parameters.map((item) => (
              <Group key={`${item.kind}-${item.raw}`} gap="xs" align="flex-start" wrap="nowrap">
                <Badge color="ink" variant="light">{KIND[item.kind]}</Badge>
                <Text size="sm">{item.raw}</Text>
              </Group>
            ))}
          </Stack>
        </Paper>

        {data.suggestions.summary && (
          <Paper p="md" style={{ background: '#fffdf8', borderLeft: '3px solid #b85c38' }}>
            <Stack gap="xs">
              <Text fw={700}>Из документа</Text>
              <Text size="sm">{data.suggestions.summary}</Text>
              {data.suggestions.manualOperations.map((item) => (
                <Text key={item} size="sm">— {item}</Text>
              ))}
            </Stack>
          </Paper>
        )}
      </Stack>
    </div>
  )
}
