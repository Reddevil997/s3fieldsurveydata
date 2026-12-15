// Device location: keeps the latest fix and records a point every `location_interval_seconds`
// (from /v1/config) while the app is open. Points go through the outbox in batches, so nothing
// is lost offline. The backend decides what the points mean (trails, flags, coverage).
import { appendToBatch, newId } from './outbox'

export type Fix = { lat: number; lng: number; accuracy_m: number; at: number }
export type PointSource = 'periodic' | 'survey' | 'check_in' | 'check_out'

let latest: Fix | null = null
let watchId: number | null = null
let timer: number | null = null
const listeners = new Set<(f: Fix | null) => void>()

const toFix = (p: GeolocationPosition): Fix => ({ lat: p.coords.latitude, lng: p.coords.longitude, accuracy_m: Math.round(p.coords.accuracy), at: p.timestamp || Date.now() })

export const latestFix = () => latest
export function onFix(fn: (f: Fix | null) => void) { listeners.add(fn); return () => { listeners.delete(fn) } }

export async function permissionState(): Promise<PermissionState | 'unsupported'> {
  if (!('geolocation' in navigator)) return 'unsupported'
  try { return (await navigator.permissions.query({ name: 'geolocation' })).state } catch { return 'prompt' }
}

/** Ask for one fresh fix. This triggers the browser permission prompt the first time. */
export function currentFix(timeoutMs = 20000): Promise<Fix> {
  return new Promise((resolve, reject) => {
    if (!('geolocation' in navigator)) { reject(new Error('Location is not supported on this device')); return }
    navigator.geolocation.getCurrentPosition(
      (p) => { latest = toFix(p); listeners.forEach((fn) => fn(latest)); resolve(latest) },
      (e) => reject(new Error(e.message || 'Location unavailable')),
      { enableHighAccuracy: true, timeout: timeoutMs, maximumAge: 30000 },
    )
  })
}

/** Queue one location point (batched with others through the outbox). */
export async function recordPoint(source: PointSource, fix: Fix | null = latest) {
  if (!fix) return
  await appendToBatch('location_batch', '/locations/batch', 'points', [{
    client_id: newId(), recorded_at: new Date(fix.at).toISOString(), lat: fix.lat, lng: fix.lng, accuracy_m: fix.accuracy_m, source,
  }])
}

/** Start watching position and recording periodic points. Safe to call more than once. */
export function startTracking(intervalSeconds: number) {
  if (!('geolocation' in navigator)) return
  if (watchId === null) {
    watchId = navigator.geolocation.watchPosition(
      (p) => { latest = toFix(p); listeners.forEach((fn) => fn(latest)) },
      () => { /* keep the last fix; the UI shows its age */ },
      { enableHighAccuracy: true, maximumAge: 15000 },
    )
  }
  if (timer !== null) window.clearInterval(timer)
  let lastRecordedAt = 0
  const tick = async () => {
    // Ask for a fresh fix each interval (a stationary phone may not report movement updates).
    let fix = latest
    try { fix = await currentFix(15000) } catch { /* fall back to the last known fix */ }
    if (fix && fix.at !== lastRecordedAt) { lastRecordedAt = fix.at; await recordPoint('periodic', fix) }
  }
  timer = window.setInterval(() => void tick(), Math.max(10, intervalSeconds) * 1000)
  void tick()
}

export function stopTracking() {
  if (watchId !== null) navigator.geolocation.clearWatch(watchId)
  if (timer !== null) window.clearInterval(timer)
  watchId = null; timer = null
}
