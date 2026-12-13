import { Badge, Group, Paper, Stack, Table, Text, Title } from '@mantine/core'
import type { Structure } from '../types'

function Bullets({ items, empty }: { items: string[]; empty: string }) {
  if (items.length === 0) {
    return (
      <Text size="sm" c="dimmed">
        {empty}
      </Text>
    )
  }
  return (
    <Stack gap={4}>
      {items.map((item, index) => (
        <Text key={`${item}-${index}`} size="sm">
          • {item}
        </Text>
      ))}
    </Stack>
  )
}

export function StructureView({ structure }: { structure: Structure }) {
  const { asIs, toBe } = structure

  return (
    <Stack gap="md">
      <Paper withBorder p="md" radius="md">
        <Group justify="space-between" mb="sm">
          <Title order={4}>AS-IS: текущее состояние</Title>
          <Badge color="orange" variant="light">
            {asIs.steps.length} шагов
          </Badge>
        </Group>
        <Text size="sm" mb="sm">
          {asIs.summary || 'Описание не сформировано.'}
        </Text>
        <Table.ScrollContainer minWidth={720}>
          <Table verticalSpacing="xs" striped>
            <Table.Thead>
              <Table.Tr>
                <Table.Th>№</Table.Th>
                <Table.Th>Шаг</Table.Th>
                <Table.Th>Участник</Table.Th>
                <Table.Th>Оборудование</Table.Th>
                <Table.Th>Ручная</Table.Th>
                <Table.Th>Источник</Table.Th>
              </Table.Tr>
            </Table.Thead>
            <Table.Tbody>
              {asIs.steps.map(step => (
                <Table.Tr key={step.id}>
                  <Table.Td>{step.id}</Table.Td>
                  <Table.Td>
                    <Text size="sm" fw={500}>
                      {step.name}
                    </Text>
                    {step.description && (
                      <Text size="xs" c="dimmed">
                        {step.description}
                      </Text>
                    )}
                  </Table.Td>
                  <Table.Td>{step.actor || '—'}</Table.Td>
                  <Table.Td>{step.equipment || '—'}</Table.Td>
                  <Table.Td>{step.manual ? 'да' : 'нет'}</Table.Td>
                  <Table.Td>
                    <Text size="xs" c="dimmed">
                      {step.source || '—'}
                    </Text>
                  </Table.Td>
                </Table.Tr>
              ))}
            </Table.Tbody>
          </Table>
        </Table.ScrollContainer>
        <Text fw={500} size="sm" mt="md" mb={4}>
          Ключевые проблемы
        </Text>
        <Bullets items={asIs.painPoints} empty="Проблемы не выделены." />
      </Paper>

      <Paper withBorder p="md" radius="md">
        <Title order={4} mb="sm">
          TO-BE: целевое состояние
        </Title>
        <Text size="sm" mb="sm">
          Цель: {toBe.goal || 'не указана'}
        </Text>
        <Table.ScrollContainer minWidth={640}>
          <Table verticalSpacing="xs" striped>
            <Table.Thead>
              <Table.Tr>
                <Table.Th>Шаг</Table.Th>
                <Table.Th>Изменение</Table.Th>
                <Table.Th>Автоматизация</Table.Th>
                <Table.Th>Эффект</Table.Th>
              </Table.Tr>
            </Table.Thead>
            <Table.Tbody>
              {toBe.changes.map((change, index) => (
                <Table.Tr key={`${change.change}-${index}`}>
                  <Table.Td>{change.stepId ?? '—'}</Table.Td>
                  <Table.Td>{change.change}</Table.Td>
                  <Table.Td>{change.automation || '—'}</Table.Td>
                  <Table.Td>{change.effect || '—'}</Table.Td>
                </Table.Tr>
              ))}
            </Table.Tbody>
          </Table>
        </Table.ScrollContainer>
        <Text fw={500} size="sm" mt="md" mb={4}>
          Автоматизируемые функции
        </Text>
        <Bullets items={toBe.automatedFunctions} empty="Функции не определены." />
      </Paper>

      <Paper withBorder p="md" radius="md">
        <Title order={4} mb="sm">
          Ручные операции, вопросы и специалисты
        </Title>
        <Text fw={500} size="sm" mb={4}>
          Ручные операции
        </Text>
        <Bullets items={structure.manualOperations} empty="Не выделены." />
        <Text fw={500} size="sm" mt="md" mb={4}>
          Открытые вопросы
        </Text>
        <Bullets items={structure.openQuestions} empty="Открытых вопросов нет." />
        <Text fw={500} size="sm" mt="md" mb={4}>
          Рекомендуемые специалисты
        </Text>
        <Bullets items={structure.specialists} empty="Не определены." />
      </Paper>
    </Stack>
  )
}
