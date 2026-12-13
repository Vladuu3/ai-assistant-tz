import { useState } from 'react'
import {
  Alert,
  Badge,
  Button,
  Group,
  Loader,
  Paper,
  Stack,
  Table,
  Text,
  TextInput,
  Title,
} from '@mantine/core'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { modals } from '@mantine/modals'
import { notifications } from '@mantine/notifications'
import { useNavigate } from 'react-router-dom'
import { errorMessage, projectsApi } from '../api/client'
import { formatDate } from '../utils'

export function Archive() {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [search, setSearch] = useState('')

  const projects = useQuery({
    queryKey: ['projects', search],
    queryFn: () => projectsApi.list(search.trim() || undefined),
  })

  const remove = useMutation({
    mutationFn: (id: number) => projectsApi.remove(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['projects'] })
      notifications.show({ message: 'Проект удалён', color: 'green' })
    },
    onError: error => {
      notifications.show({ message: errorMessage(error), color: 'red' })
    },
  })

  const confirmRemove = (id: number, name: string) => {
    modals.openConfirmModal({
      title: 'Удалить проект?',
      children: (
        <Text size="sm">
          Проект «{name}» будет удалён вместе с диалогами и сгенерированными ТЗ.
          Действие необратимо.
        </Text>
      ),
      labels: { confirm: 'Удалить', cancel: 'Отмена' },
      confirmProps: { color: 'red' },
      onConfirm: () => remove.mutate(id),
    })
  }

  return (
    <Stack gap="lg">
      <Group justify="space-between" align="flex-end">
        <div>
          <Title order={2}>Архив проектов</Title>
          <Text c="dimmed" mt={4}>
            Все проекты, документы и версии технических заданий
          </Text>
        </div>
        <Button onClick={() => navigate('/create')}>Новый проект</Button>
      </Group>

      <TextInput
        placeholder="Поиск по названию или описанию"
        value={search}
        onChange={event => setSearch(event.currentTarget.value)}
        maw={420}
      />

      {projects.isLoading && <Loader />}
      {projects.isError && (
        <Alert color="red" title="Не удалось загрузить проекты">
          {errorMessage(projects.error)}
        </Alert>
      )}

      {projects.data && projects.data.length === 0 && (
        <Paper withBorder p="lg">
          <Text c="dimmed">Проекты не найдены.</Text>
        </Paper>
      )}

      {projects.data && projects.data.length > 0 && (
        <Paper withBorder radius="md">
          <Table highlightOnHover verticalSpacing="sm">
            <Table.Thead>
              <Table.Tr>
                <Table.Th>Проект</Table.Th>
                <Table.Th>Заказчик</Table.Th>
                <Table.Th>Документы</Table.Th>
                <Table.Th>Диалоги</Table.Th>
                <Table.Th>Обновлён</Table.Th>
                <Table.Th />
              </Table.Tr>
            </Table.Thead>
            <Table.Tbody>
              {projects.data.map(project => (
                <Table.Tr key={project.id}>
                  <Table.Td>
                    <Text fw={500}>{project.name}</Text>
                    <Text size="xs" c="dimmed" lineClamp={1} maw={360}>
                      {project.description || 'Без описания'}
                    </Text>
                  </Table.Td>
                  <Table.Td>{project.customer || '—'}</Table.Td>
                  <Table.Td>
                    <Badge variant="light">{project.documentCount}</Badge>
                  </Table.Td>
                  <Table.Td>
                    <Badge variant="light" color="grape">
                      {project.sessionCount}
                    </Badge>
                  </Table.Td>
                  <Table.Td>
                    <Text size="sm">{formatDate(project.updatedAt)}</Text>
                  </Table.Td>
                  <Table.Td>
                    <Group gap="xs" justify="flex-end" wrap="nowrap">
                      <Button size="xs" onClick={() => navigate(`/projects/${project.id}`)}>
                        Открыть
                      </Button>
                      <Button
                        size="xs"
                        color="red"
                        variant="subtle"
                        onClick={() => confirmRemove(project.id, project.name)}
                      >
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
