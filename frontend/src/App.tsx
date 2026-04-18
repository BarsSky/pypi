import { Routes, Route, Navigate } from 'react-router-dom'
import { useSelector } from 'react-redux'

import Layout from './components/common/Layout'
import Login from './pages/Login'
import Dashboard from './pages/Dashboard'
import Config from './pages/Config'
import Sync from './pages/Sync'
import Packages from './pages/Packages'
import Patches from './pages/Patches'
import Repository from './pages/Repository'
import { RootState } from './store'

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { isAuthenticated } = useSelector((state: RootState) => state.auth)
  
  if (!isAuthenticated) {
    return <Navigate to="/login" replace />
  }
  
  return <>{children}</>
}

function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route
        path="/"
        element={
          <ProtectedRoute>
            <Layout />
          </ProtectedRoute>
        }
      >
        <Route index element={<Navigate to="/dashboard" replace />} />
        <Route path="dashboard" element={<Dashboard />} />
        <Route path="config" element={<Config />} />
        <Route path="sync" element={<Sync />} />
        <Route path="packages" element={<Packages />} />
        <Route path="patches" element={<Patches />} />
        <Route path="repository" element={<Repository />} />
      </Route>
    </Routes>
  )
}

export default App
