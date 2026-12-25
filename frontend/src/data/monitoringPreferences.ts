// Browser-local defaults only. They do not modify the backend or an active session.
export type MonitoringPreferences = {
  sourceType: 'webcam' | 'video'
  cameraIndex: number
  inferenceSize: 640 | 960
  maxFrames: number
  maxDuration: number
}

export const DEFAULT_MONITORING_PREFERENCES: Readonly<MonitoringPreferences> = Object.freeze({
  sourceType: 'webcam',
  cameraIndex: 0,
  inferenceSize: 960,
  maxFrames: 3000,
  maxDuration: 300,
})

const STORAGE_KEY = 'visionguard.monitoring.preferences.v1'

function integerInRange(value: unknown, min: number, max: number): value is number {
  return typeof value === 'number' && Number.isInteger(value) && value >= min && value <= max
}

export function validateMonitoringPreferences(value: unknown): value is MonitoringPreferences {
  if (typeof value !== 'object' || value === null) return false
  const candidate = value as Record<string, unknown>
  return (
    (candidate.sourceType === 'webcam' || candidate.sourceType === 'video')
    && integerInRange(candidate.cameraIndex, 0, 3)
    && (candidate.inferenceSize === 640 || candidate.inferenceSize === 960)
    && integerInRange(candidate.maxFrames, 1, 18000)
    && integerInRange(candidate.maxDuration, 1, 900)
  )
}

export function readMonitoringPreferences(): MonitoringPreferences {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY)
    if (raw) {
      const value: unknown = JSON.parse(raw)
      if (validateMonitoringPreferences(value)) {
        return {
          sourceType: value.sourceType,
          cameraIndex: value.cameraIndex,
          inferenceSize: value.inferenceSize,
          maxFrames: value.maxFrames,
          maxDuration: value.maxDuration,
        }
      }
    }
  } catch {
    // Missing/blocked storage or an invalid saved value must not break monitoring.
  }
  return { ...DEFAULT_MONITORING_PREFERENCES }
}

export function saveMonitoringPreferences(value: MonitoringPreferences): void {
  if (!validateMonitoringPreferences(value)) throw new Error('Invalid monitoring preferences')
  window.localStorage.setItem(STORAGE_KEY, JSON.stringify({
    sourceType: value.sourceType,
    cameraIndex: value.cameraIndex,
    inferenceSize: value.inferenceSize,
    maxFrames: value.maxFrames,
    maxDuration: value.maxDuration,
  }))
}

export function resetMonitoringPreferences(): MonitoringPreferences {
  window.localStorage.removeItem(STORAGE_KEY)
  return { ...DEFAULT_MONITORING_PREFERENCES }
}
