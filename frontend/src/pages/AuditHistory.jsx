import { useEffect, useState } from 'react'
import { getAuditLogs, getLabEmployees } from '../services/api'

const pageSize = 25

const actionLabels = {
  CREATE: 'Created',
  UPDATE: 'Updated',
  DELETE: 'Deleted',
  UPDATE_STATUS: 'Status changed',
  STATUS_CHANGE: 'Status changed',
}

function formatAction(action) {
  return actionLabels[action] || action.replace(/_/g, ' ')
}

function formatTimestamp(value) {
  if (!value) return 'Time unavailable'

  const timestamp = new Date(value)

  if (Number.isNaN(timestamp.getTime())) return value

  return new Intl.DateTimeFormat(undefined, {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(timestamp)
}

function AuditHistory({ token }) {
  const [logs, setLogs] = useState([])
  const [page, setPage] = useState(1)
  const [actionFilter, setActionFilter] = useState('')
  const [employeeFilter, setEmployeeFilter] = useState('')
  const [employees, setEmployees] = useState([])
  const [employeeLoading, setEmployeeLoading] = useState(true)
  const [employeeError, setEmployeeError] = useState('')
  const [pagination, setPagination] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [selectedLog, setSelectedLog] = useState(null)

  useEffect(() => {
    let cancelled = false

    async function loadEmployees() {
      try {
        const data = await getLabEmployees(token)

        if (!cancelled) {
          setEmployees(data)
        }
      } catch (requestError) {
        if (!cancelled) {
          setEmployeeError(requestError.message)
          setEmployees([])
        }
      } finally {
        if (!cancelled) {
          setEmployeeLoading(false)
        }
      }
    }

    if (token) {
      loadEmployees()
    }

    return () => {
      cancelled = true
    }
  }, [token])

  useEffect(() => {
    let cancelled = false

    async function loadAuditHistory() {
      try {
        const data = await getAuditLogs(
          token,
          page,
          pageSize,
          actionFilter,
          employeeFilter
        )

        if (cancelled) return

        setLogs(data.audit_logs)
        setPagination(data.pagination)
        setError('')
      } catch (requestError) {
        if (cancelled) return

        setError(requestError.message)
        setLogs([])
        setPagination(null)
        setSelectedLog(null)
      } finally {
        if (!cancelled) {
          setLoading(false)
        }
      }
    }

    if (token) {
      loadAuditHistory()
    }

    return () => {
      cancelled = true
    }
  }, [token, page, actionFilter, employeeFilter])

  function applyFilters(nextAction, nextEmployee) {
    setActionFilter(nextAction)
    setEmployeeFilter(nextEmployee)
    setPage(1)
    setLoading(true)
    setError('')
    setLogs([])
    setPagination(null)
    setSelectedLog(null)
  }

  function changePage(nextPage) {
    setPage(nextPage)
    setLoading(true)
    setError('')
    setLogs([])
    setSelectedLog(null)
  }

  const totalMatching = pagination?.total
  const pageRecordTypeCount = new Set(
    logs.map((log) => log.entity_type).filter(Boolean)
  ).size
  const pageStart = logs.length === 0 ? 0 : (page - 1) * pageSize + 1
  const pageEnd =
    logs.length === 0
      ? 0
      : Math.min(pageStart + logs.length - 1, totalMatching ?? page * pageSize)

  return (
    <div className="audit-history-page">
      <header className="audit-hero">
        <div>
          <p className="audit-eyebrow">Laboratory governance</p>
          <h2>Audit history</h2>
          <p className="audit-intro">
            Review recorded activity for your laboratory and inspect the
            values captured with each event.
          </p>
        </div>
        <div className="audit-hero-mark" aria-hidden="true">
          AH
        </div>
      </header>

      <section className="audit-summary-grid" aria-label="Audit summaries">
        <article className="audit-summary-card audit-summary-card-primary">
          <span className="audit-summary-label">Matching events</span>
          <strong>{totalMatching ?? '—'}</strong>
          <span className="audit-summary-note">Across all filtered pages</span>
        </article>
        <article className="audit-summary-card">
          <span className="audit-summary-label">Events on this page</span>
          <strong>{loading || error ? '—' : logs.length}</strong>
          <span className="audit-summary-note">
            {loading
              ? `Loading page ${page}`
              : error
                ? 'Unavailable'
                : pagination
                  ? `Showing ${pageStart}–${pageEnd}`
                  : 'Current page only'}
          </span>
        </article>
        <article className="audit-summary-card">
          <span className="audit-summary-label">Record types on this page</span>
          <strong>{loading || error ? '—' : pageRecordTypeCount}</strong>
          <span className="audit-summary-note">
            Distinct entity types represented
          </span>
        </article>
      </section>

      <section className="audit-filter-panel" aria-label="Audit filters">
        <div className="audit-filter-heading">
          <div>
            <h3>Filter activity</h3>
            <p>Narrow the audit history by action or employee.</p>
          </div>
          {(actionFilter || employeeFilter) && (
            <button
              className="audit-clear-button"
              type="button"
              onClick={() => applyFilters('', '')}
            >
              Clear filters
            </button>
          )}
        </div>

        <div className="audit-filter-controls">
          <label className="audit-filter-field" htmlFor="audit-action-filter">
            <span>Action</span>
            <select
              id="audit-action-filter"
              value={actionFilter}
              onChange={(event) =>
                applyFilters(event.target.value, employeeFilter)
              }
            >
              <option value="">All actions</option>
              <option value="CREATE">Created</option>
              <option value="UPDATE">Updated</option>
              <option value="DELETE">Deleted</option>
              <option value="UPDATE_STATUS">Status changed</option>
              <option value="STATUS_CHANGE">Result status changed</option>
            </select>
          </label>

          <label className="audit-filter-field" htmlFor="audit-employee-filter">
            <span>Employee</span>
            <select
              id="audit-employee-filter"
              value={employeeFilter}
              onChange={(event) =>
                applyFilters(actionFilter, event.target.value)
              }
              disabled={employeeLoading || Boolean(employeeError)}
            >
              <option value="">All employees</option>
              {employees.map((employee) => (
                <option key={employee.id} value={employee.username}>
                  {employee.username}
                </option>
              ))}
            </select>
          </label>
          {employeeLoading && (
            <span className="audit-filter-status" role="status">
              Loading employees…
            </span>
          )}
          {employeeError && (
            <span className="audit-filter-error" role="alert">
              Employee list unavailable: {employeeError}
            </span>
          )}
        </div>
      </section>

      {error && (
        <p className="audit-error-message" role="alert">
          {error}
        </p>
      )}

      <div className="audit-results-layout">
        <section className="audit-table-panel" aria-label="Audit events">
          <div className="audit-table-heading">
            <div>
              <h3>Recorded events</h3>
              <p>
                {loading
                  ? 'Loading the selected audit events…'
                  : pagination
                    ? `${pagination.total} matching events`
                    : 'Audit events'}
              </p>
            </div>
            {loading && (
              <span className="audit-loading-indicator" role="status">
                Loading
              </span>
            )}
          </div>

          {!loading && !error && logs.length === 0 && (
            <div className="audit-empty-state">
              <span className="audit-empty-icon" aria-hidden="true">✓</span>
              <h4>No matching events</h4>
              <p>
                {actionFilter || employeeFilter
                  ? 'Try changing or clearing the selected filters.'
                  : 'No audit activity has been recorded yet.'}
              </p>
            </div>
          )}

          {(loading || logs.length > 0) && (
            <div className="audit-table-scroll">
              <table className="audit-table">
                <thead>
                  <tr>
                    <th scope="col">Event</th>
                    <th scope="col">Employee</th>
                    <th scope="col">Action</th>
                    <th scope="col">Record</th>
                    <th scope="col">Date and time</th>
                    <th scope="col">
                      <span className="visually-hidden">Details</span>
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {loading && logs.length === 0 ? (
                    <tr>
                      <td className="audit-table-loading" colSpan="6">
                        Loading audit events…
                      </td>
                    </tr>
                  ) : (
                    logs.map((log) => (
                      <tr
                        key={log.id}
                        className={
                          selectedLog?.id === log.id
                            ? 'audit-row-selected'
                            : ''
                        }
                      >
                        <td className="audit-event-id">#{log.id}</td>
                        <td className="audit-employee">
                          {log.actor_username || 'Unknown'}
                        </td>
                        <td>
                          <span
                            className={`audit-action-badge audit-action-${String(
                              log.action
                            ).toLowerCase().replace(/_/g, '-')}`}
                          >
                            {formatAction(log.action)}
                          </span>
                        </td>
                        <td>
                          <span className="audit-record-type">
                            {log.entity_type}
                          </span>
                          <span className="audit-record-id">
                            ID {log.entity_id}
                          </span>
                        </td>
                        <td>
                          <time dateTime={log.created_at || undefined}>
                            {formatTimestamp(log.created_at)}
                          </time>
                        </td>
                        <td>
                          <button
                            className="audit-details-button"
                            type="button"
                            aria-pressed={selectedLog?.id === log.id}
                            onClick={() => setSelectedLog(log)}
                          >
                            {selectedLog?.id === log.id
                              ? 'Viewing'
                              : 'Details'}
                          </button>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          )}

          {pagination && (
            <nav className="audit-pagination" aria-label="Audit history pages">
              <span>
                Page {page} of {pagination.pages || 1}
              </span>
              <div className="audit-pagination-controls">
                <button
                  type="button"
                  disabled={page <= 1 || loading}
                  onClick={() => changePage(Math.max(1, page - 1))}
                >
                  Previous
                </button>
                <button
                  type="button"
                  disabled={page >= pagination.pages || loading}
                  onClick={() => changePage(page + 1)}
                >
                  Next
                </button>
              </div>
            </nav>
          )}
        </section>

        <aside className="audit-details-panel" aria-labelledby="audit-details-title">
          <div className="audit-details-heading">
            <div>
              <p className="audit-eyebrow">Event inspection</p>
              <h3 id="audit-details-title">Event details</h3>
            </div>
            {selectedLog && (
              <button
                className="audit-close-details"
                type="button"
                onClick={() => setSelectedLog(null)}
                aria-label="Clear selected event"
              >
                ×
              </button>
            )}
          </div>

          {selectedLog ? (
            <div className="audit-details-content">
              <span
                className={`audit-action-badge audit-action-${String(
                  selectedLog.action
                ).toLowerCase().replace(/_/g, '-')}`}
              >
                {formatAction(selectedLog.action)}
              </span>
              <dl className="audit-detail-metadata">
                <div>
                  <dt>Employee</dt>
                  <dd>{selectedLog.actor_username || 'Unknown'}</dd>
                </div>
                <div>
                  <dt>Record</dt>
                  <dd>
                    {selectedLog.entity_type} · ID {selectedLog.entity_id}
                  </dd>
                </div>
                <div>
                  <dt>Recorded</dt>
                  <dd>{formatTimestamp(selectedLog.created_at)}</dd>
                </div>
              </dl>

              <ValueBlock title="Previous values" value={selectedLog.old_values} />
              <ValueBlock title="New values" value={selectedLog.new_values} />
            </div>
          ) : (
            <div className="audit-details-empty">
              <span aria-hidden="true">↖</span>
              <p>Select an event to inspect its recorded values.</p>
            </div>
          )}
        </aside>
      </div>
    </div>
  )
}

function ValueBlock({ title, value }) {
  const hasValue =
    value !== null &&
    value !== undefined &&
    (typeof value !== 'object' || Object.keys(value).length > 0)

  return (
    <section className="audit-value-block">
      <h4>{title}</h4>
      {hasValue ? (
        <pre>{JSON.stringify(value, null, 2)}</pre>
      ) : (
        <p className="audit-no-values">No values recorded</p>
      )}
    </section>
  )
}

export default AuditHistory
