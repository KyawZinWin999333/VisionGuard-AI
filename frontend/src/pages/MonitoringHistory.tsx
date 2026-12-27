import { useEffect, useState } from 'react'
import { NavLink } from 'react-router'
import {
  Camera, Film, History, RefreshCw, ChevronLeft, ChevronRight,
  TriangleAlert, X, Activity, Database, Users, Clock,
} from 'lucide-react'
import { api } from '../api'
import './MonitoringHistory.css'

type SessionStatus = 'created' | 'running' | 'completed' | 'failed' | 'interrupted'

type Session = {
  session_id: string
  source_type: 'webcam' | 'video'
  source_label: string
  model_file: string
  inference_size: number
  time_basis: string
  status: SessionStatus
  config_snapshot: Record<string, unknown>
  created_at_utc: string
  started_at_utc: string | null
  ended_at_utc: string | null
  first_observation_at: number | null
  last_observation_at: number | null
  session_end_reason: string | null
}

type SessionStatistics = {
  session_id: string
  frames_processed: number
  unique_tracking_ids: number
  unique_track_generations: number
  worker_frame_observations: number
  pipeline_fps: number | null
  processing_seconds: number | null
  peak_active_incidents: number
  summary: Record<string, unknown>
  updated_at_utc: string
}

type SessionDetail = {
  session: Session
  statistics: SessionStatistics | null
  incident_count: number
}

type Page<T> = {
  total: number
  limit: number
  offset: number
  items: T[]
}

type Incident = {
  incident_id: string
  category: 'helmet' | 'vest'
  track_id: number
  track_generation: number
  status: 'active' | 'closed'
  review_status: 'pending' | 'confirmed' | 'dismissed'
  closure_reason: 'recovered' | 'track_lost' | 'session_ended' | null
  recovered: boolean
}

const PAGE_SIZE = 10

const configuration = [
  ['missing_confirmation_seconds', 'Missing confirmation'],
  ['recovery_confirmation_seconds', 'Recovery confirmation'],
  ['incident_cooldown_seconds', 'Incident cooldown'],
  ['stale_worker_timeout_seconds', 'Stale worker timeout'],
  ['max_evidence_gap_seconds', 'Maximum evidence gap'],
] as const

function readable(value: string | null | undefined) {
  return value ? value.replaceAll('_', ' ').replace(/^./, c => c.toUpperCase()) : '—'
}

function sourceLabel(label: string) {
  return label.split(/[\\/]/).filter(Boolean).pop() || '—'
}

function number(value: number | null | undefined, decimals?: number) {
  if (value === null || value === undefined || !Number.isFinite(value)) return '—'
  return decimals === undefined
    ? value.toLocaleString('en-US')
    : value.toFixed(decimals)
}

function seconds(value: number | null | undefined) {
  return value == null || !Number.isFinite(value) ? '—' : value.toFixed(3) + ' s'
}

function utc(value: string | null | undefined) {
  if (!value) return '—'
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? value : date.toISOString().replace('T', ' ').slice(0, 19) + ' UTC'
}

function Status({ value }: { value: string }) {
  return <span className={'history-status history-status-' + value}>{readable(value)}</span>
}

function Pagination({
  offset, total, count, change,
}: {
  offset: number
  total: number
  count: number
  change: (offset: number) => void
}) {
  if (total === 0) return null

  return (
    <div className="history-pagination">
      <span className="muted">Showing {count > 0 ? offset + 1 : 0}–{Math.min(offset + count, total)} of {total}</span>
      <div>
        <button className="secondary-button" type="button" disabled={offset === 0} onClick={() => change(Math.max(0, offset - PAGE_SIZE))}>
          <ChevronLeft size={16} /> Previous
        </button>
        <button className="secondary-button" type="button" disabled={offset + PAGE_SIZE >= total} onClick={() => change(offset + PAGE_SIZE)}>
          Next <ChevronRight size={16} />
        </button>
      </div>
    </div>
  )
}

function ErrorMessage({ message }: { message: string }) {
  return <div className="history-error" role="alert"><TriangleAlert size={20} />{message}</div>
}

function EvidenceCounts({ label, value }: { label: string; value: unknown }) {
  const entries = value !== null && typeof value === 'object' && !Array.isArray(value)
    ? Object.entries(value).filter(([, count]) => typeof count === 'number' && Number.isFinite(count))
    : []

  return (
    <div>
      <h3>{label}</h3>
      {entries.length === 0
        ? <p className="muted">No evidence counts reported.</p>
        : entries.map(([state, count]) => (
          <div className="data-row" key={state}>
            <span>{readable(state)}</span>
            <strong>{number(count as number)}</strong>
          </div>
        ))}
    </div>
  )
}

