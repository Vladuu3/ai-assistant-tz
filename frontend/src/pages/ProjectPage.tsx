import { useState } from 'react'
import {
  Alert,
  Badge,
  Button,
  Divider,
  FileInput,
  Grid,
  Group,
  Loader,
  Paper,
  Progress,
  Select,
  Stack,
  Text,
  Title,
} from '@mantine/core'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { modals } from '@mantine/modals'
import { notifications } from '@mantine/notifications'
import { useNavigate, useParams } from 'react-router-dom'
import { ChatPanel } from '../components/ChatPanel'
import { StructureView } from '../components/StructureView'
import { errorMessage, projectsApi, sessionsApi } from '../api/client'
import { formatDate, formatSize, STATUS_COLORS, STATUS_LABELS } from '../utils'

export function ProjectPage() {
  const params = useParams()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const projectId = Number(params.id)

  const [files, setFiles] = useState<File[]>([])
  const [selectedSessionId, setSelectedSessionId] = useState<number | null>(null)

  const projectQuery = useQuery({
    queryKey: ['project', projectId],
    queryFn: () => projectsApi.get(projectId),
    enabled: Number.isFinite(projectId),
  })

  const project = projectQuery.data
  const sessions = project?.sessions ?? []
  const selectedSession = sessions.find(item => item.id === selectedSessionId)
  const activeSessionId = selectedSession?.id ?? sessions[0]?.id ?? null

  const sessionQuery = useQuery({
    queryKey: ['session', activeSessionId],
    queryFn: () => sessionsApi.get(activeSessionId as number),
    enabled: activeSessionId !== null,
  })
  const session = sessionQuery.data

  const invalidateProject = () =>
    queryClient.invalidateQueries({ queryKey: ['project', projectId] })

  const upload = useMutation({
    mutationFn: (list: File[]) => projectsApi.upload(projectId, list),
    onSuccess: documents => {
      setFiles([])
      invalidateProject()
      notifications.show({
        message: `Загружено документов: ${documents.length}`,
        color: 'green',
      })
    },
    onError: error => {
      notifications.show({ message: errorMessage(error), color: 'red' })
    },
  })

  const createSession = useMutation({
    mutationFn: () => sessionsApi.create(projectId),
    onSuccess: created => {
      setSelectedSessionId(created.id)
      invalidateProject()
      notifications.show({ message: 'Диалог начат', color: 'green' })
    },
    onError: error => {
      notifications.show({ message: errorMessage(error), color: 'red' })
    },
  })

  const removeSession = useMutation({
    mutationFn: (sessionId: number) => sessionsApi.remove(sessionId),
    onSuccess: async (_response, sessionId) => {
      queryClient.removeQueries({ queryKey: ['session', sessionId] })
      setSelectedSessionId(null)
      await invalidateProject()
      notifications.show({ message: 'Диалог удалён', color: 'green' })
    },
    onError: error => {
      notifications.show({ message: errorMessage(error), color: 'red' })
    },
  })

  const send = useMutation({
    mutationFn: (content: string) => sessionsApi.send(activeSessionId as number, content),
    onSuccess: response => {
      queryClient.setQueryData(['session', activeSessionId], response.data.session)
      invalidateProject()
    },
    onError: error => {
      notifications.show({ message: errorMessage(error), color: 'red' })
    },
  })

  const buildStructure = useMutation({
    mutationFn: () => sessionsApi.buildStructure(activeSessionId as number),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['session', activeSessionId] })
      invalidateProject()
      notifications.show({ message: 'Структура AS-IS/TO-BE сформирована', color: 'green' })
    },
    onError: error => {
      notifications.show({ message: errorMessage(error), color: 'red' })
    },
  })

  const generateTz = useMutation({
    mutationFn: () => sessionsApi.generate(activeSessionId as number),
    onSuccess: tz => {
      queryClient.invalidateQueries({ queryKey: ['session', activeSessionId] })
      invalidateProject()
      notifications.show({
        message: `ТЗ версии ${tz.version} сформировано`,
        color: 'green',
      })
    },
    onError: error => {
      notifications.show({ message: errorMessage(error), color: 'red' })
    },
  })

  const removeDocument = useMutation({
    mutationFn: (documentId: number) => projectsApi.removeDocument(documentId),
    onSuccess: () => {
      invalidateProject()
      notifications.show({ message: 'Документ удалён', color: 'green' })
    },
    onError: error => {
      notifications.show({ message: errorMessage(error), color: 'red' })
    },
  })

  const removeProject = useMutation({
    mutationFn: () => projectsApi.remove(projectId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['projects'] })
      notifications.show({ message: 'Проект удалён', color: 'green' })
      navigate('/archive')
    },
    onError: error => {
      notifications.show({ message: errorMessage(error), color: 'red' })
    },
  })

  const confirmRemoveSession = () => {
    if (!session) return
    modals.openConfirmModal({
      title: 'Удалить диалог?',
      children: (
        <Text size="sm">
          Диалог №{session.id} будет удалён вместе с ответами, структурой AS-IS/TO-BE
          и сформированными версиями ТЗ. Действие необратимо.
        </Text>
      ),
      labels: { confirm: 'Удалить', cancel: 'Отмена' },
      confirmProps: { color: 'red' },
      onConfirm: () => removeSession.mutate(session.id),
    })
  }

  const confirmDeleteProject = () => {
    if (!project) return
    modals.openConfirmModal({
      title: 'Удалить проект?',
      children: (
        <Text size="sm">
          Проект «{project.name}» и все связанные данные будут удалены без возможности
          восстановления.
        </Text>
      ),
      labels: { confirm: 'Удалить', cancel: 'Отмена' },
      confirmProps: { color: 'red' },
      onConfirm: () => removeProject.mutate(),
    })
  }

  const confirmDeleteDocument = (documentId: number, filename: string) => {
    modals.openConfirmModal({
      title: 'Удалить документ?',
      children: <Text size="sm">Файл «{filename}» будет удалён из проекта.</Text>,
      labels: { confirm: 'Удалить', cancel: 'Отмена' },
      confirmProps: { color: 'red' },
      onConfirm: () => removeDocument.mutate(documentId),
    })
  }

  if (!Number.isFinite(projectId)) {
    return (
      <Alert color="red" title="Некорректный идентификатор проекта">
        Вернитесь в архив и выберите проект заново.
      </Alert>
    )
  }

  if (projectQuery.isLoading) {
    return (
      <Group justify="center" py="xl">
        <Loader />
      </Group>
    )
  }

  if (projectQuery.isError || !project) {
    return (
      <Stack>
        <Alert color="red" title="Не удалось открыть проект">
          {errorMessage(projectQuery.error)}
        </Alert>
        <Group>
          <Button variant="default" onClick={() => navigate('/archive')}>
            В архив
          </Button>
        </Group>
      </Stack>
    )
  }

  const sessionDisabled = session?.status === 'generated'

  return (
    <Stack gap="lg">
      <Paper withBorder p="lg" radius="md">
        <Group justify="space-between" align="flex-start" wrap="nowrap">
          <Stack gap={6}>
            <Group gap="sm">
              <Title order={2}>{project.name}</Title>
              <Badge variant="light">{project.documentCount} документов</Badge>
              <Badge variant="light" color="grape">
                {project.sessionCount} диалогов
              </Badge>
            </Group>
            <Text c="dimmed">{project.description || 'Описание не заполнено.'}</Text>
            <Group gap="lg">
              <Text size="sm">
                <Text span c="dimmed">
                  Заказчик:{' '}
                </Text>
                {project.customer || 'не указан'}
              </Text>
              <Text size="sm">
                <Text span c="dimmed">
                  Создан:{' '}
                </Text>
                {formatDate(project.createdAt)}
              </Text>
            </Group>
          </Stack>
          <Group gap="xs" wrap="nowrap">
            <Button variant="default" onClick={() => navigate('/archive')}>
              К архиву
            </Button>
            <Button color="red" variant="subtle" onClick={confirmDeleteProject}>
              Удалить
            </Button>
          </Group>
        </Group>
      </Paper>

      <Grid gap="lg">
        <Grid.Col span={{ base: 12, lg: 5 }}>
          <Paper withBorder p="lg" radius="md">
            <Group justify="space-between" mb="md">
              <Title order={3}>Документы</Title>
              <Badge variant="light">{project.documents.length}</Badge>
            </Group>

            <FileInput
              multiple
              clearable
              accept=".docx,.pdf,.txt,.md"
              label="Файлы процесса"
              description="DOCX, PDF, TXT или MD · до 20 МБ на файл"
              placeholder="Выберите один или несколько файлов"
              value={files}
              onChange={value =>
                setFiles(Array.isArray(value) ? value : value ? [value] : [])
              }
            />
            <Button
              mt="sm"
              fullWidth
              onClick={() => upload.mutate(files)}
              loading={upload.isPending}
              disabled={files.length === 0}
            >
              Загрузить документы
            </Button>

            <Divider my="md" />

            {project.documents.length === 0 ? (
              <Text size="sm" c="dimmed">
                Документы ещё не загружены. Можно начать диалог и ответить на вопросы
                вручную.
              </Text>
            ) : (
              <Stack gap="sm">
                {project.documents.map(document => (
                  <Paper key={document.id} withBorder p="sm" radius="sm">
                    <Group justify="space-between" align="flex-start" wrap="nowrap">
                      <Stack gap={2}>
                        <Text size="sm" fw={500}>
                          {document.filename}
                        </Text>
                        <Text size="xs" c="dimmed">
                          {formatSize(document.size)} · {document.charCount} символов
                          {document.pages > 0 ? ` · ${document.pages} стр.` : ''}
                        </Text>
                      </Stack>
                      <Button
                        size="compact-xs"
                        variant="subtle"
                        color="red"
                        onClick={() =>
                          confirmDeleteDocument(document.id, document.filename)
                        }
                      >
                        Удалить
                      </Button>
                    </Group>
                    {document.warnings.map(warning => (
                      <Alert key={warning} color="yellow" mt="xs" p="xs">
                        <Text size="xs">{warning}</Text>
                      </Alert>
                    ))}
                  </Paper>
                ))}
              </Stack>
            )}
          </Paper>
        </Grid.Col>

        <Grid.Col span={{ base: 12, lg: 7 }}>
          <Paper withBorder p="lg" radius="md">
            <Group justify="space-between" mb="md">
              <Title order={3}>Диалог с ассистентом</Title>
              <Group gap="xs">
                {sessions.length > 1 && (
                  <Select
                    size="xs"
                    w={220}
                    value={activeSessionId ? String(activeSessionId) : null}
                    onChange={value => setSelectedSessionId(value ? Number(value) : null)}
                    data={sessions.map(item => ({
                      value: String(item.id),
                      label: `Диалог №${item.id} · ${STATUS_LABELS[item.status]}`,
                    }))}
                  />
                )}
                <Button
                  size="xs"
                  variant="subtle"
                  color="red"
                  onClick={confirmRemoveSession}
                  loading={removeSession.isPending}
                  disabled={!session}
                >
                  Удалить диалог
                </Button>
                <Button
                  size="xs"
                  variant="light"
                  onClick={() => createSession.mutate()}
                  loading={createSession.isPending}
                  disabled={session?.status === 'collecting'}
                >
                  Новый диалог
                </Button>
              </Group>
            </Group>

            {activeSessionId === null && (
              <Stack>
                <Text size="sm" c="dimmed">
                  Ассистент изучит загруженные документы и задаст уточняющие вопросы.
                  Если документов нет — задаст все вопросы вручную.
                </Text>
                <Button
                  onClick={() => createSession.mutate()}
                  loading={createSession.isPending}
                >
                  Начать диалог
                </Button>
              </Stack>
            )}

            {activeSessionId !== null && sessionQuery.isLoading && <Loader />}

            {activeSessionId !== null && sessionQuery.isError && (
              <Alert color="red" title="Не удалось загрузить диалог">
                {errorMessage(sessionQuery.error)}
              </Alert>
            )}

            {session && (
              <Stack gap="md">
                <Group justify="space-between">
                  <Group gap="xs">
                    <Badge color={STATUS_COLORS[session.status]} variant="light">
                      {STATUS_LABELS[session.status]}
                    </Badge>
                    <Text size="sm" c="dimmed">
                      Заполнено {session.progress.filled} из {session.progress.total} полей
                    </Text>
                  </Group>
                  <Text size="xs" c="dimmed">
                    Обновлён {formatDate(session.updatedAt)}
                  </Text>
                </Group>

                <Progress value={session.progress.percent} />

                {session.currentQuestion && session.status === 'collecting' && (
                  <Alert color="blue" variant="light">
                    <Text size="sm">{session.currentQuestion}</Text>
                  </Alert>
                )}

                {session.status === 'generated' && (
                  <Alert color="green" variant="light">
                    ТЗ сформировано. Скачайте документ ниже или начните новый диалог,
                    чтобы внести изменения.
                  </Alert>
                )}

                <ChatPanel
                  session={session}
                  sending={send.isPending}
                  disabled={sessionDisabled}
                  onSend={content => send.mutate(content)}
                />

                <Group>
                  <Button
                    variant="light"
                    onClick={() => buildStructure.mutate()}
                    loading={buildStructure.isPending}
                    disabled={sessionDisabled}
                  >
                    Сформировать AS-IS/TO-BE
                  </Button>
                  <Button
                    onClick={() => generateTz.mutate()}
                    loading={generateTz.isPending}
                    disabled={!session.structure || sessionDisabled}
                  >
                    Сгенерировать ТЗ
                  </Button>
                </Group>

                {session.tzDocuments.length > 0 && (
                  <Group gap="xs">
                    <Text size="sm" fw={500}>
                      Версии ТЗ:
                    </Text>
                    {session.tzDocuments.map(tz => (
                      <Button
                        key={tz.id}
                        component="a"
                        href={tz.downloadUrl}
                        size="xs"
                        variant="outline"
                      >
                        Скачать v{tz.version}
                      </Button>
                    ))}
                  </Group>
                )}
              </Stack>
            )}
          </Paper>
        </Grid.Col>
      </Grid>

      {session?.structure && (
        <Stack gap="md">
          <Title order={2}>Структура процесса</Title>
          <StructureView structure={session.structure} />
        </Stack>
      )}
    </Stack>
  )
}
