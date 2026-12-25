import { useEffect, useState } from 'react'
import {
  Activity, ArrowRight, Camera, Cpu, Database,
  RefreshCw, Save, Settings, ShieldCheck, TriangleAlert,
} from 'lucide-react'
import { NavLink } from 'react-router'
import { api } from '../api'
import {
  readMonitoringPreferences, resetMonitoringPreferences, saveMonitoringPreferences,
  validateMonitoringPreferences,
} from '../data/monitoringPreferences'
import type { MonitoringPreferences } from '../data/monitoringPreferences'
import './SystemSettings.css'

type Health = { status: string; service: string; version: string }
type Model = {
  architecture: string
  model_file: string
  weights_available: boolean
  inference_size: number
  supported_inference_sizes: number[]
}
type Sources = { supported_camera_indices: number[]; videos: string[] }
type LiveState = {
  session_id: string | null
  status: string
  source_label: string | null
  persistence_state: string
}
type Diagnostics = {
  health: Health | null
  model: Model | null
  sources: Sources | null
  live: LiveState | null
  checkedAt: string
}
type Draft = {
  sourceType: MonitoringPreferences['sourceType']
  cameraIndex: number
  inferenceSize: MonitoringPreferences['inferenceSize']
  maxFrames: string
  maxDuration: string
}

function asDraft(preferences: MonitoringPreferences): Draft {
  return { ...preferences, maxFrames: String(preferences.maxFrames), maxDuration: String(preferences.maxDuration) }
}
function asPreferences(draft: Draft): MonitoringPreferences {
  return { ...draft, maxFrames: Number(draft.maxFrames), maxDuration: Number(draft.maxDuration) }
}
function readable(value: string | null | undefined) {
  if (!value) return '—'
  return value.replaceAll('_', ' ').replace(/^./, char => char.toUpperCase())
}

