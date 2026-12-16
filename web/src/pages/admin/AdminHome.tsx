// Admin area: navigation and nested routes. Tabs are shown or hidden from `allowed_actions`;
// the server enforces every permission.
import { NavLink, Navigate, Route, Routes } from 'react-router-dom'
import { useSession } from '../../lib/session'
import { useAT, type AdminKey } from '../../i18n/admin'
import '../../components/admin/admin.css'
import Dashboard from './Dashboard'
import Users from './Users'
import Projects from './Projects'
import ProjectDetail from './ProjectDetail'
import QuestionnaireEditor from './QuestionnaireEditor'
import Approvals from './Approvals'
import Surveys from './Surveys'
import SurveyDetail from './SurveyDetail'
import MapPage from './MapPage'
import Exports from './Exports'
import Audit from './Audit'
import Settings from './Settings'
import Team from './Team'
import Attendance from './Attendance'
import ConnectClaude from './ConnectClaude'

const USER_ACTIONS = ['users.manage_surveyors', 'users.manage_assistant_admins', 'users.manage_admins']

export default function AdminHome() {
  const { can } = useSession()
  const t = useAT()
  const tabs: { to: string; key: AdminKey; show: boolean }[] = [
    { to: 'dashboard', key: 'dashboard', show: true },
    { to: 'users', key: 'users', show: USER_ACTIONS.some(can) },
    { to: 'projects', key: 'projects', show: true },
    { to: 'approvals', key: 'approvals', show: can('questionnaires.approve') },
    { to: 'surveys', key: 'surveys', show: can('surveys.view_all') },
    { to: 'team', key: 'team', show: can('surveys.view_all') },
    { to: 'attendance', key: 'attendance', show: can('locations.view_all') },
    { to: 'map', key: 'map', show: can('locations.view_all') },
    { to: 'exports', key: 'exports', show: can('exports.create') },
    { to: 'audit', key: 'audit', show: can('settings.manage') },
    { to: 'settings', key: 'settings', show: can('settings.manage') },
    { to: 'claude', key: 'connect_claude', show: can('connector.use') },
  ]
  return (
    <div className="admin">
      <nav className="tabs">
        {tabs.filter((x) => x.show).map((x) => (
          <NavLink key={x.to} to={`/admin/${x.to}`} className={({ isActive }) => (isActive ? 'active' : '')}>{t(x.key)}</NavLink>
        ))}
      </nav>
      <Routes>
        <Route path="dashboard" element={<Dashboard />} />
        <Route path="users" element={<Users />} />
        <Route path="projects" element={<Projects />} />
        <Route path="projects/:id" element={<ProjectDetail />} />
        <Route path="questionnaires/:qid" element={<QuestionnaireEditor />} />
        <Route path="questionnaires/:qid/versions/:vid" element={<QuestionnaireEditor />} />
        <Route path="approvals" element={<Approvals />} />
        <Route path="surveys" element={<Surveys />} />
        <Route path="surveys/:id" element={<SurveyDetail />} />
        <Route path="map" element={<MapPage />} />
        <Route path="exports" element={<Exports />} />
        <Route path="audit" element={<Audit />} />
        <Route path="settings" element={<Settings />} />
        <Route path="team" element={<Team />} />
        <Route path="attendance" element={<Attendance />} />
        <Route path="claude" element={<ConnectClaude />} />
        <Route path="*" element={<Navigate to="/admin/dashboard" replace />} />
      </Routes>
    </div>
  )
}
