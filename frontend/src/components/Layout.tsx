import { AppShell, Badge, Container, Group, NavLink, Title } from '@mantine/core'
import { NavLink as RouterNavLink, Outlet } from 'react-router-dom'

export function Layout() {
  return (
    <AppShell header={{ height: 64 }} padding="md">
      <AppShell.Header>
        <Group h="100%" px="md" justify="space-between" wrap="nowrap">
          <Group gap="xs" wrap="nowrap">
            <Title order={3}>AI Assistant TZ</Title>
            <Badge variant="light" color="teal" visibleFrom="sm">
              локальная LLM
            </Badge>
          </Group>
          <Group gap="xs">
            <NavLink component={RouterNavLink} to="/" label="Главная" />
            <NavLink component={RouterNavLink} to="/create" label="Новый проект" />
            <NavLink component={RouterNavLink} to="/archive" label="Архив" />
          </Group>
        </Group>
      </AppShell.Header>
      <AppShell.Main>
        <Container size="xl" py="md">
          <Outlet />
        </Container>
      </AppShell.Main>
    </AppShell>
  )
}
