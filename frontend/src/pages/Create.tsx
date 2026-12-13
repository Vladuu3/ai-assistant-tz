import { useState } from 'react'
import {
  Alert,
  Button,
  Group,
  Paper,
  Stack,
  Text,
  Textarea,
  TextInput,
  Title,
} from '@mantine/core'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { notifications } from '@mantine/notifications'
import { useNavigate } from 'react-router-dom'
import { errorMessage, projectsApi } from '../api/client'

export function Create() {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [name, setName] = useState('')
  const [description, setDescription] = useState('')
  const [customer, setCustomer] = useState('')
  const [touched, setTouched] = useState(false)

  const create = useMutation({
    mutationFn: () =>
      projectsApi.create({ name: name.trim(), description, customer }),
    onSuccess: project => {
      queryClient.invalidateQueries({ queryKey: ['projects'] })
      notifications.show({ message: 'Проект создан', color: 'green' })
      navigate(`/projects/${project.id}`)
    },
    onError: error => {
      notifications.show({ message: errorMessage(error), color: 'red' })
    },
  })

  const nameError = touched && name.trim().length < 3
    ? 'Укажите название не короче 3 символов'
    : null

  const submit = () => {
    setTouched(true)
    if (name.trim().length < 3) return
    create.mutate()
  }

  return (
    <Stack gap="lg" maw={760}>
      <div>
        <Title order={2}>Новый проект</Title>
        <Text c="dimmed" mt={4}>
          Опишите предметную область. Документы можно загрузить на следующем шаге.
        </Text>
      </div>

      <Paper withBorder p="lg" radius="md">
        <Stack>
          <TextInput
            label="Название проекта"
            description="Например: «Автоматизация сборки электронного блока»"
            placeholder="Автоматизация производственного процесса"
            value={name}
            onChange={event => setName(event.currentTarget.value)}
            error={nameError}
            required
            maxLength={200}
          />
          <Textarea
            label="Описание"
            description="Что за процесс, где он выполняется, что уже известно"
            placeholder="Краткое описание процесса и ожидаемых изменений"
            value={description}
            onChange={event => setDescription(event.currentTarget.value)}
            minRows={4}
            maxLength={5000}
          />
          <TextInput
            label="Заказчик"
            description="Организация, для которой готовится ТЗ"
            placeholder="ООО «Пример»"
            value={customer}
            onChange={event => setCustomer(event.currentTarget.value)}
            maxLength={200}
          />

          {create.isError && <Alert color="red">{errorMessage(create.error)}</Alert>}

          <Group justify="flex-end">
            <Button variant="default" onClick={() => navigate(-1)}>
              Отмена
            </Button>
            <Button onClick={submit} loading={create.isPending}>
              Создать проект
            </Button>
          </Group>
        </Stack>
      </Paper>
    </Stack>
  )
}
