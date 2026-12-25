import { lazy, Suspense, useEffect, useRef, useState } from 'react'
import type { CSSProperties } from 'react'
import { api } from './api'
import './Responsive.css'

import {
  BrowserRouter,
  NavLink,
  Navigate,
  Route,
  Routes,
} from 'react-router'
import {
  Activity,
  ArrowRight,
  Camera,
  ChartColumn,
  Cpu,
  Database,
  History,
  Image,
  LayoutDashboard,
  PanelLeft,
  RefreshCw,
  Settings,
  ShieldCheck,
  TriangleAlert,
  X,
} from 'lucide-react'

const ImageAnalysis = lazy(() => import('./pages/ImageAnalysis'))
const IncidentManagement = lazy(() => import('./pages/IncidentManagement'))
const MonitoringHistory = lazy(() => import('./pages/MonitoringHistory'))
const SafetyAnalytics = lazy(() => import('./pages/SafetyAnalytics'))
const LiveMonitoring = lazy(() => import('./pages/LiveMonitoring'))
const ModelPerformance = lazy(() => import('./pages/ModelPerformance'))
const SystemSettings = lazy(() => import('./pages/SystemSettings'))

type HealthResponse = {
  status: string
  service: string
  version: string
}

type ModelResponse = {
  architecture: string
  model_file: string
  weights_available: boolean
  inference_size: number
  supported_inference_sizes: number[]
  classes: Record<string, string>
  disclaimer: string
}