function SessionIncidents({ sessionId }: { sessionId: string }) {
  const [offset, setOffset] = useState(0)
  const [page, setPage] = useState<Page<Incident> | null>(null)
  const [error, setError] = useState('')
  const [retry, setRetry] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    void api.get<Page<Incident>>('/incidents', {
      params: { session_id: sessionId, limit: PAGE_SIZE, offset },
      signal: controller.signal,
    }).then(response => {
      if (!controller.signal.aborted) setPage(response.data)
    }).catch(() => {
      if (!controller.signal.aborted) setError('Unable to load incidents for this session.')
    })
    return () => controller.abort()
  }, [sessionId, offset, retry])

  function change(next: number) {
    setPage(null)
    setError('')
    if (next === offset) setRetry(previous => previous + 1)
    else setOffset(next)
  }

  return (
    <section className="history-associated">
      <div className="history-section-head">
        <div className="section-heading">
          <h2>Associated incidents</h2>
          <p>Incident records filtered by this exact session ID.</p>
        </div>
        <NavLink className="secondary-button" to="/incidents">Incident management</NavLink>
      </div>

      {error && <><ErrorMessage message={error} /><button className="secondary-button history-retry" type="button" onClick={() => change(offset)}>Retry</button></>}
      {!page && !error && <p className="muted" role="status">Loading associated incidents...</p>}
      {page && page.items.length === 0 && <p className="panel-note">No potential incidents recorded for this session. This does not establish full PPE compliance.</p>}
      {page && page.items.length > 0 && (
        <div className="history-table-scroll">
          <table className="history-table">
            <thead><tr><th>Incident ID</th><th>Category</th><th>Track / generation</th><th>AI lifecycle</th><th>Human review</th><th>Closure reason</th><th>Recovered</th></tr></thead>
            <tbody>{page.items.map(item => (
              <tr key={item.incident_id}>
                <td title={item.incident_id}><span style={{ display: 'inline-block', width: '16ch', whiteSpace: 'normal', overflowWrap: 'anywhere', fontFamily: 'ui-monospace, monospace' }}>{item.incident_id}</span></td>
                <td>{readable(item.category)}</td>
                <td>#{item.track_id} / G{item.track_generation}</td>
                <td><Status value={item.status} /></td>
                <td><Status value={item.review_status} /></td>
                <td>{readable(item.closure_reason)}</td>
                <td>{item.recovered ? 'Yes' : 'No'}</td>
              </tr>
            ))}</tbody>
          </table>
        </div>
      )}
      {page && <Pagination offset={page.offset} total={page.total} count={page.items.length} change={change} />}
    </section>
  )
}

