
import { useEffect, useState } from 'react'
import {
  RefreshCw,
  ShieldCheck,
  TriangleAlert,
  X,
  ChevronLeft,
  ChevronRight,
} from 'lucide-react'
import { api } from '../api'
import './IncidentManagement.css'

type ReviewStatus = 'pending' | 'confirmed' | 'dismissed'

type Incident = {
  incident_id: string
  session_id: string
  track_id: number
  track_generation: number
  category: 'helmet' | 'vest'
  time_basis: string
  first_missing_at: number
  confirmed_at: number
  status: 'active' | 'closed'
  closed_at: number | null
  closure_reason: 'recovered' | 'track_lost' | 'session_ended' | null
  recovered: boolean
  confirmation_duration_seconds: number
  active_duration_seconds: number | null
  notification_suppressed: boolean
  review_status: ReviewStatus
  review_notes: string | null
  reviewed_at_utc: string | null
  recorded_at_utc: string
  updated_at_utc: string
}

type Evidence = {
  evidence_id: string
  evidence_type: string
  content_type: string
  observation_at: number | null
  size_bytes: number | null
  sha256: string | null
  created_at_utc: string
}

type IncidentDetail = {
  incident: Incident
  evidence: Evidence[]
}

type IncidentPage = {
  total: number
  limit: number
  offset: number
  items: Incident[]
}

type Filters = {
  category: string
  status: string
  review_status: string
  closure_reason: string
  session_id: string
}

const initialFilters: Filters = {
  category: '',
  status: '',
  review_status: '',
  closure_reason: '',
  session_id: '',
}

const PAGE_SIZE = 10

const filterFields = [
  {
    key: 'category',
    label: 'PPE category',
    options: [
      ['helmet', 'Helmet'],
      ['vest', 'Safety vest'],
    ],
  },
  {
    key: 'status',
    label: 'AI lifecycle',
    options: [
      ['active', 'Active'],
      ['closed', 'Closed'],
    ],
  },
  {
    key: 'review_status',
    label: 'Human review',
    options: [
      ['pending', 'Pending'],
      ['confirmed', 'Confirmed'],
      ['dismissed', 'Dismissed'],
    ],
  },
  {
    key: 'closure_reason',
    label: 'Closure reason',
    options: [
      ['recovered', 'Recovered'],
      ['track_lost', 'Track lost'],
      ['session_ended', 'Session ended'],
    ],
  },
] as const

function readable(value: string | null | undefined) {
  if (!value) return '—'

  return value
    .replaceAll('_', ' ')
    .replace(/^./, character => character.toUpperCase())
}

function seconds(value: number | null | undefined) {
  return value == null ? '—' : `${value.toFixed(3)} s`
}

function Tag({ value }: { value: string }) {
  return (
    <span className={`incident-tag incident-tag-${value}`}>
      {readable(value)}
    </span>
  )
}