type AnalyticsSummary = {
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

type DashboardData = {
  health: HealthResponse | null
  model: ModelResponse | null
  summary: AnalyticsSummary | null
}


const navigation = [
  { path: '/', name: 'Overview', icon: LayoutDashboard },
  { path: '/monitoring', name: 'Live Monitoring', icon: Camera },
  { path: '/image-analysis', name: 'Image Analysis', icon: Image },
  { path: '/incidents', name: 'Incident Management', icon: TriangleAlert },
  { path: '/history', name: 'Monitoring History', icon: History },
  { path: '/analytics', name: 'Safety Analytics', icon: ChartColumn },
  { path: '/model', name: 'AI Model Performance', icon: Cpu },
  { path: '/settings', name: 'System Settings', icon: Settings },
]

const evidenceTypes = [
  { key: 'present_evidence', label: 'Present', color: '#22C55E' },
  { key: 'missing_evidence', label: 'Missing', color: '#EF4444' },
  { key: 'unknown', label: 'Unknown', color: '#64748B' },
  { key: 'conflicting_evidence', label: 'Conflict', color: '#F59E0B' },
]

function formatNumber(value: number | null | undefined) {
  return value == null ? '—' : value.toLocaleString('en-US')
}

function EvidenceBar({
  name,
  counts,
}: {
  name: string
  counts: Record<string, number> | undefined
}) {
  if (!counts || evidenceTypes.some(item => counts[item.key] == null)) {
    return <p className="muted">{name}: evidence unavailable.</p>
  }

  const total = evidenceTypes.reduce(
    (sum, item) => sum + counts[item.key],
    0,
  )

  return (
    <div className="evidence-row">
      <div className="evidence-heading">
        <strong>{name}</strong>
        <span className="muted">
          {formatNumber(total)} observations
        </span>
      </div>

      {total > 0 ? (
        <div className="evidence-bar" aria-label={`${name} evidence distribution`}>
          {evidenceTypes.map(item => (
            <div
              key={item.key}
              title={`${item.label}: ${counts[item.key]}`}
              style={{
                backgroundColor: item.color,
                width: `${(counts[item.key] / total) * 100}%`,
              }}
            />
          ))}
        </div>
      ) : (
        <p className="muted">No observations recorded.</p>
      )}

      <div className="evidence-legend">
        {evidenceTypes.map(item => (
          <div key={item.key}>
            <span>
              <i style={{ backgroundColor: item.color }} />
              {item.label}
            </span>
            <strong>{formatNumber(counts[item.key])}</strong>
          </div>
        ))}
      </div>
    </div>
  )
}

function Overview({
  data,
  refresh,
}: {
  data: DashboardData | null
  refresh: () => void
}) {
  const summary = data?.summary
  const model = data?.model

  const metrics = summary
    ? [
        {
          title: 'Monitoring Sessions',
          value: formatNumber(summary.sessions_total),
          description: `${formatNumber(summary.sessions_by_status.completed)} completed`,
          icon: Database,
        },
        {
          title: 'Potential Incidents',
          value: formatNumber(summary.incidents_total),
          description: `${formatNumber(summary.incidents_by_status.active)} active incidents`,
          icon: TriangleAlert,
        },
        {
          title: 'Processed Frames',
          value: formatNumber(summary.frames_processed),
          description: 'Historical monitoring sessions',
          icon: Camera,
        },
        {
          title: 'Historical Pipeline FPS',
          value: summary.aggregate_pipeline_fps?.toFixed(2) ?? '—',
          description: `${formatNumber(summary.timed_sessions)} timed sessions`,
          icon: Activity,
        },
      ]
    : []

  return (
    <div className="page">
      <div className="page-heading">
        <div>
          <h1>Safety Overview</h1>
          <p>Monitoring activity, PPE evidence and safety incidents.</p>
        </div>

        <button
          type="button"
          className="secondary-button"
          onClick={refresh}
          disabled={data === null}
        >
          <RefreshCw size={16} />
          Refresh data
        </button>
      </div>

      {data === null && (
        <div className="panel" role="status">
          Loading dashboard data...
        </div>
      )}

      {data !== null && !summary && (
        <div className="panel error-panel" role="alert">
          <TriangleAlert size={22} />
          <div>
            <strong>Analytics unavailable</strong>
            <p>Check the FastAPI server and refresh the dashboard.</p>
          </div>
        </div>
      )}

      {summary && (
        <>
          <div className="metrics-grid">
            {metrics.map(metric => {
              const Icon = metric.icon

              return (
                <article key={metric.title} className="panel metric-card">
                  <div className="metric-heading">
                    <span>{metric.title}</span>
                    <div className="metric-icon">
                      <Icon size={19} />
                    </div>
                  </div>
                  <strong className="metric-value">{metric.value}</strong>
                  <p className="muted">{metric.description}</p>
                </article>
              )
            })}
          </div>

          <div className="dashboard-grid">
            <section className="panel">
              <div className="section-heading">
                <h2>PPE Evidence Distribution</h2>
                <p>Frame-level observations from recorded sessions.</p>
              </div>

              <EvidenceBar
                name="Helmet"
                counts={summary.observation_counts.helmet}
              />

              <EvidenceBar
                name="Safety Vest"
                counts={summary.observation_counts.vest}
              />

              <p className="panel-note">
                Missing evidence alone does not represent a temporally
                confirmed incident.
              </p>
            </section>

            <section className="panel">
              <div className="section-heading">
                <h2>Incident Summary</h2>
                <p>AI lifecycle and human review.</p>
              </div>

              <div className="data-row">
                <span>Helmet incidents</span>
                <strong>{formatNumber(summary.incidents_by_category.helmet)}</strong>
              </div>

              <div className="data-row">
                <span>Vest incidents</span>
                <strong>{formatNumber(summary.incidents_by_category.vest)}</strong>
              </div>

              <div className="data-row">
                <span>Pending review</span>
                <strong>{formatNumber(summary.incidents_by_review.pending)}</strong>
              </div>

              <div className="data-row">
                <span>Human-confirmed</span>
                <strong>{formatNumber(summary.incidents_by_review.confirmed)}</strong>
              </div>

              <div className="data-row">
                <span>Confirmed recovery</span>
                <strong>{formatNumber(summary.recovered_incidents)}</strong>
              </div>
            </section>

            <section className="panel">
              <div className="section-heading">
                <h2>Monitoring Activity</h2>
                <p>Historical processing records.</p>
              </div>

              <div className="data-row">
                <span>Worker-frame observations</span>
                <strong>{formatNumber(summary.worker_frame_observations)}</strong>
              </div>

              <div className="data-row">
                <span>Track generations</span>
                <strong>{formatNumber(summary.unique_track_generations_total)}</strong>
              </div>

              <div className="data-row">
                <span>Running sessions</span>
                <strong>{formatNumber(summary.sessions_by_status.running)}</strong>
              </div>

              <div className="data-row">
                <span>Completed sessions</span>
                <strong>{formatNumber(summary.sessions_by_status.completed)}</strong>
              </div>
            </section>

            <section className="panel">
              <div className="section-heading">
                <h2>AI Model Information</h2>
                <p>Current backend configuration.</p>
              </div>

              {model ? (
                <>
                  <div className="data-row">
                    <span>Architecture</span>
                    <strong>{model.architecture}</strong>
                  </div>

                  <div className="data-row">
                    <span>Inference size</span>
                    <strong>{model.inference_size} px</strong>
                  </div>

                  <div className="data-row">
                    <span>Detection classes</span>
                    <strong>{Object.keys(model.classes).length}</strong>
                  </div>

                  <div className="data-row">
                    <span>Model weights</span>
                    <strong className={model.weights_available ? 'success-text' : 'danger-text'}>
                      {model.weights_available ? 'Available' : 'Unavailable'}
                    </strong>
                  </div>
                </>
              ) : (
                <p className="muted">Model information unavailable.</p>
              )}
            </section>
          </div>
        </>
      )}

      <div className="quick-actions">
        <NavLink to="/monitoring" className="panel action-card">
          <Camera size={24} className="accent-text" />
          <div>
            <strong>Live Monitoring</strong>
            <p>Open the monitoring workspace</p>
          </div>
          <ArrowRight size={19} className="action-arrow" />
        </NavLink>

        <NavLink to="/image-analysis" className="panel action-card">
          <Image size={24} className="accent-text" />
          <div>
            <strong>Image Analysis</strong>
            <p>Open the image analysis workspace</p>
          </div>
          <ArrowRight size={19} className="action-arrow" />
        </NavLink>
      </div>
    </div>
  )
}

const sidebarMinimum = 240
const sidebarMaximum = 420
const sidebarDefault = 264
const sidebarWidthKey = 'visionguard.sidebar-width'

function clampSidebarWidth(width: number) {
  return Math.round(Math.min(sidebarMaximum, Math.max(sidebarMinimum, width)))
}

function Workspace() {
  const [menuOpen, setMenuOpen] = useState(false)
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false)
  const [sidebarWidth, setSidebarWidth] = useState(() => {
    try {
      const saved = window.localStorage.getItem(sidebarWidthKey)
      if (saved !== null && Number.isFinite(Number(saved))) {
        return clampSidebarWidth(Number(saved))
      }
    } catch {
      // Continue with the default width when storage is unavailable.
    }
    return sidebarDefault
  })
  const sidebarDragRef = useRef<{ pointerId: number; startX: number; startWidth: number } | null>(null)

  useEffect(() => {
    const timer = window.setTimeout(() => {
      try {
        window.localStorage.setItem(sidebarWidthKey, String(sidebarWidth))
      } catch {
        // Resizing remains usable without persistent storage.
      }
    }, 150)
    return () => window.clearTimeout(timer)
  }, [sidebarWidth])
  const menuButtonRef = useRef<HTMLButtonElement>(null)
  const sidebarRef = useRef<HTMLElement>(null)

  useEffect(() => {
    if (!menuOpen) return
    const media = window.matchMedia('(max-width: 1024px)')
    if (!media.matches) return
    const drawer = sidebarRef.current
    if (!drawer) return

    drawer.querySelector<HTMLButtonElement>('.vg-close-navigation')?.focus()

    function handleKey(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        event.preventDefault()
        setMenuOpen(false)
        menuButtonRef.current?.focus()
        return
      }
      if (event.key !== 'Tab') return
      const items = Array.from(drawer?.querySelectorAll<HTMLElement>(
        'a[href], button:not([disabled]), [tabindex="0"]'
      ) ?? []).filter(item => item.getClientRects().length > 0)
      const first = items[0]
      const last = items[items.length - 1]
      if (!first || !last) return
      const outside = !drawer?.contains(document.activeElement)
      if (event.shiftKey && (outside || document.activeElement === first)) {
        event.preventDefault()
        last.focus()
      } else if (!event.shiftKey && (outside || document.activeElement === last)) {
        event.preventDefault()
        first.focus()
      }
    }

    function handleResize(event: MediaQueryListEvent) {
      if (!event.matches) setMenuOpen(false)
    }

    window.addEventListener('keydown', handleKey)
    media.addEventListener('change', handleResize)
    return () => {
      window.removeEventListener('keydown', handleKey)
      media.removeEventListener('change', handleResize)
    }
  }, [menuOpen])

  function closeNavigation() {
    setMenuOpen(false)
    menuButtonRef.current?.focus()
  }
  const [data, setData] = useState<DashboardData | null>(null)
  const [refreshKey, setRefreshKey] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    const config = { signal: controller.signal }

    void Promise.allSettled([
      api.get<HealthResponse>('/health', config),
      api.get<ModelResponse>('/model', config),
      api.get<AnalyticsSummary>('/analytics/summary', config),
    ]).then(([health, model, summary]) => {
      if (controller.signal.aborted) return

      setData({
        health: health.status === 'fulfilled' ? health.value.data : null,
        model: model.status === 'fulfilled' ? model.value.data : null,
        summary: summary.status === 'fulfilled' ? summary.value.data : null,
      })
    })

    return () => controller.abort()
  }, [refreshKey])

  function refresh() {
    setData(null)
    setRefreshKey(previous => previous + 1)
  }

  const connected = data?.health?.status === 'ok'

  return (
    <div
      className={`app-shell${sidebarCollapsed ? ' vg-sidebar-collapsed' : ''}`}
      style={{ '--vg-sidebar-width': `${sidebarWidth}px` } as CSSProperties}
    >
      <a className="vg-skip-link" href="#main-content">Skip to main content</a>
      {menuOpen && (
        <button
          type="button"
          className="mobile-overlay"
          aria-label="Close navigation"
          tabIndex={-1}
          onClick={closeNavigation}
        />
      )}

      <aside
        id="workspace-navigation"
        ref={sidebarRef}
        className={`sidebar ${menuOpen ? 'sidebar-open' : ''}`}
      >
        <button
          type="button"
          className="vg-close-navigation"
          aria-label="Close navigation"
          onClick={closeNavigation}
        >
          <X size={20} />
        </button>
        <div className="brand">
          <div className="brand-icon">
            <img src="/visionguard-logo.svg" width={40} height={40} alt="" />
          </div>

          <div>
            <strong>VisionGuard<span> AI</span></strong>
            <p>Safety intelligence</p>
          </div>
          <button
            type="button"
            className="vg-brand-sidebar-toggle"
            aria-controls="workspace-navigation"
            aria-expanded={!sidebarCollapsed}
            aria-label="Collapse sidebar"
            title="Collapse sidebar"
            onClick={() => {
              setSidebarCollapsed(true)
              requestAnimationFrame(() => document.querySelector<HTMLButtonElement>('.vg-desktop-sidebar-toggle')?.focus())
            }}
          >
            <PanelLeft size={21} strokeWidth={1.6} />
          </button>
        </div>

        <nav className="navigation" aria-label="Main navigation">
          {navigation.map(item => {
            const Icon = item.icon

            return (
              <NavLink
                key={item.path}
                to={item.path}
                end={item.path === '/'}
                onClick={() => {
                  setMenuOpen(false)
                  if (window.matchMedia('(max-width: 1024px)').matches) {
                    requestAnimationFrame(() => document.getElementById('main-content')?.focus())
                  }
                }}
                className={({ isActive }) =>
                  `nav-link ${isActive ? 'nav-active' : ''}`
                }
              >
                <Icon size={19} />
                <span>{item.name}</span>
              </NavLink>
            )
          })}
        </nav>

        <div className="sidebar-footer">
          <ShieldCheck size={20} />
          <p>See Risks. Prevent Incidents. Protect People.</p>
          <small>Local safety decision-support prototype</small>
        </div>
      </aside>

      {!sidebarCollapsed && (
        <div
          className="vg-sidebar-resizer"
          role="separator"
          aria-label="Resize sidebar"
          aria-orientation="vertical"
          aria-controls="workspace-navigation"
          aria-valuemin={sidebarMinimum}
          aria-valuemax={sidebarMaximum}
          aria-valuenow={sidebarWidth}
          title="Drag to resize; double-click to reset"
          tabIndex={0}
          onPointerDown={event => {
            if (event.button !== 0) return
            event.preventDefault()
            event.currentTarget.focus()
            sidebarDragRef.current = {
              pointerId: event.pointerId,
              startX: event.clientX,
              startWidth: sidebarWidth,
            }
            event.currentTarget.setPointerCapture(event.pointerId)
          }}
          onPointerMove={event => {
            const drag = sidebarDragRef.current
            if (!drag || drag.pointerId !== event.pointerId) return
            setSidebarWidth(clampSidebarWidth(drag.startWidth + event.clientX - drag.startX))
          }}
          onPointerUp={() => { sidebarDragRef.current = null }}
          onPointerCancel={() => { sidebarDragRef.current = null }}
          onLostPointerCapture={() => { sidebarDragRef.current = null }}
          onDoubleClick={() => setSidebarWidth(sidebarDefault)}
          onKeyDown={event => {
            if (event.key === 'ArrowLeft' || event.key === 'ArrowRight') {
              event.preventDefault()
              const step = event.key === 'ArrowLeft' ? -12 : 12
              setSidebarWidth(previous => clampSidebarWidth(previous + step))
            } else if (event.key === 'Home' || event.key === 'End') {
              event.preventDefault()
              setSidebarWidth(event.key === 'Home' ? sidebarMinimum : sidebarMaximum)
            }
          }}
        />
      )}

      <div className="main-area">
        <header className="topbar">
          <div className="header-title">
            <button
              type="button"
              className="vg-desktop-sidebar-toggle"
              aria-controls="workspace-navigation"
              aria-expanded={!sidebarCollapsed}
              aria-label="Expand sidebar"
              title="Expand sidebar"
              onClick={() => {
                setSidebarCollapsed(false)
                requestAnimationFrame(() => document.querySelector<HTMLButtonElement>('.vg-brand-sidebar-toggle')?.focus())
              }}
            >
              <img src="/visionguard-logo.svg" width={28} height={28} alt="" />
            </button>
            <button
              type="button"
              className="menu-button"
              ref={menuButtonRef}
              aria-controls="workspace-navigation"
              aria-label={menuOpen ? 'Close navigation' : 'Open navigation'}
              aria-expanded={menuOpen}
              onClick={() => setMenuOpen(previous => !previous)}
            >
              {menuOpen ? <X size={22} /> : <PanelLeft size={22} strokeWidth={1.6} />}
            </button>
          </div>

          <div className="header-right">
            <span className="local-label">Local environment</span>

            <div
              role="status"
              className={`connection-badge ${
                data === null ? 'checking' : connected ? 'online' : 'offline'
              }`}
            >
              <span className="status-dot" />
              {data === null
                ? 'Checking backend'
                : connected
                  ? 'Backend online'
                  : 'Backend unavailable'}
            </div>
          </div>
        </header>

        <main id="main-content" className="main-content" tabIndex={-1}>
          <Suspense fallback={
            <div className="page">
              <div className="panel pending-page" role="status" aria-live="polite">
                <Activity size={27} className="accent-text" />
                <h2>Loading workspace</h2>
                <p>Preparing this page.</p>
              </div>
            </div>
          }>
            <Routes>
              <Route
                path="/"
                element={<Overview data={data} refresh={refresh} />}
              />

              <Route
                path="/monitoring"
                element={<LiveMonitoring />}
              />

              <Route
                path="/image-analysis"
                element={<ImageAnalysis />}
              />

              <Route
                path="/incidents"
                element={<IncidentManagement />}
              />

              <Route
                path="/history"
                element={<MonitoringHistory />}
              />

              <Route
                path="/analytics"
                element={<SafetyAnalytics />}
              />

              <Route
                path="/model"
                element={<ModelPerformance />}
              />

              <Route
                path="/settings"
                element={<SystemSettings />}
              />

              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </Suspense>

          <footer className="main-footer">
            Safety decision-support prototype. Human review is required.
          </footer>
        </main>
      </div>
    </div>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <Workspace />
    </BrowserRouter>
  )
}