function DetailPanel({ id, close }: { id: string; close: () => void }) {
  const [detail, setDetail] = useState<SessionDetail | null>(null)
  const [error, setError] = useState('')
  const [retry, setRetry] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    void api.get<SessionDetail>('/sessions/' + encodeURIComponent(id), { signal: controller.signal })
      .then(response => {
        if (!controller.signal.aborted) setDetail(response.data)
      })
      .catch(() => {
        if (!controller.signal.aborted) setError('Unable to retrieve this session.')
      })
    return () => controller.abort()
  }, [id, retry])

  const session = detail?.session
  const stats = detail?.statistics

  const metrics = [
    { title: 'Processed frames', value: number(stats?.frames_processed), icon: Database },
    { title: 'Historical pipeline FPS', value: number(stats?.pipeline_fps, 2), icon: Activity },
    { title: 'Worker-frame observations', value: number(stats?.worker_frame_observations), icon: Users },
    { title: 'Processing time', value: seconds(stats?.processing_seconds), icon: Clock },
  ]

  return (
    <section className="panel history-detail">
      <div className="history-section-head">
        <div className="section-heading">
          <h2>Session details</h2>
          <p>{session ? sourceLabel(session.source_label) : 'Retrieving recorded session'}</p>
        </div>
        <button className="secondary-button" onClick={close} type="button"><X size={16} /> Close details</button>
      </div>
      {error && (
        <><ErrorMessage message={error} /><button className="secondary-button history-retry" type="button" onClick={() => { setError(''); setRetry(n => n + 1) }}>Retry</button></>
      )}
      {!detail && !error && <p className="muted" role="status">Loading session details...</p>}
      {detail && session && (
        <>
          {stats ? (
            <div className="history-metrics">
              {metrics.map(metric => {
                const Icon = metric.icon
                return <article className="history-metric" key={metric.title}><div><span>{metric.title}</span><Icon size={18} /></div><strong>{metric.value}</strong></article>
              })}
            </div>
          ) : <p className="panel-note">No processing statistics have been persisted for this session.</p>}
          <div className="history-detail-grid">
            <div className="history-subpanel">
              <h3>Session information</h3>
              <div className="data-row"><span>Session ID</span><strong className="history-id">{session.session_id}</strong></div>
              <div className="data-row"><span>Source type</span><strong>{readable(session.source_type)}</strong></div>
              <div className="data-row"><span>Source</span><strong>{sourceLabel(session.source_label)}</strong></div>
              <div className="data-row"><span>Status</span><Status value={session.status} /></div>
              <div className="data-row"><span>End reason</span><strong>{readable(session.session_end_reason)}</strong></div>
              <div className="data-row"><span>Model</span><strong>{sourceLabel(session.model_file)}</strong></div>
              <div className="data-row"><span>Inference resolution</span><strong>{session.inference_size} px</strong></div>
              <div className="data-row"><span>Associated incidents</span><strong>{number(detail.incident_count)}</strong></div>
            </div>
            <div className="history-subpanel">
              <h3>Timestamps and observation clock</h3>
              <div className="data-row"><span>Created (UTC)</span><strong>{utc(session.created_at_utc)}</strong></div>
              <div className="data-row"><span>Started (UTC)</span><strong>{utc(session.started_at_utc)}</strong></div>
              <div className="data-row"><span>Ended (UTC)</span><strong>{utc(session.ended_at_utc)}</strong></div>
              <div className="data-row"><span>Observation time basis</span><strong>{readable(session.time_basis)}</strong></div>
              <div className="data-row"><span>First observation</span><strong>{seconds(session.first_observation_at)}</strong></div>
              <div className="data-row"><span>Last observation</span><strong>{seconds(session.last_observation_at)}</strong></div>
              <div className="data-row"><span>Observed time span</span><strong>{seconds(session.first_observation_at !== null && session.last_observation_at !== null ? session.last_observation_at - session.first_observation_at : null)}</strong></div>
              <p className="panel-note">Observation times are relative to the reported clock, not UTC timestamps. Processing time is measured separately.</p>
            </div>
            <div className="history-subpanel">
              <h3>Tracking and incidents</h3>
              <div className="data-row"><span>Unique tracking IDs</span><strong>{number(stats?.unique_tracking_ids)}</strong></div>
              <div className="data-row"><span>Unique track generations</span><strong>{number(stats?.unique_track_generations)}</strong></div>
              <div className="data-row"><span>Peak active incidents</span><strong>{number(stats?.peak_active_incidents)}</strong></div>
              <div className="data-row"><span>Statistics updated (UTC)</span><strong>{utc(stats?.updated_at_utc)}</strong></div>
              <p className="panel-note">Track IDs are temporary and scoped to this session; they are not worker identities.</p>
            </div>
            <div className="history-subpanel">
              <h3>Recorded temporal configuration</h3>
              {configuration.map(([key, label]) => {
                const value = session.config_snapshot[key]
                return <div className="data-row" key={key}><span>{label}</span><strong>{typeof value === 'number' ? seconds(value) : '—'}</strong></div>
              })}
            </div>
            {stats && (
              <>
                <div className="history-subpanel"><EvidenceCounts label="Helmet observations" value={stats.summary.helmet_observations} /></div>
                <div className="history-subpanel"><EvidenceCounts label="Vest observations" value={stats.summary.vest_observations} /></div>
              </>
            )}
          </div>
          {stats && <p className="panel-note">Evidence counts show only states returned by the API. Missing evidence does not establish a confirmed temporal incident.</p>}
          <SessionIncidents sessionId={session.session_id} />
        </>
      )}
    </section>
  )
}

