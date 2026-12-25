import { useEffect, useRef, useState } from 'react'
import { isAxiosError } from 'axios'
import {
  Activity, ArrowRight, Camera, Clock, Database, History, Play,
  RefreshCw, ShieldCheck, Square, TriangleAlert, Users,
} from 'lucide-react'
import { NavLink } from 'react-router'
import { api } from '../api'
import { readMonitoringPreferences } from '../data/monitoringPreferences'
import './LiveMonitoring.css'

type SourceType = 'webcam' | 'video'
type LiveStatus = 'idle' | 'starting' | 'running' | 'stopping' | 'completed' | 'failed' | 'interrupted'
type Persistence = 'not_started' | 'running' | 'persisted' | 'failed_or_unconfirmed'

type LiveSources = {
  supported_camera_indices: number[]
  videos: string[]
}

type LiveWorker = {
  track_id: number
  track_generation: number
  helmet_evidence: string
  helmet_status: string
  vest_evidence: string
  vest_status: string
}

type LiveIncident = {
  incident_id: string
  session_id: string
  track_id: number
  track_generation: number
  category: string
  status: 'active' | 'closed'
  confirmed_at: number
  closure_reason: string | null
  recovered: boolean
  confirmation_duration_seconds: number
  active_duration_seconds: number | null
}

type LiveState = {
  session_id: string | null
  status: LiveStatus
  source_type: SourceType | null
  source_label: string | null
  inference_size: number | null
  max_frames: number | null
  max_duration_seconds: number | null
  time_basis: 'media' | 'monotonic' | null
  frames_processed: number
  frame_sequence: number
  elapsed_seconds: number
  pipeline_fps: number | null
  current_workers: number
  worker_frame_observations: number
  active_incidents: number
  incidents_total: number
  workers: LiveWorker[]
  recent_incidents: LiveIncident[]
  persistence_state: Persistence
  end_reason: string | null
  message: string | null
}

const ACTIVE = new Set<LiveStatus>(['starting', 'running', 'stopping'])

const STATUS_LABELS: Record<LiveStatus, string> = {
  idle: 'Idle', starting: 'Starting', running: 'Running', stopping: 'Stopping',
  completed: 'Completed', failed: 'Failed', interrupted: 'Interrupted',
}

const PERSISTENCE_LABELS: Record<Persistence, string> = {
  not_started: 'Not started', running: 'Recording',
  persisted: 'Saved to database', failed_or_unconfirmed: 'Save unconfirmed',
}

const EVIDENCE_LABELS: Record<string, string> = {
  present_evidence: 'Present evidence', missing_evidence: 'Missing evidence',
  unknown: 'Unknown evidence', conflicting_evidence: 'Conflicting evidence',
}

const COMPLIANCE_LABELS: Record<string, string> = {
  unknown: 'Unknown', pending_compliance: 'Pending compliance',
  compliant: 'Compliant', pending_violation: 'Pending violation',
  violation_active: 'Potential violation', pending_recovery: 'Pending recovery',
}

function readable(value: string | null | undefined) {
  if (!value) return '—'
  return value.replaceAll('_', ' ').replace(/^./, character => character.toUpperCase())
}

function format(value: number | null | undefined, digits?: number) {
  if (value == null || !Number.isFinite(value)) return '—'
  return digits === undefined ? value.toLocaleString('en-US') : value.toFixed(digits)
}

function seconds(value: number | null | undefined) {
  return value == null || !Number.isFinite(value) ? '—' : value.toFixed(2) + ' s'
}

function describeError(error: unknown, fallback: string) {
  if (isAxiosError<{ detail?: unknown }>(error)) {
    const detail = error.response?.data?.detail
    if (typeof detail === 'string') return detail
    if (error.response?.status === 422) return 'The monitoring configuration was rejected. Check the source and limits.'
  }
  return fallback
}