function DetailPanel({
  incidentId,
  close,
  onSaved,
}: {
  incidentId: string
  close: () => void
  onSaved: () => void
}) {
  const [detail, setDetail] = useState<IncidentDetail | null>(null)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [saving, setSaving] = useState(false)
  const [reviewStatus, setReviewStatus] =
    useState<ReviewStatus>('pending')
  const [reviewNotes, setReviewNotes] = useState('')

  useEffect(() => {
    const controller = new AbortController()

    void api
      .get<IncidentDetail>(
        `/incidents/${encodeURIComponent(incidentId)}`,
        { signal: controller.signal },
      )
      .then(response => {
        if (controller.signal.aborted) return

        setDetail(response.data)
        setReviewStatus(response.data.incident.review_status)
        setReviewNotes(response.data.incident.review_notes ?? '')
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setError('Unable to retrieve incident details.')
        }
      })

    return () => controller.abort()
  }, [incidentId])

  async function saveReview() {
    if (!detail || saving) return

    setSaving(true)
    setError('')
    setMessage('')

    try {
      const response = await api.patch<Incident>(
        `/incidents/${encodeURIComponent(incidentId)}/review`,
        {
          review_status: reviewStatus,
          review_notes: reviewNotes.trim() || null,
        },
      )

      setDetail(previous =>
        previous
          ? { ...previous, incident: response.data }
          : previous,
      )

      setReviewStatus(response.data.review_status)
      setReviewNotes(response.data.review_notes ?? '')

      setMessage('Human review saved successfully.')
      onSaved()
    } catch {
      setError('Review could not be saved. Please try again.')
    } finally {
      setSaving(false)
    }
  }

  const incident = detail?.incident

  return (
    <section className="panel incident-detail">
      <div className="incident-section-header">
        <div className="section-heading">
          <h2>Incident Details</h2>
          <p>AI evidence, lifecycle and independent human review.</p>
        </div>

        <button
          className="secondary-button"
          type="button"
          disabled={saving}
          onClick={close}
        >
          <X size={16} />
          Close
        </button>
      </div>

      {error && <p role="alert" className="danger-text">{error}</p>}

      {!detail && !error && (
        <p role="status" className="muted">Loading incident details...</p>
      )}

      {incident && detail && (
        <>
          <div className="incident-detail-grid">
            <div>
              <h3>Identification</h3>

              <div className="data-row">
                <span>Incident ID</span>
                <strong className="break-id">{incident.incident_id}</strong>
              </div>

              <div className="data-row">
                <span>Session ID</span>
                <strong className="break-id">{incident.session_id}</strong>
              </div>

              <div className="data-row">
                <span>Temporary track ID</span>
                <strong>{incident.track_id}</strong>
              </div>

              <div className="data-row">
                <span>Track generation</span>
                <strong>{incident.track_generation}</strong>
              </div>

              <div className="data-row">
                <span>PPE category</span>
                <strong>{readable(incident.category)}</strong>
              </div>
            </div>

            <div>
              <h3>AI Incident Lifecycle</h3>

              <div className="data-row">
                <span>Lifecycle status</span>
                <Tag value={incident.status} />
              </div>

              <div className="data-row">
                <span>Closure reason</span>
                <strong>{readable(incident.closure_reason)}</strong>
              </div>

              <div className="data-row">
                <span>Confirmed recovery</span>
                <strong>{incident.recovered ? 'Yes' : 'No'}</strong>
              </div>

              <div className="data-row">
                <span>Confirmation duration</span>
                <strong>{seconds(incident.confirmation_duration_seconds)}</strong>
              </div>

              <div className="data-row">
                <span>Active duration</span>
                <strong>{seconds(incident.active_duration_seconds)}</strong>
              </div>

              <div className="data-row">
                <span>Notification suppressed</span>
                <strong>{incident.notification_suppressed ? 'Yes' : 'No'}</strong>
              </div>
            </div>

            <div>
              <h3>Observation Timestamps</h3>

              <div className="data-row">
                <span>Time basis</span>
                <strong>{incident.time_basis}</strong>
              </div>

              <div className="data-row">
                <span>First missing evidence</span>
                <strong>{seconds(incident.first_missing_at)}</strong>
              </div>

              <div className="data-row">
                <span>AI confirmation</span>
                <strong>{seconds(incident.confirmed_at)}</strong>
              </div>

              <div className="data-row">
                <span>Closed at</span>
                <strong>{seconds(incident.closed_at)}</strong>
              </div>

              <div className="data-row">
                <span>Recorded at (UTC)</span>
                <strong>{incident.recorded_at_utc}</strong>
              </div>

              <p className="panel-note">
                Observation timestamps follow the reported session
                time basis, not necessarily wall-clock time.
              </p>
            </div>

            <div>
              <h3>Human Review</h3>

              <div className="data-row">
                <span>Saved review status</span>
                <Tag value={incident.review_status} />
              </div>

              <div className="data-row">
                <span>Reviewed at (UTC)</span>
                <strong>{incident.reviewed_at_utc ?? '—'}</strong>
              </div>

              <form
                className="review-form"
                onSubmit={event => {
                  event.preventDefault()
                  void saveReview()
                }}
              >
                <label htmlFor="review-status">Review decision</label>

                <select
                  id="review-status"
                  className="incident-control"
                  value={reviewStatus}
                  disabled={saving}
                  onChange={event =>
                    setReviewStatus(event.target.value as ReviewStatus)
                  }
                >
                  <option value="pending">Pending</option>
                  <option value="confirmed">Confirmed</option>
                  <option value="dismissed">Dismissed</option>
                </select>

                <label htmlFor="review-notes">Review notes</label>

                <textarea
                  id="review-notes"
                  className="incident-control"
                  rows={4}
                  maxLength={2000}
                  value={reviewNotes}
                  disabled={saving}
                  placeholder="Enter your safety review observations..."
                  onChange={event => setReviewNotes(event.target.value)}
                />

                <span className="muted">{reviewNotes.length}/2000 characters</span>

                <button
                  className="incident-save"
                  type="submit"
                  disabled={saving}
                >
                  {saving ? 'Saving review...' : 'Save human review'}
                </button>

                {message && (
                  <p role="status" className="success-text">{message}</p>
                )}
              </form>
            </div>
          </div>

          <div className="section-heading evidence-section">
            <h2>Evidence Metadata</h2>
            <p>Evidence records associated with this incident.</p>
          </div>

          {detail.evidence.length === 0 ? (
            <p className="panel-note">
              No evidence metadata is available for this incident.
            </p>
          ) : (
            <div className="incident-table-wrapper">
              <table className="incident-table">
                <thead>
                  <tr>
                    <th>Evidence type</th>
                    <th>Content type</th>
                    <th>Observation</th>
                    <th>Size</th>
                  </tr>
                </thead>

                <tbody>
                  {detail.evidence.map(item => (
                    <tr key={item.evidence_id}>
                      <td>{readable(item.evidence_type)}</td>
                      <td>{item.content_type}</td>
                      <td>{seconds(item.observation_at)}</td>
                      <td>
                        {item.size_bytes === null
                          ? '—'
                          : `${item.size_bytes.toLocaleString()} bytes`}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          <p className="panel-note">
            Human review does not modify the AI lifecycle or turn
            tracking loss into confirmed recovery. Track identifiers
            are temporary and are not worker identities.
          </p>
        </>
      )}
    </section>
  )
}

export default function IncidentManagement() {
  const [filters, setFilters] = useState<Filters>(initialFilters)
  const [sessionQuery, setSessionQuery] = useState('')
  const [offset, setOffset] = useState(0)
  const [page, setPage] = useState<IncidentPage | null>(null)
  const [error, setError] = useState('')
  const [refreshKey, setRefreshKey] = useState(0)
  const [selectedId, setSelectedId] = useState<string | null>(null)

  useEffect(() => {
    const controller = new AbortController()

    const activeFilters = Object.fromEntries(
      Object.entries(filters).filter(([, value]) => value !== ''),
    )

    void api.get<IncidentPage>('/incidents', {
      params: {
        ...activeFilters,
        limit: PAGE_SIZE,
        offset,
      },
      signal: controller.signal,
    })
      .then(response => {
        if (!controller.signal.aborted) {
          setPage(response.data)
        }
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setError('Unable to retrieve incident records from the backend.')
        }
      })

    return () => controller.abort()
  }, [filters, offset, refreshKey])

  function updateFilter(key: keyof Filters, value: string) {
    setPage(null)
    setError('')
    setOffset(0)
    setFilters(previous => ({ ...previous, [key]: value }))
  }

  function refresh() {
    setPage(null)
    setError('')
    setOffset(0)
    setRefreshKey(previous => previous + 1)
  }

  function clearFilters() {
    setSessionQuery('')
    setFilters({ ...initialFilters })
    setOffset(0)
    setPage(null)
    setError('')
  }

  function changePage(nextOffset: number) {
    setPage(null)
    setError('')
    setOffset(nextOffset)
  }

  const hasFilters = Object.values(filters).some(Boolean)

  return (
    <div className="page">
      <div className="page-heading">
        <div>
          <h1>Incident Management</h1>
          <p>Investigate AI-generated potential incidents and review safety evidence.</p>
        </div>

        <button
          className="secondary-button"
          type="button"
          onClick={refresh}
        >
          <RefreshCw size={16} />
          Refresh records
        </button>
      </div>

      <section className="panel">
        <div className="section-heading">
          <h2>Incident Filters</h2>
          <p>Filter database records using supported API parameters.</p>
        </div>

        <div className="incident-filters">
          {filterFields.map(field => (
            <div className="filter-field" key={field.key}>
              <label htmlFor={`filter-${field.key}`}>{field.label}</label>

              <select
                id={`filter-${field.key}`}
                className="incident-control"
                value={filters[field.key]}
                onChange={event =>
                  updateFilter(field.key, event.target.value)
                }
              >
                <option value="">All</option>

                {field.options.map(([value, label]) => (
                  <option key={value} value={value}>{label}</option>
                ))}
              </select>
            </div>
          ))}
        </div>

        <form
          className="incident-search"
          onSubmit={event => {
            event.preventDefault()
            updateFilter('session_id', sessionQuery.trim())
          }}
        >
          <div className="filter-field">
            <label htmlFor="session-search">Session ID</label>

            <input
              id="session-search"
              type="text"
              className="incident-control"
              value={sessionQuery}
              placeholder="Enter exact session ID"
              onChange={event => setSessionQuery(event.target.value)}
            />
          </div>

          <button className="secondary-button" type="submit">
            Apply search
          </button>

          <button
            className="secondary-button"
            type="button"
            onClick={clearFilters}
          >
            Clear filters
          </button>
        </form>
      </section>

      <section className="panel">
        <div className="section-heading">
          <h2>Incident Records</h2>
          <p>
            {page
              ? `${page.total.toLocaleString()} matching records`
              : 'Persistent monitoring incidents'}
          </p>
        </div>

        {error && (
          <div className="error-panel panel" role="alert">
            <TriangleAlert size={22} />
            {error}
          </div>
        )}

        {!page && !error && (
          <p role="status" className="muted">Loading incident records...</p>
        )}

        {page && page.items.length === 0 && (
          <div className="incident-empty">
            <div className="incident-empty-icon">
              <ShieldCheck size={36} />
            </div>

            <h3>{hasFilters ? 'No matching incidents' : 'No recorded incidents'}</h3>

            <p>
              {hasFilters
                ? 'Try changing or clearing the filters.'
                : 'No potential temporal incidents have been recorded in the database.'}
            </p>

            <small>
              The absence of recorded incidents does not establish full PPE compliance.
            </small>
          </div>
        )}

        {page && page.items.length > 0 && (
          <div className="incident-table-wrapper">
            <table className="incident-table">
              <thead>
                <tr>
                  <th>Incident ID</th>
                  <th>Category</th>
                  <th>Track</th>
                  <th>AI lifecycle</th>
                  <th>Human review</th>
                  <th>Closure reason</th>
                  <th>Action</th>
                </tr>
              </thead>

              <tbody>
                {page.items.map(incident => (
                  <tr key={incident.incident_id}>
                    <td title={incident.incident_id}>
                      <span style={{ display: 'inline-block', width: '16ch', whiteSpace: 'normal', overflowWrap: 'anywhere', fontFamily: 'ui-monospace, monospace' }}>{incident.incident_id}</span>
                    </td>

                    <td>{readable(incident.category)}</td>

                    <td>
                      #{incident.track_id} / G{incident.track_generation}
                    </td>

                    <td><Tag value={incident.status} /></td>

                    <td><Tag value={incident.review_status} /></td>

                    <td>{readable(incident.closure_reason)}</td>

                    <td>
                      <button
                        type="button"
                        className="secondary-button"
                        onClick={() => setSelectedId(incident.incident_id)}
                      >
                        View details
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {page && page.total > 0 && (
          <div className="incident-pagination">
            <span className="muted">
              Showing {page.offset + 1}–
              {Math.min(page.offset + page.items.length, page.total)}
              {' of '}{page.total}
            </span>

            <div>
              <button
                type="button"
                className="secondary-button"
                disabled={offset === 0}
                onClick={() =>
                  changePage(Math.max(0, offset - PAGE_SIZE))
                }
              >
                <ChevronLeft size={16} />
                Previous
              </button>

              <button
                type="button"
                className="secondary-button"
                disabled={offset + PAGE_SIZE >= page.total}
                onClick={() => changePage(offset + PAGE_SIZE)}
              >
                Next
                <ChevronRight size={16} />
              </button>
            </div>
          </div>
        )}
      </section>

      {selectedId && (
        <DetailPanel
          key={selectedId}
          incidentId={selectedId}
          close={() => setSelectedId(null)}
          onSaved={refresh}
        />
      )}
    </div>
  )
}