export default function MonitoringHistory() {
  const [status, setStatus] = useState('')
  const [source, setSource] = useState('')
  const [offset, setOffset] = useState(0)
  const [refreshKey, setRefreshKey] = useState(0)
  const [page, setPage] = useState<Page<Session> | null>(null)
  const [error, setError] = useState('')
  const [selected, setSelected] = useState<string | null>(null)

  useEffect(() => {
    const controller = new AbortController()
    void api.get<Page<Session>>('/sessions', {
      params: {
        limit: PAGE_SIZE,
        offset,
        ...(status ? { status } : {}),
        ...(source ? { source_type: source } : {}),
      },
      signal: controller.signal,
    }).then(response => {
      if (!controller.signal.aborted) setPage(response.data)
    }).catch(() => {
      if (!controller.signal.aborted) setError('Unable to retrieve monitoring history. Check the backend connection.')
    })
    return () => controller.abort()
  }, [status, source, offset, refreshKey])

  function prepareList() {
    setPage(null)
    setError('')
    setSelected(null)
  }

  function refresh() {
    prepareList()
    setOffset(0)
    setRefreshKey(previous => previous + 1)
  }

  function changePage(next: number) {
    prepareList()
    setOffset(next)
  }

  return (
    <div className="page">
      <div className="page-heading">
        <div><h1>Monitoring History</h1><p>Review recorded monitoring sessions, processing statistics and associated incidents.</p></div>
        <button type="button" className="secondary-button" onClick={refresh}><RefreshCw size={16} /> Refresh history</button>
      </div>
      <section className="panel">
        <div className="section-heading"><h2>Session Filters</h2><p>Filter sessions by source type and lifecycle status.</p></div>
        <div className="history-filters">
          <div>
            <label htmlFor="history-source">Source type</label>
            <select id="history-source" value={source} onChange={e => { prepareList(); setOffset(0); setSource(e.target.value) }}>
              <option value="">All sources</option><option value="webcam">Webcam</option><option value="video">Video</option>
            </select>
          </div>
          <div>
            <label htmlFor="history-status">Session status</label>
            <select id="history-status" value={status} onChange={e => { prepareList(); setOffset(0); setStatus(e.target.value) }}>
              <option value="">All statuses</option>{['created', 'running', 'completed', 'failed', 'interrupted'].map(value => <option value={value} key={value}>{readable(value)}</option>)}
            </select>
          </div>
          <button className="secondary-button" type="button" onClick={() => { setSource(''); setStatus(''); refresh() }}>Clear filters</button>
        </div>
      </section>
      <section className="panel">
        <div className="section-heading"><h2>Recorded sessions</h2><p>{page ? number(page.total) + ' matching sessions' : 'Historical sessions'}</p></div>
        {error && <ErrorMessage message={error} />}
        {!page && !error && <p className="muted" role="status">Loading session records...</p>}
        {page && page.items.length === 0 && <div className="history-empty"><History size={40} /><h3>No sessions found</h3><p className="muted">{source || status ? 'Try clearing the filters.' : 'No monitoring sessions have been recorded.'}</p></div>}
        {page && page.items.length > 0 && (
          <div className="history-table-scroll">
            <table className="history-table">
              <thead><tr><th>Source</th><th>Session ID</th><th>Status</th><th>Started (UTC)</th><th>Resolution</th><th>End reason</th><th>Action</th></tr></thead>
              <tbody>{page.items.map(session => {
                const Icon = session.source_type === 'webcam' ? Camera : Film
                return (
                  <tr key={session.session_id} className={selected === session.session_id ? 'history-selected' : ''}>
                    <td><div className="history-source"><Icon size={19} /><div><strong>{sourceLabel(session.source_label)}</strong><small>{readable(session.source_type)}</small></div></div></td>
                    <td title={session.session_id}><span style={{ display: 'inline-block', width: '16ch', whiteSpace: 'normal', overflowWrap: 'anywhere', fontFamily: 'ui-monospace, monospace' }}>{session.session_id}</span></td>
                    <td><Status value={session.status} /></td>
                    <td>{utc(session.started_at_utc)}</td>
                    <td>{session.inference_size} px</td>
                    <td>{readable(session.session_end_reason)}</td>
                    <td><button type="button" className="secondary-button" aria-expanded={selected === session.session_id} onClick={() => setSelected(session.session_id)}>{selected === session.session_id ? 'Viewing details' : 'View details'}</button></td>
                  </tr>
                )
              })}</tbody>
            </table>
          </div>
        )}
        {page && <Pagination offset={page.offset} total={page.total} count={page.items.length} change={changePage} />}
      </section>
      {selected && <DetailPanel key={selected} id={selected} close={() => setSelected(null)} />}
    </div>
  )
}