function statusTone(status: LiveStatus) {
  if (status === 'running' || status === 'completed') return 'green'
  if (status === 'failed') return 'red'
  if (status === 'starting' || status === 'stopping' || status === 'interrupted') return 'amber'
  return 'neutral'
}

function complianceTone(status: string) {
  if (status === 'compliant') return 'green'
  if (status === 'violation_active') return 'red'
  if (status.startsWith('pending_')) return 'amber'
  return 'neutral'
}

function EquipmentStatus({ label, status, evidence }: { label: string; status: string; evidence: string }) {
  return (
    <div className="live-equipment">
      <span className="live-equipment-label">{label}</span>
      <span className={`live-pill live-${complianceTone(status)}`}>{COMPLIANCE_LABELS[status] ?? readable(status)}</span>
      <small>{EVIDENCE_LABELS[evidence] ?? readable(evidence)}</small>
    </div>
  )
}

function LiveNotice({ text }: { text: string }) {
  return <div className="live-notice" role="alert"><TriangleAlert size={18} /><span>{text}</span></div>
}

function Feed({ state, connected }: { state: LiveState | null; connected: boolean }) {
  const [retry, setRetry] = useState(0)
  const [failedKey, setFailedKey] = useState<string | null>(null)
  const active = state ? ACTIVE.has(state.status) : false
  const sessionId = state?.session_id
  const endpoint = active ? 'stream' : 'frame'
  const url = state && sessionId && state.frame_sequence > 0
    ? `/api/v1/live/${encodeURIComponent(sessionId)}/${endpoint}?view=${retry}`
    : null
  const failed = url !== null && failedKey === url

  return (
    <section className="panel live-feed-panel" aria-label="Annotated monitoring feed">
      <div className="live-section-head">
        <div className="section-heading">
          <h2>Monitoring Feed</h2>
          <p>{state?.source_label ? `${readable(state.source_type)} · ${state.source_label}` : 'Select a source to start monitoring.'}</p>
        </div>
        <span className={`live-pill live-${state && connected ? statusTone(state.status) : 'neutral'}`}>
          <i className="live-dot" />
          {!connected ? 'Status unavailable' : state ? STATUS_LABELS[state.status] : 'Connecting'}
        </span>
      </div>
      <div className="live-viewport">
        {url && !failed ? (
          <img
            key={url}
            className="live-feed-image"
            src={url}
            alt={active ? 'Live annotated PPE monitoring feed' : 'Last annotated frame from the completed monitoring session'}
            onError={() => setFailedKey(url)}
          />
        ) : (
          <div className="live-feed-empty">
            {failed ? <TriangleAlert size={34} /> : <Camera size={38} />}
            <strong>{failed ? 'Feed unavailable' : active ? 'Waiting for annotated frames' : 'No annotated frame available'}</strong>
            <p>{failed ? 'Check the backend connection or reconnect to the feed.' : active ? 'The AI pipeline is preparing or processing the source.' : 'Start a webcam or video session to view PPE detections.'}</p>
            {failed && (
              <button type="button" className="secondary-button" onClick={() => setRetry(value => value + 1)}>
                <RefreshCw size={15} /> Reconnect feed
              </button>
            )}
          </div>
        )}
        {url && !failed && (
          <div className="live-viewport-tag"><i className={active && connected ? 'live-indicator live-indicator-on' : 'live-indicator'} />{!connected ? 'Connection uncertain' : active ? 'Live processing' : 'Last captured frame'}</div>
        )}
      </div>
      <div className="live-feed-footer">
        <span><Camera size={14} /> {state?.inference_size ? `${state.inference_size} px inference` : 'No source selected'}</span>
        <span><Activity size={14} /> {state?.time_basis === 'media' ? 'Media observation clock' : state?.time_basis === 'monotonic' ? 'Monotonic observation clock' : 'Observation clock —'}</span>
        <span>Latest frame #{format(state?.frame_sequence)}</span>
        {url && !failed && (
          <button type="button" className="live-text-button" onClick={() => setRetry(value => value + 1)}><RefreshCw size={13} /> Reconnect</button>
        )}
      </div>
    </section>
  )
}

