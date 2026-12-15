// Surveyor area: start/end day, projects, survey runner, submissions and Field Insights.
import { useEffect } from 'react'
import { NavLink, Navigate, Route, Routes } from 'react-router-dom'
import SyncBar from '../../components/surveyor/SyncBar'
import { useCached, type ClientConfig } from '../../components/surveyor/cache'
import { useST } from '../../components/surveyor/strings'
import { permissionState, startTracking, stopTracking } from '../../lib/location'
import Today from './Today'
import SurveyRunner from './SurveyRunner'
import Submissions from './Submissions'
import Insights from './Insights'
import '../../components/surveyor/surveyor.css'

export default function SurveyorHome() {
  const t = useST()
  const config = useCached<ClientConfig>('/config').data
  const interval = config?.location_interval_seconds

  // Record location whenever the app is open, once permission was given (asked at Start day).
  useEffect(() => {
    if (!interval) return
    let cancelled = false
    void permissionState().then((s) => { if (!cancelled && s === 'granted') startTracking(interval) })
    return () => { cancelled = true; stopTracking() }
  }, [interval])

  return (
    <div className="surveyor">
      <SyncBar />
      <nav className="tabs">
        <NavLink to="/field" end>{t('today')}</NavLink>
        <NavLink to="/field/submissions">{t('submissions')}</NavLink>
      </nav>
      <Routes>
        <Route index element={<Today config={config} />} />
        <Route path="projects/:projectId/survey" element={<SurveyRunner config={config} />} />
        <Route path="submissions" element={<Submissions />} />
        <Route path="surveys/:clientId/insights" element={<Insights config={config} />} />
        <Route path="*" element={<Navigate to="/field" />} />
      </Routes>
    </div>
  )
}
