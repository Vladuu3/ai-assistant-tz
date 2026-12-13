import {
  Alert,
  Badge,
  Button,
  Card,
  Group,
  Loader,
  SimpleGrid,
  Stack,
  Text,
  Title,
} from '@mantine/core'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { notifications } from '@mantine/notifications'
import { useNavigate } from 'react-router-dom'
import { errorMessage, projectsApi } from '../api/client'
import { formatDate } from '../utils'

const STEPS = [
  {
    title: '1. Загрузите документы',
    text: 'Технологические карты, регламенты и инструкции в DOCX, PDF или TXT.',
  },
  {
    title: '2. Ответьте на вопросы',
    text: 'Ассистент извлечёт факты из документов и уточнит недостающее в диалоге.',
  },
  {
    title: '3. Проверьте AS-IS/TO-BE',
    text: 'Структура текущего и целевого процесса с указанием источников.',
  },
  {
    title: '4. Скачайте ТЗ',
    text: 'Готовый документ по ГОСТ 34.602-89 в формате DOCX.',
  },
]

export function Home() {
  const navigate = useNavigate()
  const queryClient = useQueryClient()

  const demos = useQuery({ queryKey: ['demo-cases'], queryFn: projectsApi.demoCases })
  const projects = useQuery({ queryKey: ['projects'], queryFn: () => projectsApi.list() })

  const createDemo = useMutation({
    mutationFn: (key: string) => projectsApi.createDemo(key),
    onSuccess: project => {
      queryClient.invalidateQueries({ queryKey: ['projects'] })
      notifications.show({ message: 'Демо-проект создан', color: 'green' })
      navigate(`/projects/${project.id}`)
    },
    onError: error => {
      notifications.show({ message: errorMessage(error), color: 'red' })
    },
  })

  return (
    <Stack gap="xl">
      <Stack gap="sm">
        <Badge variant="light" w="fit-content">
          ГОСТ 34.602-89 · данные не покидают ваш компьютер
        </Badge>
        <Title order={1}>ИИ-ассистент подготовки технического задания</Title>
        <Text size="lg" c="dimmed" maw={820}>
          Загрузите описание производственного процесса. Ассистент извлечёт сведения,
          задаст уточняющие вопросы, построит модели AS-IS и TO-BE и сформирует
          техническое задание по ГОСТ 34.602-89.
        </Text>
        <Group>
          <Button size="md" onClick={() => navigate('/create')}>
            Создать проект
          </Button>
          <Button size="md" variant="light" onClick={() => navigate('/archive')}>
            Открыть архив
          </Button>
        </Group>
      </Stack>

      <SimpleGrid cols={{ base: 1, sm: 2, lg: 4 }}>
        {STEPS.map(step => (
          <Card key={step.title} withBorder padding="lg" radius="md">
            <Text fw={600} mb="xs">
              {step.title}
            </Text>
            <Text size="sm" c="dimmed">
              {step.text}
            </Text>
          </Card>
        ))}
      </SimpleGrid>

      <Stack gap="md">
        <Group justify="space-between">
          <Title order={2}>Демонстрационные кейсы</Title>
          <Text size="sm" c="dimmed">
            Работают без Ollama — используется детерминированный mock-провайдер
          </Text>
        </Group>
        {demos.isLoading && <Loader />}
        {demos.isError && (
          <Alert color="red" title="Backend недоступен">
            {errorMessage(demos.error)}
          </Alert>
        )}
        <SimpleGrid cols={{ base: 1, md: 3 }}>
          {demos.data?.map(item => (
            <Card key={item.key} withBorder padding="lg" radius="md">
              <Stack gap="sm" h="100%" justify="space-between">
                <Stack gap="xs">
                  <Text fw={600}>{item.title}</Text>
                  <Text size="sm" c="dimmed">
                    {item.description}
                  </Text>
                </Stack>
                <Button
                  variant="light"
                  loading={createDemo.isPending && createDemo.variables === item.key}
                  onClick={() => createDemo.mutate(item.key)}
                >
                  Открыть кейс
                </Button>
              </Stack>
            </Card>
          ))}
        </SimpleGrid>
      </Stack>

      <Stack gap="md">
        <Group justify="space-between">
          <Title order={2}>Последние проекты</Title>
          <Button variant="subtle" onClick={() => navigate('/archive')}>
            Все проекты
          </Button>
        </Group>
        {projects.isLoading && <Loader />}
        {projects.data && projects.data.length === 0 && (
          <Text c="dimmed">Пока нет проектов. Создайте первый или откройте демо-кейс.</Text>
        )}
        <SimpleGrid cols={{ base: 1, md: 2 }}>
          {projects.data?.slice(0, 4).map(project => (
            <Card
              key={project.id}
              withBorder
              padding="lg"
              radius="md"
              style={{ cursor: 'pointer' }}
              onClick={() => navigate(`/projects/${project.id}`)}
            >
              <Group justify="space-between" align="flex-start" wrap="nowrap">
                <Stack gap={4}>
                  <Text fw={600}>{project.name}</Text>
                  <Text size="sm" c="dimmed" lineClamp={2}>
                    {project.description || 'Без описания'}
                  </Text>
                </Stack>
                <Badge variant="light">{project.documentCount} док.</Badge>
              </Group>
              <Text size="xs" c="dimmed" mt="sm">
                Обновлён {formatDate(project.updatedAt)}
              </Text>
            </Card>
          ))}
        </SimpleGrid>
      </Stack>
    </Stack>
  )
}
