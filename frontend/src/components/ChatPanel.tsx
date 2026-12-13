import { useEffect, useRef, useState } from 'react'
import {
  Badge,
  Button,
  Group,
  Paper,
  ScrollArea,
  Stack,
  Text,
  Textarea,
} from '@mantine/core'
import type { Message, Session } from '../types'

interface Props {
  session: Session
  sending: boolean
  disabled: boolean
  onSend: (content: string) => void
}

function MessageBubble({ message }: { message: Message }) {
  const isUser = message.role === 'user'
  return (
    <Paper
      p="sm"
      radius="md"
      bg={isUser ? 'blue.9' : 'dark.6'}
      c="gray.0"
      maw="85%"
      ml={isUser ? 'auto' : undefined}
      mr={isUser ? undefined : 'auto'}
    >
      <Group gap="xs" mb={4}>
        <Badge size="xs" color={isUser ? 'blue' : 'teal'} variant="filled">
          {isUser ? 'Вы' : 'Ассистент'}
        </Badge>
      </Group>
      <Text size="sm" style={{ whiteSpace: 'pre-wrap' }}>
        {message.content}
      </Text>
    </Paper>
  )
}

export function ChatPanel({ session, sending, disabled, onSend }: Props) {
  const [text, setText] = useState('')
  const viewport = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const element = viewport.current
    if (element) {
      element.scrollTo({ top: element.scrollHeight })
    }
  }, [session.messages.length, sending])

  const send = () => {
    const value = text.trim()
    if (!value || sending || disabled) return
    onSend(value)
    setText('')
  }

  return (
    <Stack gap="sm">
      <ScrollArea h={360} viewportRef={viewport} type="auto" offsetScrollbars>
        <Stack gap="sm" pr="xs">
          {session.messages.map(message => (
            <MessageBubble key={message.id} message={message} />
          ))}
        </Stack>
      </ScrollArea>

      <Group align="flex-end" wrap="nowrap">
        <Textarea
          style={{ flex: 1 }}
          placeholder={
            disabled
              ? 'ТЗ уже сформировано'
              : 'Ответьте на вопрос или напишите «Не знаю»'
          }
          autosize
          minRows={1}
          maxRows={4}
          value={text}
          disabled={disabled}
          onChange={event => setText(event.currentTarget.value)}
          onKeyDown={event => {
            if (event.key === 'Enter' && !event.shiftKey) {
              event.preventDefault()
              send()
            }
          }}
        />
        <Button onClick={send} loading={sending} disabled={disabled || !text.trim()}>
          Отправить
        </Button>
      </Group>
      <Text size="xs" c="dimmed">
        Enter — отправить, Shift+Enter — новая строка. Если данных нет, напишите «Не знаю».
      </Text>
    </Stack>
  )
}
