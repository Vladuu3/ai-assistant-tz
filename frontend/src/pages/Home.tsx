import { Alert, Button, Group, Paper, Stack, Text, Title } from '@mantine/core'
import { useMutation, useQuery } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import { errorText, sessionApi } from '../api/sessions'

const STEPS = [
  'Загрузите техкарту, инструкцию или расшифровку разговора.',
  'Ответьте на десять вопросов о том, как процесс идёт сейчас и что нужно изменить.',
  'Скачайте задание на проектирование в DOCX.',
]

export function Home() {
  const navigate = useNavigate()
  const health = useQuery({ queryKey: ['health'], queryFn: sessionApi.health })
  const create = useMutation({
    mutationFn: () => sessionApi.create(),
    onSuccess: (session) => navigate(`/session/${session.id}`),
  })

  return (
    <Stack gap="xl" mt={28} maw={760}>
      <Stack gap="xs">
        <Text tt="uppercase" size="xs" fw={700} c="ink.6" style={{ letterSpacing: '0.14em' }}>
          Предпроектная подготовка
        </Text>
        <Title order={1} fz={46} lh={1.15}>
          Задание на проектирование из разговора о процессе
        </Title>
        <Text size="lg" maw={620}>
          Ассистент читает документы цеха, собирает ручные операции и режимные параметры
          и оформляет черновик задания для проектировщиков.
        </Text>
      </Stack>

      <Stack gap="sm">
        {STEPS.map((step, index) => (
          <Paper key={step} p="md" radius="md" style={{ background: 'rgba(255,255,255,0.72)' }}>
            <Group align="flex-start" wrap="nowrap">
              <Text fw={700} c="copper.6" ff='"Source Serif 4", Georgia, serif' fz={22}>
                0{index + 1}
              </Text>
              <Text pt={4}>{step}</Text>
            </Group>
          </Paper>
        ))}
      </Stack>

      <Group>
        <Button size="md" loading={create.isPending} onClick={() => create.mutate()}>
          Начать задание
        </Button>
        <Button size="md" variant="default" onClick={() => navigate('/archive')}>
          Архив
        </Button>
      </Group>

      {create.isError && <Alert color="red">{errorText(create.error)}</Alert>}

      {health.data && (
        <Text size="sm" c="dimmed">
          Модель {health.data.model}: {health.data.ollama ? 'запущена локально' : 'не запущена, диалог и документ всё равно собираются'}.
          {' '}
          Сканы: {health.data.tesseract ? 'Tesseract найден' : 'нужен Tesseract с языком rus'}.
        </Text>
      )}
    </Stack>
  )
}
