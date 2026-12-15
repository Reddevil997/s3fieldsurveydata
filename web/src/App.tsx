import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { SessionProvider, useSession } from './lib/session'
import Login from './pages/Login'
import AdminHome from './pages/admin/AdminHome'
import SurveyorHome from './pages/surveyor/SurveyorHome'
import { useT } from './i18n'

function Shell() {
  const { me, loading, logout } = useSession()
  const t = useT()
  if (loading) return <p>{t('loading')}</p>
  if (!me) return <Login />
  const isSurveyor = me.user.role === 'surveyor'
  return (
    <>
      <header className="top"><strong>{t('app')}</strong><span>{me.user.full_name}</span><button onClick={logout}>{t('logout')}</button></header>
      <main>
        <Routes>
          <Route path="/admin/*" element={isSurveyor ? <Navigate to="/field" /> : <AdminHome />} />
          <Route path="/field/*" element={isSurveyor ? <SurveyorHome /> : <Navigate to="/admin" />} />
          <Route path="*" element={<Navigate to={isSurveyor ? '/field' : '/admin'} />} />
        </Routes>
      </main>
    </>
  )
}

export default function App() {
  return <SessionProvider><BrowserRouter><Shell /></BrowserRouter></SessionProvider>
}
