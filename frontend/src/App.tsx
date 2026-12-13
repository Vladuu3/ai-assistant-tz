import { Navigate, Route, Routes } from 'react-router-dom'
import { Layout } from './components/Layout'
import { Archive } from './pages/Archive'
import { Home } from './pages/Home'
import { SessionPage } from './pages/Session'

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Home />} />
        <Route path="session/:id" element={<SessionPage />} />
        <Route path="archive" element={<Archive />} />
        <Route path="create" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  )
}
