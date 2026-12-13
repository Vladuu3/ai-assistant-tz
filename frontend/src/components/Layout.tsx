import { AppShell, Container, Group, NavLink, Text } from '@mantine/core'
import { NavLink as RouterNavLink, Outlet } from 'react-router-dom'

export function Layout() {
  return (
    <AppShell
      header={{ height: 68 }}
      padding="md"
      styles={{
        header: {
          backgroundColor: 'rgba(243, 239, 228, 0.94)',
          borderBottom: '1px solid #e0d9cc',
          backdropFilter: 'blur(8px)',
        },
        main: { background: 'transparent' },
      }}
    >
      <AppShell.Header>
        <Group h="100%" px="md" justify="space-between">
          <Text
            component={RouterNavLink}
            to="/"
            fz={22}
            fw={600}
            c="ink.7"
            td="none"
            ff='"Source Serif 4", Georgia, serif'
          >
            Ассистент задания
          </Text>
          <Group gap="xs">
            <NavLink component={RouterNavLink} to="/" label="Главная" />
            <NavLink component={RouterNavLink} to="/archive" label="Архив" />
          </Group>
        </Group>
      </AppShell.Header>
      <AppShell.Main>
        <Container size={1100} py="md">
          <Outlet />
        </Container>
      </AppShell.Main>
    </AppShell>
  )
}