export default function SystemSettings() {
  const [stored, setStored] = useState(readMonitoringPreferences)
  const [draft, setDraft] = useState(() => asDraft(stored))
  const [feedback, setFeedback] = useState<{ text: string; kind: 'success' | 'error' } | null>(null)
  const [diagnostics, setDiagnostics] = useState<Diagnostics | null>(null)
  const [revision, setRevision] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    const config = { signal: controller.signal, timeout: 6000 }
    void Promise.allSettled([
      api.get<Health>('/health', config),
      api.get<Model>('/model', config),
      api.get<Sources>('/live/sources', config),
      api.get<LiveState>('/live/status', config),
    ]).then(([health, model, sources, live]) => {
      if (controller.signal.aborted) return
      setDiagnostics({
        health: health.status === 'fulfilled' ? health.value.data : null,
        model: model.status === 'fulfilled' ? model.value.data : null,
        sources: sources.status === 'fulfilled' ? sources.value.data : null,
        live: live.status === 'fulfilled' ? live.value.data : null,
        checkedAt: new Date().toLocaleTimeString(),
      })
    })
    return () => controller.abort()
  }, [revision])

  const candidate = asPreferences(draft)
  const valid = validateMonitoringPreferences(candidate)
  const dirty = candidate.sourceType !== stored.sourceType
    || candidate.cameraIndex !== stored.cameraIndex
    || candidate.inferenceSize !== stored.inferenceSize
    || candidate.maxFrames !== stored.maxFrames
    || candidate.maxDuration !== stored.maxDuration
  const active = diagnostics?.live ? ['starting', 'running', 'stopping'].includes(diagnostics.live.status) : false
  const healthOk = diagnostics?.health?.status === 'ok'

  function edit<K extends keyof Draft>(key: K, value: Draft[K]) {
    setDraft(previous => ({ ...previous, [key]: value }))
    setFeedback(null)
  }

  function save() {
    if (!valid) return
    try {
      saveMonitoringPreferences(candidate)
      setStored(candidate)
      setDraft(asDraft(candidate))
      setFeedback({ kind: 'success', text: 'Saved in this browser. These defaults will load the next time Live Monitoring is opened.' })
    } catch {
      setFeedback({ kind: 'error', text: 'Preferences could not be saved. Browser storage may be blocked; the previous saved defaults remain unchanged.' })
    }
  }

  function reset() {
    try {
      const defaults = resetMonitoringPreferences()
      setStored(defaults)
      setDraft(asDraft(defaults))
      setFeedback({ kind: 'success', text: 'Monitoring defaults restored. Existing sessions, incidents and the database are unchanged.' })
    } catch {
      setFeedback({ kind: 'error', text: 'Could not reset browser preferences. Browser storage may be blocked.' })
    }
  }

  function refresh() {
    setDiagnostics(null)
    setRevision(previous => previous + 1)
  }

  const checks = [
    { label: 'Backend health', route: '/api/v1/health', ok: healthOk, detail: diagnostics?.health ? `${diagnostics.health.service} · v${diagnostics.health.version} · ${readable(diagnostics.health.status)}` : 'Health response unavailable', icon: Activity },
    { label: 'Model metadata', route: '/api/v1/model', ok: !!diagnostics?.model, detail: diagnostics?.model ? `${diagnostics.model.architecture} · ${diagnostics.model.weights_available ? 'Weights available' : 'Weights unavailable'}` : 'Model response unavailable', icon: Cpu },
    { label: 'Monitoring sources', route: '/api/v1/live/sources', ok: !!diagnostics?.sources, detail: diagnostics?.sources ? `${diagnostics.sources.supported_camera_indices.length} supported camera indices · ${diagnostics.sources.videos.length} local videos` : 'Source response unavailable', icon: Camera },
    { label: 'Monitoring controller', route: '/api/v1/live/status', ok: !!diagnostics?.live, detail: diagnostics?.live ? `${readable(diagnostics.live.status)} · ${diagnostics.live.source_label ?? 'No source'}` : 'Live controller response unavailable', icon: Settings },
  ]

  return (
    <div className="page settings-page">
      <div className="page-heading">
        <div><h1>System Settings</h1><p>Configure monitoring defaults and inspect local system availability.</p></div>
        <button type="button" className="secondary-button" onClick={refresh} disabled={diagnostics === null}><RefreshCw size={16} />{diagnostics === null ? 'Checking…' : 'Refresh diagnostics'}</button>
      </div>

      <div className="settings-top-cards">
        <article className="panel settings-overview-card"><div><span>Backend connection</span><strong>{diagnostics === null ? 'Checking' : healthOk ? 'Online' : 'Unavailable'}</strong></div><div className={`settings-status-icon ${healthOk ? 'settings-icon-green' : ''}`}><Activity size={23} /></div></article>
        <article className="panel settings-overview-card"><div><span>Model weights</span><strong>{diagnostics === null ? 'Checking' : diagnostics.model ? diagnostics.model.weights_available ? 'Available' : 'Unavailable' : 'Unknown'}</strong></div><div className={`settings-status-icon ${diagnostics?.model?.weights_available ? 'settings-icon-green' : ''}`}><Cpu size={23} /></div></article>
        <article className="panel settings-overview-card"><div><span>Monitoring controller</span><strong>{diagnostics === null ? 'Checking' : readable(diagnostics.live?.status)}</strong></div><div className="settings-status-icon"><Camera size={23} /></div></article>
      </div>

      <div className="settings-two-col">
        <section className="panel settings-preferences">
          <div className="settings-section-head"><div className="section-heading"><h2>Monitoring Defaults</h2><p>Settings applied when opening a new Live Monitoring workspace.</p></div><span className="settings-pill settings-neutral">Browser local</span></div>
          {active && <div className="settings-notice settings-warning"><TriangleAlert size={17} /><span>A monitoring session is active. Saving defaults will not change or stop that session. <NavLink to="/monitoring">Return to Live Monitoring.</NavLink></span></div>}
          <div className="settings-fields">
            <div>
              <label htmlFor="settings-source">Default source</label>
              <select id="settings-source" value={draft.sourceType} onChange={event => edit('sourceType', event.target.value as MonitoringPreferences['sourceType'])}><option value="webcam">Webcam</option><option value="video">Local video</option></select>
              <small>For local video, select the file in Live Monitoring.</small>
            </div>
            <div>
              <label htmlFor="settings-camera">Preferred camera index</label>
              <select id="settings-camera" value={draft.cameraIndex} onChange={event => edit('cameraIndex', Number(event.target.value))}>
                {[0, 1, 2, 3].map(index => <option key={index} value={index}>Camera {index}{index === 0 ? ' (default)' : ''}</option>)}
              </select>
              <small>Camera availability is checked when monitoring starts.</small>
            </div>
            <div className="settings-field-wide">
              <label htmlFor="settings-resolution">Preferred inference resolution</label>
              <select id="settings-resolution" value={draft.inferenceSize} onChange={event => edit('inferenceSize', Number(event.target.value) as MonitoringPreferences['inferenceSize'])}>
                <option value={960}>960 px — Selected model default</option><option value={640}>640 px — Lower resolution</option>
              </select>
            </div>
            <div>
              <label htmlFor="settings-frames">Default frame limit</label>
              <input id="settings-frames" type="number" min={1} max={18000} step={1} value={draft.maxFrames} onChange={event => edit('maxFrames', event.target.value)} />
              <small>Allowed: 1–18,000 frames</small>
            </div>
            <div>
              <label htmlFor="settings-duration">Default duration (seconds)</label>
              <input id="settings-duration" type="number" min={1} max={900} step={1} value={draft.maxDuration} onChange={event => edit('maxDuration', event.target.value)} />
              <small>Allowed: 1–900 seconds</small>
            </div>
          </div>
          {!valid && <div className="settings-notice settings-warning" role="alert"><TriangleAlert size={16} /><span>Enter valid whole-number limits within the supported ranges.</span></div>}
          {feedback && <div className={`settings-notice ${feedback.kind === 'success' ? 'settings-success' : 'settings-warning'}`} role="status">{feedback.kind === 'success' ? <ShieldCheck size={17} /> : <TriangleAlert size={17} />}<span>{feedback.text}</span></div>}
          <div className="settings-actions">
            <button type="button" className="settings-save" disabled={!valid || !dirty} onClick={save}><Save size={16} /> Save defaults</button>
            <button type="button" className="secondary-button" onClick={reset}><RefreshCw size={15} /> Restore defaults</button>
            <span className="settings-edit-label">{dirty ? 'Unsaved changes' : 'No unsaved changes'}</span>
          </div>
          <p className="settings-note">Defaults are stored only in this browser, not in the backend database. They do not change the model file, temporal detection logic, Image Analysis settings, or an active monitoring configuration.</p>
          <NavLink to="/monitoring" className="settings-link">Open Live Monitoring <ArrowRight size={14} /></NavLink>
        </section>

        <section className="panel">
          <div className="settings-section-head"><div className="section-heading"><h2>Backend Diagnostics</h2><p>Read-only checks through the existing API proxy.</p></div><span className="settings-pill settings-neutral">{diagnostics ? `Checked ${diagnostics.checkedAt}` : 'Checking'}</span></div>
          <div className="settings-diagnostic-list">
            {checks.map(({ label, detail, route, ok, icon: Icon }) => (
              <div key={route} className="settings-check">
                <div className="settings-check-icon"><Icon size={19} /></div>
                <div className="settings-check-body"><strong>{label}</strong><code>{route}</code><small>{diagnostics ? detail : 'Requesting endpoint…'}</small></div>
                <span className={`settings-pill ${diagnostics ? ok ? 'settings-green' : 'settings-red' : 'settings-neutral'}`}>{diagnostics ? ok ? 'Responding' : 'Check failed' : 'Checking'}</span>
              </div>
            ))}
          </div>
          <div className="settings-actions"><a className="secondary-button" href="http://127.0.0.1:8000/docs" target="_blank" rel="noreferrer">Open API documentation <ArrowRight size={14} /></a></div>
          <p className="settings-note">Endpoint responses verify connectivity, not GPU inference performance. Use Live Monitoring or Image Analysis to test inference.</p>
        </section>
      </div>

      <section className="panel">
        <div className="settings-section-head"><div className="section-heading"><h2>Local Sources &amp; Model</h2><p>Values reported by the backend at the last diagnostic check.</p></div><span className="settings-pill settings-neutral">Read only</span></div>
        <div className="settings-detail-grid">
          <div><span>Backend service</span><strong>{diagnostics?.health?.service ?? '—'}</strong></div>
          <div><span>API version</span><strong>{diagnostics?.health?.version ?? '—'}</strong></div>
          <div><span>Model file</span><strong className="settings-mono">{diagnostics?.model?.model_file ?? '—'}</strong></div>
          <div><span>Backend inference default</span><strong>{diagnostics?.model ? diagnostics.model.inference_size + ' px' : '—'}</strong></div>
          <div><span>Supported resolutions</span><strong>{diagnostics?.model?.supported_inference_sizes.map(size => size + ' px').join(' / ') ?? '—'}</strong></div>
          <div><span>Supported camera indices</span><strong>{diagnostics?.sources?.supported_camera_indices.join(', ') ?? '—'}</strong></div>
          <div><span>Last known session</span><strong>{readable(diagnostics?.live?.status)}</strong></div>
          <div><span>Persistence state</span><strong>{readable(diagnostics?.live?.persistence_state)}</strong></div>
        </div>
        <div className="settings-source-list"><h3>Available local video filenames</h3>
          {diagnostics?.sources ? diagnostics.sources.videos.length ? <div className="settings-source-tags">{diagnostics.sources.videos.map(video => <span key={video}><Camera size={14} />{video}</span>)}</div> : <p>No supported videos found.</p> : <p>Local source list not loaded.</p>}
          <small>Camera indices are supported configuration options, not proof that those devices are present.</small>
        </div>
      </section>

      <div className="settings-two-col">
        <section className="panel">
          <div className="section-heading"><h2>Session &amp; Upload Limits</h2><p>Documented limits enforced by the current backend implementation.</p></div>
          <div className="settings-rows">
            <div><span>Concurrent live sessions</span><strong>1</strong></div>
            <div><span>Maximum frames per session</span><strong>18,000</strong></div>
            <div><span>Maximum session duration</span><strong>900 seconds</strong></div>
            <div><span>Image upload formats</span><strong>JPEG / PNG</strong></div>
            <div><span>Maximum image upload</span><strong>8 MiB</strong></div>
            <div><span>Maximum image dimensions</span><strong>4096 × 4096 px</strong></div>
          </div>
          <p className="settings-note">These limits are not editable in this interface. During monitoring, the shared GPU inference reservation prevents concurrent Image Analysis requests.</p>
        </section>
        <section className="panel">
          <div className="section-heading"><h2>Temporal Compliance Defaults</h2><p>Engineering thresholds from the current compliance implementation.</p></div>
          <div className="settings-rows">
            <div><span>Missing confirmation</span><strong>2.0 s</strong></div>
            <div><span>Recovery confirmation</span><strong>1.0 s</strong></div>
            <div><span>Incident cooldown</span><strong>10.0 s</strong></div>
            <div><span>Stale worker timeout</span><strong>5.0 s</strong></div>
            <div><span>Maximum evidence gap</span><strong>0.5 s</strong></div>
          </div>
          <p className="settings-note">Documented defaults, not a query of the active engine configuration. These engineering thresholds are not validated occupational safety standards. Review individual session configuration snapshots in Monitoring History.</p>
          <NavLink to="/history" className="settings-link">Open session history <ArrowRight size={14} /></NavLink>
        </section>
      </div>

      <section className="panel settings-deployment">
        <div className="section-heading"><h2>Deployment and Data Handling</h2><p>Current development scope and known limitations.</p></div>
        <div className="settings-deployment-grid">
          <div><Database size={21} /><div><strong>Local database</strong><p>SQLite is the development default. PostgreSQL configuration exists but has not been runtime-tested.</p></div></div>
          <div><ShieldCheck size={21} /><div><strong>Local-only prototype</strong><p>No production authentication or authorization. Keep backend and development frontend bound to loopback.</p></div></div>
          <div><Camera size={21} /><div><strong>Frame privacy</strong><p>The live controller retains only its latest annotated JPEG in memory; it does not record continuous video. Incident evidence storage is metadata-only.</p></div></div>
        </div>
        <div className="settings-notice settings-warning"><TriangleAlert size={18} /><span>Do not expose the unauthenticated server or private workplace media to the public. Production security, retention policy and deployment validation remain future work.</span></div>
      </section>

      <div className="panel settings-disclaimer"><ShieldCheck size={20} /><span>VisionGuard AI is a safety decision-support prototype. Human review is required.</span></div>
    </div>
  )
}
