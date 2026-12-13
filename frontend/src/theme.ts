import { createTheme, type MantineColorsTuple } from '@mantine/core'

const copper: MantineColorsTuple = [
  '#fbf2ec',
  '#f0ddd0',
  '#e4c2a8',
  '#d39a73',
  '#c47b4b',
  '#b85c38',
  '#a44f2e',
  '#884026',
  '#6e3420',
  '#5b2b1b',
]

const ink: MantineColorsTuple = [
  '#f2f6f7',
  '#dce6e9',
  '#b7cdd3',
  '#8eafb8',
  '#5f8e9b',
  '#1f4e5f',
  '#1a4452',
  '#163846',
  '#122e39',
  '#0e252e',
]

export const theme = createTheme({
  primaryColor: 'copper',
  colors: { copper, ink },
  primaryShade: 5,
  fontFamily: 'Manrope, "Segoe UI", sans-serif',
  headings: {
    fontFamily: '"Source Serif 4", Georgia, serif',
    fontWeight: '600',
  },
  defaultRadius: 'md',
  black: '#1C2430',
})
