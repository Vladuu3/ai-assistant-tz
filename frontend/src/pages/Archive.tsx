import { Alert, Badge, Button, Group, Loader, Paper, Stack, Table, Text, Title } from '@mantine/core'
import { modals } from '@mantine/modals'
import { notifications } from '@mantine/notifications'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import { documentUrl, errorText, sessionApi } from '../api/sessions'
import type { Status } from '../types'

const STATUS: Record<Status, { label: string; color: string }> = {
  interview: { label: 'Сбор ответов', color: 'ink' },
  ready: { label: 'Можно собирать', color: 'copper' },
  generated: { label: 'Документ готов', color: 'teal' },
}

export function Archive() {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const sessions = useQuery({ queryKey: ['sessions'], queryFn: sessionApi.list })
  const remove = useMutation({
    mutationFn: (id: string) => sessionApi.remove(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['sessions'] })
      notifications.show({ message: 'Сессия удалена', color: 'ink' })
    },
  })

  const confirmDelete = (id: string) =>
    modals.openConfirmModal({
      title: 'Удалить сессию?',
      children: <Text size="sm">Файл задания и загруженные документы этой сессии будут удалены с компьютера.</Text>,
      labels: { confirm: 'Удалить', cancel: 'Отмена' },
      confirmProps: { color: 'red' },
      onConfirm: () => remove.mutate(id),
    })

  if (sessions.isLoading) return <Loader mt="xl" color="copper" />
  if (sessions.isError) return <Alert color="red" mt="xl">{errorText(sessions.error)}</Alert>

  return (
    <Stack gap="lg" mt="md">
      <Group justify="space-between">
        <Title order={2}>Архив заданий</Title>
        <Button onClick={() => navigate('/')}>Новое задание</Button>
      </Group>

      {!sessions.data?.length && (
        <Paper p="xl" style={{ background: 'rgba(255,255,255,0.75)' }}>
          <Text>Пока нет сессий. Начните задание с главной страницы.</Text>
        </Paper>
      )}

      {!!sessions.data?.length && (
        <Paper style={{ background: 'rgba(255,255,255,0.8)', overflow: 'auto' }}>
          <Table striped highlightOnHover>
            <Table.Thead>
              <Table.Tr>
                <Table.Th>Название</Table.Th>
                <Table.Th>Статус</Table.Th>
                <Table.Th>Файлы</Table.Th>
                <Table.Th>Дата</Table.Th>
                <Table.Th />
              </Table.Tr>
            </Table.Thead>
            <Table.Tbody>
              {sessions.data.map((session) => (
                <Table.Tr key={session.id}>
                  <Table.Td>{session.title}</Table.Td>
                  <Table.Td>
                    <Badge color={STATUS[session.status].color} variant="light">
                      {STATUS[session.status].label}
                    </Badge>
                  </Table.Td>
                  <Table.Td>{session.fileCount}</Table.Td>
                  <Table.Td>{session.createdAt.replace('T', ' ').replace('Z', '')}</Table.Td>
                  <Table.Td>
                    <Group gap="xs" justify="flex-end">
                      <Button size="xs" variant="default" onClick={() => navigate(`/session/${session.id}`)}>
                        Открыть
                      </Button>
                      {session.hasDocument && (
                        <Button size="xs" component="a" href={documentUrl(session.id)}>
                          DOCX
                        </Button>
                      )}
                      <Button size="xs" color="red" variant="light" onClick={() => confirmDelete(session.id)}>
                        Удалить
                      </Button>
                    </Group>
                  </Table.Td>
                </Table.Tr>
              ))}
            </Table.Tbody>
          </Table>
        </Paper>
      )}
    </Stack>
  )
}