export default function LiveMonitoring() {
  const [sources, setSources] = useState<LiveSources | null>(null)
  const [sourceError, setSourceError] = useState<string | null>(null)
  const [sourceRevision, setSourceRevision] = useState(0)
  const [state, setState] = useState<LiveState | null>(null)
  const [statusError, setStatusError] = useState<string | null>(null)
  const [actionError, setActionError] = useState<string | null>(null)
  const [action, setAction] = useState<'start' | 'stop' | null>(null)
  const actionRef = useRef(false)
  const requestVersion = useRef(0)

  const [preferences] = useState(readMonitoringPreferences)
  const [sourceType, setSourceType] = useState<SourceType>(preferences.sourceType)
  const [cameraIndex, setCameraIndex] = useState(preferences.cameraIndex)
  const [videoName, setVideoName] = useState('')
  const [inferenceSize, setInferenceSize] = useState<640 | 960>(preferences.inferenceSize)
  const [maxFrames, setMaxFrames] = useState(String(preferences.maxFrames))
  const [maxDuration, setMaxDuration] = useState(String(preferences.maxDuration))

  useEffect(() => {
    const controller = new AbortController()
    void api.get<LiveSources>('/live/sources', { signal: controller.signal, timeout: 5000 })
      .then(response => {
        if (controller.signal.aborted) return
        setSources(response.data)
        setSourceError(null)
      })
      .catch((error: unknown) => {
        if (!controller.signal.aborted) setSourceError(describeError(error, 'Unable to load local source options.'))
      })
    return () => controller.abort()
  }, [sourceRevision])

  // One polling request at a time; requests made before a command cannot
  // overwrite a later start/stop response. Unmounting never stops the backend.
  useEffect(() => {
    const controller = new AbortController()
    let timer: ReturnType<typeof setTimeout> | undefined
    async function poll() {
      if (controller.signal.aborted) return
      const version = requestVersion.current
      try {
        if (!actionRef.current) {
          const response = await api.get<LiveState>('/live/status', { signal: controller.signal, timeout: 5000 })
          if (!controller.signal.aborted && !actionRef.current && version === requestVersion.current) {
            setState(response.data)
            setStatusError(null)
          }
        }
      } catch (error: unknown) {
        if (!controller.signal.aborted && !actionRef.current && version === requestVersion.current) {
          setStatusError(describeError(error, 'Live status could not be refreshed. Displayed values may be stale.'))
        }
      } finally {
        if (!controller.signal.aborted) timer = setTimeout(() => { void poll() }, 1000)
      }
    }
    void poll()
    return () => {
      controller.abort()
      if (timer !== undefined) clearTimeout(timer)
    }
  }, [])

  const active = state ? ACTIVE.has(state.status) : false
  const connected = state !== null && statusError === null
  const configurationLocked = active || action !== null
  const selectedVideo = sources?.videos.includes(videoName) ? videoName : sources?.videos[0] ?? ''
  const selectedCamera = sources?.supported_camera_indices.includes(cameraIndex)
    ? cameraIndex : sources?.supported_camera_indices[0] ?? null
  const frameLimit = Number(maxFrames)
  const durationLimit = Number(maxDuration)
  const validLimits = Number.isInteger(frameLimit) && frameLimit >= 1 && frameLimit <= 18000
    && Number.isInteger(durationLimit) && durationLimit >= 1 && durationLimit <= 900
  const sourceReady = sourceType === 'webcam' ? selectedCamera !== null : !!selectedVideo
  const canStart = connected && !configurationLocked && sources !== null && sourceReady && validLimits
  const canStop = !!state?.session_id && (state.status === 'starting' || state.status === 'running') && action === null

  async function command(kind: 'start' | 'stop') {
    if (actionRef.current || (kind === 'start' ? !canStart : !canStop)) return
    actionRef.current = true
    requestVersion.current += 1
    setAction(kind)
    setActionError(null)
    try {
      const path = kind === 'start' ? '/live/start' : `/live/${encodeURIComponent(state!.session_id!)}/stop`
      const payload = kind === 'start' ? {
        source_type: sourceType,
        ...(sourceType === 'webcam' ? { camera_index: selectedCamera } : { video_name: selectedVideo }),
        inference_size: inferenceSize,
        max_frames: frameLimit,
        max_duration_seconds: durationLimit,
      } : undefined
      const response = await api.post<LiveState>(path, payload, { timeout: 10000 })
      setState(response.data)
      setStatusError(null)
    } catch (error: unknown) {
      setActionError(describeError(error, 'The request could not be confirmed. Wait for the next status refresh before retrying.'))
      setStatusError('Refreshing backend state after an unconfirmed command.')
    } finally {
      requestVersion.current += 1
      actionRef.current = false
      setAction(null)
    }
  }

  const processed = state?.frames_processed
  const progress = state?.max_frames && processed != null ? Math.min(100, processed / state.max_frames * 100) : 0
  const metrics = [
    { label: 'Processed frames', value: format(processed), detail: state?.max_frames ? `Limit: ${format(state.max_frames)} frames` : 'Current session', icon: Database, tone: '' },
    { label: 'Pipeline FPS', value: format(state?.pipeline_fps, 2), detail: 'Session-average throughput', icon: Activity, tone: '' },
    { label: 'Current workers', value: format(state?.current_workers), detail: 'Latest observed tracks', icon: Users, tone: '' },
    { label: 'Active incidents', value: format(state?.active_incidents), detail: `${format(state?.incidents_total)} detected in session`, icon: TriangleAlert, tone: state && state.active_incidents > 0 ? 'live-metric-alert' : '' },
  ]

  return (
    <div className="page live-page">
      <div className="page-heading">
        <div><h1>Live Monitoring</h1><p>Monitor PPE evidence and potential temporal incidents from a local camera or video.</p></div>
        <NavLink to="/history" className="secondary-button"><History size={17} /> Session history</NavLink>
      </div>

      {statusError && <LiveNotice text={statusError} />}
      {actionError && <LiveNotice text={actionError} />}
      {state?.status === 'failed' && <LiveNotice text={state.message ?? 'Monitoring failed. Check the backend terminal.'} />}

      <div className="live-metrics">
        {metrics.map(({ label, value, detail, icon: Icon, tone }) => (
          <div className={`panel live-metric ${tone}`} key={label}>
            <div className="live-metric-head"><span>{label}</span><div className="live-metric-icon"><Icon size={19} /></div></div>
            <strong>{value}</strong>
            <small>{detail}</small>
          </div>
        ))}
      </div>

      <div className="live-workspace">
        <Feed state={state} connected={connected} />
        <section className="panel live-config">
          <div className="live-section-head">
            <div className="section-heading"><h2>Monitoring Configuration</h2><p>Local monitoring source and session limits.</p></div>
            <button type="button" className="live-icon-button" aria-label="Refresh available sources" title="Refresh available sources" onClick={() => setSourceRevision(value => value + 1)} disabled={configurationLocked}><RefreshCw size={16} /></button>
          </div>
          {sourceError && <LiveNotice text={sourceError} />}
          {active && state ? (
            <div className="live-active-config">
              <div><span>Active source</span><strong>{state.source_label ?? '—'}</strong></div>
              <div><span>Source type</span><strong>{readable(state.source_type)}</strong></div>
              <div><span>Inference resolution</span><strong>{state.inference_size ?? '—'} px</strong></div>
              <div><span>Frame limit</span><strong>{format(state.max_frames)}</strong></div>
              <div><span>Duration limit</span><strong>{seconds(state.max_duration_seconds)}</strong></div>
            </div>
          ) : <fieldset className="live-fieldset" disabled={configurationLocked}>
            <legend className="live-sr-only">Source and limits</legend>
            <label className="live-label" htmlFor="live-source">Source type</label>
            <select id="live-source" value={sourceType} onChange={event => setSourceType(event.target.value as SourceType)}>
              <option value="webcam">Webcam</option><option value="video">Local video</option>
            </select>
            {sourceType === 'webcam' ? (
              <>
                <label className="live-label" htmlFor="live-camera">Camera index</label>
                <select id="live-camera" value={selectedCamera ?? ''} onChange={event => setCameraIndex(Number(event.target.value))}>
                  {selectedCamera === null && <option value="">No supported index loaded</option>}
                  {sources?.supported_camera_indices.map(index => <option key={index} value={index}>Camera {index}{index === 0 ? ' (default)' : ''}</option>)}
                </select>
                <small>Indices are supported options, not detected devices.</small>
              </>
            ) : (
              <>
                <label className="live-label" htmlFor="live-video">Video source</label>
                <select id="live-video" value={selectedVideo} onChange={event => setVideoName(event.target.value)}>
                  {!selectedVideo && <option value="">No local videos available</option>}
                  {sources?.videos.map(video => <option key={video} value={video}>{video}</option>)}
                </select>
                <small>Videos are selected from assets/video_test on the backend.</small>
              </>
            )}
            <label className="live-label" htmlFor="live-size">Inference resolution</label>
            <select id="live-size" value={inferenceSize} onChange={event => setInferenceSize(Number(event.target.value) as 640 | 960)}>
              <option value={960}>960 px — Default</option><option value={640}>640 px — Lower resolution</option>
            </select>
            <div className="live-limit-grid">
              <div><label className="live-label" htmlFor="live-frame-limit">Frame limit</label><input id="live-frame-limit" type="number" min={1} max={18000} step={1} value={maxFrames} onChange={event => setMaxFrames(event.target.value)} /></div>
              <div><label className="live-label" htmlFor="live-duration-limit">Duration (seconds)</label><input id="live-duration-limit" type="number" min={1} max={900} step={1} value={maxDuration} onChange={event => setMaxDuration(event.target.value)} /></div>
            </div>
            {!validLimits && <small className="live-validation">Enter 1–18,000 frames and 1–900 seconds.</small>}
          </fieldset>}
          <div className="live-control-buttons">
            <button className="live-start-button" type="button" disabled={!canStart} onClick={() => { void command('start') }}>
              {action === 'start' ? <RefreshCw className="live-spin" size={17} /> : <Play size={17} />} {action === 'start' ? 'Starting…' : 'Start monitoring'}
            </button>
            <button className="live-stop-button" type="button" disabled={!canStop} onClick={() => { void command('stop') }}>
              {action === 'stop' ? <RefreshCw className="live-spin" size={17} /> : <Square size={16} />} Stop
            </button>
          </div>
          <p className="live-config-note">{active ? 'Monitoring continues if you navigate away. Stop the session to release the camera and GPU.' : 'One monitoring session can run at a time. Image Analysis is unavailable while the GPU is reserved.'}</p>
        </section>
      </div>

      <section className="panel live-session">
        <div className="live-section-head">
          <div className="section-heading"><h2>Session Status</h2><p>Current or most recent monitoring session.</p></div>
          <span className={`live-pill live-${state?.persistence_state === 'persisted' ? 'green' : state?.persistence_state === 'failed_or_unconfirmed' ? 'red' : 'neutral'}`}><Database size={13} />{state ? PERSISTENCE_LABELS[state.persistence_state] : 'Connecting'}</span>
        </div>
        <div className="live-progress-head"><span>Frame limit progress</span><strong>{format(processed)} / {format(state?.max_frames)}</strong></div>
        <progress className="live-progress" aria-label="Frame limit progress" max={100} value={progress} />
        <div className="live-session-grid">
          <div><span>Elapsed processing time</span><strong><Clock size={15} /> {seconds(state?.elapsed_seconds)}</strong></div>
          <div><span>Duration limit</span><strong>{seconds(state?.max_duration_seconds)}</strong></div>
          <div><span>Worker-frame observations</span><strong>{format(state?.worker_frame_observations)}</strong></div>
          <div><span>End reason</span><strong>{readable(state?.end_reason)}</strong></div>
          <div className="live-session-id"><span>Session ID</span><strong>{state?.session_id ?? '—'}</strong></div>
        </div>
        {state?.message && <p className="live-session-message" role="status">{state.message}</p>}
      </section>

      <div className="live-detail-grid">
        <section className="panel live-workers">
          <div className="live-section-head">
            <div className="section-heading"><h2>Observed Workers</h2><p>Latest tracked workers and temporal PPE evidence.</p></div>
            <span className="live-pill live-neutral"><Users size={14} />{format(state?.current_workers)} current</span>
          </div>
          {state?.workers.length ? (
            <div className="live-worker-list">
              {state.workers.map(worker => (
                <article className="live-worker" key={`${worker.track_id}:${worker.track_generation}`}>
                  <div className="live-worker-title"><strong>Worker #{worker.track_id}</strong><small>Track generation {worker.track_generation}</small></div>
                  <div className="live-equipment-grid">
                    <EquipmentStatus label="Helmet" status={worker.helmet_status} evidence={worker.helmet_evidence} />
                    <EquipmentStatus label="Safety vest" status={worker.vest_status} evidence={worker.vest_evidence} />
                  </div>
                </article>
              ))}
            </div>
          ) : <div className="live-detail-empty"><Users size={25} /><strong>No current worker observations</strong><p>{active ? 'Workers will appear when valid tracks receive observations.' : 'No active worker tracks are being monitored.'}</p></div>}
        </section>

        <section className="panel live-incidents">
          <div className="live-section-head">
            <div className="section-heading"><h2>Recent Incidents</h2><p>Latest AI lifecycle records for this session.</p></div>
            <NavLink className="live-text-button" to="/incidents">View records <ArrowRight size={14} /></NavLink>
          </div>
          {state?.recent_incidents.length ? (
            <div className="live-incident-list">
              {[...state.recent_incidents].reverse().map(incident => (
                <article className="live-incident" key={incident.incident_id}>
                  <div className="live-incident-icon"><TriangleAlert size={18} /></div>
                  <div className="live-incident-body"><strong>{incident.category === 'helmet' ? 'Helmet' : incident.category === 'vest' ? 'Safety vest' : readable(incident.category)} — Potential incident</strong><p>Worker #{incident.track_id} · Generation {incident.track_generation}</p><small>Confirmed at {seconds(incident.confirmed_at)} on observation clock{incident.status === 'closed' ? ` · ${readable(incident.closure_reason)}${incident.recovered ? ' · Recovered' : ' · Recovery not confirmed'}` : ''}</small></div>
                  <span className={`live-pill live-${incident.status === 'active' ? 'red' : 'neutral'}`}>{readable(incident.status)}</span>
                </article>
              ))}
            </div>
          ) : <div className="live-detail-empty"><ShieldCheck size={25} /><strong>No recorded incidents in this session</strong><p>Absence of incidents does not establish full PPE compliance.</p></div>}
          <p className="live-incident-note">Human review is managed separately in Incident Management.</p>
        </section>
      </div>

      <div className="panel live-disclaimer"><ShieldCheck size={21} /><span>VisionGuard AI is a safety decision-support prototype. AI detections and engineering thresholds are not certified safety assessments; human review is required.</span></div>
    </div>
  )
}
