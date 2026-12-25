import { useEffect, useState } from 'react'
import {
  ChartColumn, Database, RefreshCw, ShieldCheck,
  TriangleAlert, Users,
} from 'lucide-react'
import {
  Bar, BarChart, CartesianGrid, Line, LineChart,
  ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import { api } from '../api'
import './SafetyAnalytics.css'

type Summary = {
  sessions_total: number
  sessions_by_status: Record<string, number>
  incidents_total: number
  incidents_by_status: Record<string, number>
  incidents_by_review: Record<string, number>
  incidents_by_category: Record<string, number>
  recovered_incidents: number
  frames_processed: number
  worker_frame_observations: number
  unique_track_generations_total: number
  aggregate_pipeline_fps: number | null
  timed_sessions: number
  observation_counts: Record<string, Record<string, number>>
}

type Trend = {
  date_utc: string
  helmet: number
  vest: number
  total: number
}

type Trends = {
  days: number
  time_basis: string
  items: Trend[]
}

type Category = {
  category: string
  active: number
  closed: number
  total: number
}

type Categories = {
  items: Category[]
}

type AllTimeData = {
  summary: Summary | null
  categories: Categories | null
}

type Series = 'total' | 'helmet' | 'vest'

const COLORS = {
  teal: '#2DD4BF',
  blue: '#3B82F6',
  green: '#22C55E',
  red: '#EF4444',
  amber: '#F59E0B',
  slate: '#64748B',
  grid: '#233044',
  tick: '#94A3B8',
}

const evidence = [
  { key: 'present_evidence', label: 'Present', color: COLORS.green },
  { key: 'missing_evidence', label: 'Missing', color: COLORS.red },
  { key: 'unknown', label: 'Unknown', color: COLORS.slate },
  { key: 'conflicting_evidence', label: 'Conflict', color: COLORS.amber },
]

const tooltipStyle = {
  backgroundColor: '#111827',
  border: '1px solid #304059',
  borderRadius: 8,
  color: '#F8FAFC',
  fontSize: 12,
}

const axisTick = { fill: COLORS.tick, fontSize: 11 }

function format(value: number | null | undefined, decimals?: number) {
  if (value == null || !Number.isFinite(value)) return '—'
  return decimals === undefined ? value.toLocaleString('en-US') : value.toFixed(decimals)
}

function readable(value: string) {
  return value.replaceAll('_', ' ').replace(/^./, character => character.toUpperCase())
}

function ChartError({ message }: { message: string }) {
  return <div className="analytics-error" role="alert"><TriangleAlert size={18} />{message}</div>
}

function ChartLegend({ items }: { items: { label: string; color: string }[] }) {
  return <div className="analytics-legend">{items.map(item => (
    <span key={item.label}><i style={{ backgroundColor: item.color }} />{item.label}</span>
  ))}</div>
}

function TrendChart({ data, series }: { data: Trends; series: Series }) {
  const label = series === 'total' ? 'Total incidents' : readable(series) + ' incidents'
  const color = series === 'total' ? COLORS.teal : series === 'helmet' ? COLORS.amber : COLORS.blue
  const peak = data.items.reduce((max, item) => Math.max(max, item[series]), 0)
  const total = data.items.reduce((sum, item) => sum + item[series], 0)

  if (data.items.length === 0) return <p className="panel-note">No trend data returned for this period.</p>

  return (
    <>
      <div className="analytics-trend-summary">
        <div><span>{label} in selected period</span><strong>{format(total)}</strong></div>
        <div><span>Peak in one day</span><strong>{format(peak)}</strong></div>
        <div><span>Returned days</span><strong>{format(data.items.length)}</strong></div>
      </div>
      <div className="analytics-chart">
        <ResponsiveContainer width="100%" height={270}>
          <LineChart data={data.items} margin={{ top: 12, right: 15, left: 0, bottom: 4 }}>
            <CartesianGrid stroke={COLORS.grid} strokeDasharray="3 4" vertical={false} />
            <XAxis dataKey="date_utc" tick={axisTick} tickFormatter={(value: string) => value.slice(5)} minTickGap={20} axisLine={{ stroke: COLORS.grid }} tickLine={false} />
            <YAxis allowDecimals={false} domain={[0, Math.max(1, peak)]} width={38} tick={axisTick} axisLine={false} tickLine={false} />
            <Tooltip contentStyle={tooltipStyle} labelStyle={{ color: '#CBD5E1' }} />
            <Line type="linear" dataKey={series} name={label} stroke={color} strokeWidth={2.5} dot={data.items.length <= 14 ? { r: 3 } : false} activeDot={{ r: 5 }} isAnimationActive={false} />
          </LineChart>
        </ResponsiveContainer>
      </div>
      <ChartLegend items={[{ label, color }]} />
      {total === 0 && <p className="panel-note">No recorded {series === 'total' ? '' : series + ' '}incidents during this period. This is not evidence of complete PPE compliance.</p>}
      <p className="muted analytics-time-note">Dates use UTC. Time basis: {data.time_basis}.</p>
    </>
  )
}

function CategoryChart({ data }: { data: Categories }) {
  const rows = data.items.map(item => ({ ...item, label: readable(item.category) }))
  const total = rows.reduce((sum, row) => sum + row.total, 0)

  return (
    <>
      {total > 0 && (
        <div className="analytics-chart">
          <ResponsiveContainer width="100%" height={220}>
            <BarChart data={rows} margin={{ top: 10, right: 15, left: 0, bottom: 2 }}>
              <CartesianGrid stroke={COLORS.grid} strokeDasharray="3 4" vertical={false} />
              <XAxis dataKey="label" tick={axisTick} tickLine={false} axisLine={{ stroke: COLORS.grid }} />
              <YAxis allowDecimals={false} tick={axisTick} width={38} tickLine={false} axisLine={false} />
              <Tooltip contentStyle={tooltipStyle} labelStyle={{ color: '#CBD5E1' }} />
              <Bar dataKey="active" name="Active" stackId="lifecycle" fill={COLORS.red} isAnimationActive={false} />
              <Bar dataKey="closed" name="Closed" stackId="lifecycle" fill={COLORS.slate} isAnimationActive={false} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
      {total === 0 && <div className="analytics-empty"><ShieldCheck size={30} /><strong>No incidents recorded</strong><p>Nothing to distribute by category yet.</p></div>}
      <div className="analytics-table-scroll">
        <table className="analytics-table">
          <thead><tr><th>Category</th><th>Active</th><th>Closed</th><th>Total</th></tr></thead>
          <tbody>{rows.map(row => (
            <tr key={row.category}><td>{row.label}</td><td>{format(row.active)}</td><td>{format(row.closed)}</td><td>{format(row.total)}</td></tr>
          ))}</tbody>
        </table>
      </div>
      {total > 0 && <ChartLegend items={[{ label: 'Active', color: COLORS.red }, { label: 'Closed', color: COLORS.slate }]} />}
    </>
  )
}

function EvidenceChart({ counts }: { counts: Summary['observation_counts'] }) {
  const rows = [
    { name: 'Helmet', counts: counts.helmet },
    { name: 'Safety vest', counts: counts.vest },
  ]

  const complete = rows.every(row => row.counts && evidence.every(item => typeof row.counts[item.key] === 'number'))

  if (!complete) return <p className="panel-note">Complete PPE evidence counts are unavailable.</p>

  const data = rows.map(row => ({
    name: row.name,
    ...Object.fromEntries(evidence.map(item => [item.key, row.counts[item.key]])),
  }))

  const max = Math.max(1, ...rows.map(row => evidence.reduce((sum, item) => sum + row.counts[item.key], 0)))

  return (
    <>
      <div className="analytics-chart">
        <ResponsiveContainer width="100%" height={230}>
          <BarChart data={data} layout="vertical" margin={{ top: 10, right: 15, left: 4, bottom: 6 }}>
            <CartesianGrid stroke={COLORS.grid} strokeDasharray="3 4" horizontal={false} />
            <XAxis type="number" allowDecimals={false} domain={[0, max]} tick={axisTick} tickLine={false} axisLine={{ stroke: COLORS.grid }} />
            <YAxis type="category" dataKey="name" width={85} tick={axisTick} tickLine={false} axisLine={false} />
            <Tooltip contentStyle={tooltipStyle} labelStyle={{ color: '#CBD5E1' }} />
            {evidence.map(item => <Bar key={item.key} dataKey={item.key} name={item.label} stackId="evidence" fill={item.color} isAnimationActive={false} />)}
          </BarChart>
        </ResponsiveContainer>
      </div>
      <ChartLegend items={evidence} />
      <div className="analytics-table-scroll">
        <table className="analytics-table">
          <thead><tr><th>PPE</th>{evidence.map(item => <th key={item.key}>{item.label}</th>)}</tr></thead>
          <tbody>{rows.map(row => <tr key={row.name}><td>{row.name}</td>{evidence.map(item => <td key={item.key}>{format(row.counts[item.key])}</td>)}</tr>)}</tbody>
        </table>
      </div>
      <p className="panel-note">Frame-level evidence includes uncertain and conflicting observations. These counts are not worker compliance percentages.</p>
    </>
  )
}

function SessionChart({ counts }: { counts: Record<string, number> }) {
  const data = Object.entries(counts).map(([status, count]) => ({ status: readable(status), count }))
  if (data.length === 0) return <p className="muted">No session status data returned.</p>

  return (
    <>
      <div className="analytics-chart">
        <ResponsiveContainer width="100%" height={240}>
          <BarChart data={data} margin={{ top: 10, right: 10, left: 0, bottom: 4 }}>
            <CartesianGrid stroke={COLORS.grid} strokeDasharray="3 4" vertical={false} />
            <XAxis dataKey="status" tick={axisTick} tickLine={false} axisLine={{ stroke: COLORS.grid }} interval={0} />
            <YAxis allowDecimals={false} domain={[0, Math.max(1, ...data.map(item => item.count))]} width={32} tick={axisTick} axisLine={false} tickLine={false} />
            <Tooltip contentStyle={tooltipStyle} labelStyle={{ color: '#CBD5E1' }} />
            <Bar dataKey="count" name="Sessions" fill={COLORS.teal} radius={[4, 4, 0, 0]} isAnimationActive={false} />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <div className="analytics-status-counts">
        {data.map(item => <div key={item.status}><span>{item.status}</span><strong>{format(item.count)}</strong></div>)}
      </div>
    </>
  )
}

export default function SafetyAnalytics() {
  const [days, setDays] = useState(7)
  const [series, setSeries] = useState<Series>('total')
  const [refreshKey, setRefreshKey] = useState(0)
  const [allTime, setAllTime] = useState<AllTimeData | null>(null)
  const [trends, setTrends] = useState<Trends | null>(null)
  const [trendError, setTrendError] = useState('')

  useEffect(() => {
    const controller = new AbortController()
    const config = { signal: controller.signal }

    void Promise.allSettled([
      api.get<Summary>('/analytics/summary', config),
      api.get<Categories>('/analytics/categories', config),
    ]).then(([summary, categories]) => {
      if (controller.signal.aborted) return
      setAllTime({
        summary: summary.status === 'fulfilled' ? summary.value.data : null,
        categories: categories.status === 'fulfilled' ? categories.value.data : null,
      })
    })

    return () => controller.abort()
  }, [refreshKey])

  useEffect(() => {
    const controller = new AbortController()
    void api.get<Trends>('/analytics/trends', {
      params: { days },
      signal: controller.signal,
    }).then(response => {
      if (!controller.signal.aborted) setTrends(response.data)
    }).catch(() => {
      if (!controller.signal.aborted) setTrendError('Unable to load incident trends. Check the backend and refresh.')
    })
    return () => controller.abort()
  }, [days, refreshKey])

  function refresh() {
    setAllTime(null)
    setTrends(null)
    setTrendError('')
    setRefreshKey(value => value + 1)
  }

  function changeDays(value: number) {
    if (value === days) return
    setTrends(null)
    setTrendError('')
    setDays(value)
  }

  const summary = allTime?.summary
  const categories = allTime?.categories

  const metrics = summary ? [
    { label: 'Recorded sessions', value: format(summary.sessions_total), icon: Database },
    { label: 'Potential incidents', value: format(summary.incidents_total), icon: TriangleAlert },
    { label: 'Pending human review', value: format(summary.incidents_by_review.pending), icon: Users },
    { label: 'Human-confirmed incidents', value: format(summary.incidents_by_review.confirmed), icon: ShieldCheck },
  ] : []

  return (
    <div className="page">
      <div className="page-heading">
        <div><h1>Safety Analytics</h1><p>Explore historical monitoring activity, incident trends and PPE evidence.</p></div>
        <button type="button" className="secondary-button" onClick={refresh}><RefreshCw size={16} /> Refresh analytics</button>
      </div>

      <div className="analytics-period-title"><h2>All-time overview</h2><span>All recorded sessions</span></div>

      {!allTime && <div className="panel" role="status">Loading summary and categories...</div>}
      {allTime && !summary && <ChartError message="Unable to retrieve historical summary statistics." />}

      {summary && (
        <div className="metrics-grid">
          {metrics.map(item => {
            const Icon = item.icon
            return <article className="panel metric-card" key={item.label}>
              <div className="metric-heading"><span>{item.label}</span><div className="metric-icon"><Icon size={19} /></div></div>
              <strong className="metric-value">{item.value}</strong><p className="muted">All-time database records</p>
            </article>
          })}
        </div>
      )}

      <section className="panel">
        <div className="analytics-section-head">
          <div className="section-heading"><h2>Daily Incident Trends</h2><p>Temporal incident counts by UTC recording date.</p></div>
          <div className="analytics-controls">
            <div><label htmlFor="analytics-days">Time range</label><select id="analytics-days" value={days} onChange={e => changeDays(Number(e.target.value))}>
              <option value={7}>Last 7 days</option><option value={14}>Last 14 days</option><option value={30}>Last 30 days</option><option value={90}>Last 90 days</option>
            </select></div>
            <div><label htmlFor="analytics-series">Incident category</label><select id="analytics-series" value={series} onChange={e => setSeries(e.target.value as Series)}>
              <option value="total">All incidents</option><option value="helmet">Helmet</option><option value="vest">Safety vest</option>
            </select></div>
          </div>
        </div>
        {trendError && <ChartError message={trendError} />}
        {!trends && !trendError && <p className="muted" role="status">Loading incident trends...</p>}
        {trends && <TrendChart data={trends} series={series} />}
      </section>

      <div className="analytics-period-title"><h2>All-time distributions</h2><span>Not limited by the trend date filter</span></div>

      <div className="analytics-grid">
        <section className="panel">
          <div className="section-heading"><h2>Incident Categories</h2><p>Active and closed incidents by PPE type.</p></div>
          {categories ? <CategoryChart data={categories} /> : allTime ? <ChartError message="Category distribution unavailable." /> : <p className="muted">Loading categories...</p>}
        </section>
        <section className="panel">
          <div className="section-heading"><h2>Monitoring Session Status</h2><p>Lifecycle status of recorded sessions.</p></div>
          {summary ? <SessionChart counts={summary.sessions_by_status} /> : <p className="muted">{allTime ? 'Session distribution unavailable.' : 'Loading session data...'}</p>}
        </section>
        <section className="panel analytics-evidence">
          <div className="section-heading"><h2>PPE Observation Evidence</h2><p>All-time frame-level evidence by equipment category.</p></div>
          {summary ? <EvidenceChart counts={summary.observation_counts} /> : <p className="muted">{allTime ? 'Evidence distribution unavailable.' : 'Loading observation counts...'}</p>}
        </section>
        <section className="panel">
          <div className="section-heading"><h2>Human Review</h2><p>Review decisions remain separate from the AI incident lifecycle.</p></div>
          {summary ? (
            <>
              {Object.entries(summary.incidents_by_review).map(([state, count]) => <div className="data-row" key={state}><span>{readable(state)}</span><strong>{format(count)}</strong></div>)}
              <div className="data-row"><span>Confirmed recovery</span><strong>{format(summary.recovered_incidents)}</strong></div>
              <p className="panel-note">Track loss and session termination do not establish confirmed recovery.</p>
            </>
          ) : <p className="muted">Review statistics unavailable.</p>}
        </section>
        <section className="panel">
          <div className="section-heading"><h2>Historical Processing</h2><p>Measured performance from persisted monitoring sessions.</p></div>
          {summary ? (
            <>
              <div className="data-row"><span>Aggregate pipeline FPS</span><strong className="accent-text">{format(summary.aggregate_pipeline_fps, 2)}</strong></div>
              <div className="data-row"><span>Timed sessions</span><strong>{format(summary.timed_sessions)}</strong></div>
              <div className="data-row"><span>Processed frames</span><strong>{format(summary.frames_processed)}</strong></div>
              <div className="data-row"><span>Worker-frame observations</span><strong>{format(summary.worker_frame_observations)}</strong></div>
              <div className="data-row"><span>Track generations</span><strong>{format(summary.unique_track_generations_total)}</strong></div>
              <p className="panel-note">These are historical measurements, not live FPS or unique worker identities.</p>
            </>
          ) : <p className="muted">Processing statistics unavailable.</p>}
        </section>
      </div>

      <div className="panel analytics-disclaimer">
        <ChartColumn size={20} />
        <span>These analytics support human safety review. They do not establish a certified compliance rate.</span>
      </div>
    </div>
  )
}
