import { BrowserRouter, Link, Navigate, Route, Routes } from 'react-router-dom'
import { SessionProvider, useSession } from './lib/session'
import Login from './pages/Login'
import ChangePassword from './pages/ChangePassword'
import AdminHome from './pages/admin/AdminHome'
import SurveyorHome from './pages/surveyor/SurveyorHome'
import { useT } from './i18n'

function Shell() {
  const { me, loading, logout } = useSession()
  const t = useT()
  if (loading) return <p>{t('loading')}</p>
  if (!me) return <Login />
  const isSurveyor = me.user.role === 'surveyor'
  const home = isSurveyor ? '/field' : '/admin'
  return (
    <>
      <header className="top">
        <strong>{t('app')}</strong><span>{me.user.full_name}</span>
        <span className="spacer" />
        {!me.user.must_change_password && <Link className="top-link" to="/account">{t('change_password')}</Link>}
        <button onClick={logout}>{t('logout')}</button>
      </header>
      <main>
        {me.user.must_change_password
          // The server marks new and reset accounts; they choose their own password first.
          ? <ChangePassword forced />
          : (
            <Routes>
              <Route path="/account" element={<><Link to={home}>{t('back')}</Link><ChangePassword /></>} />
              <Route path="/admin/*" element={isSurveyor ? <Navigate to="/field" /> : <AdminHome />} />
              <Route path="/field/*" element={isSurveyor ? <SurveyorHome /> : <Navigate to="/admin" />} />
              <Route path="*" element={<Navigate to={home} />} />
            </Routes>
          )}
      </main>
    </>
  )
}

export default function App() {
  return <SessionProvider><BrowserRouter><Shell /></BrowserRouter></SessionProvider>
}
