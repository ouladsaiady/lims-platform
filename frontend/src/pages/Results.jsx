import { useEffect, useMemo, useState } from 'react'
import {
  createResult,
  createTest,
  getResultAudit,
  getTestCatalog,
  getTests,
  updateResultStatus,
} from '../services/api'

const emptyDraft = {
  result_value: '',
  unit: '',
  reference_range: '',
}

function escapeHTML(value) {
  return String(value ?? '').replace(/[&<>"']/g, (character) => ({
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    '"': '&quot;',
    "'": '&#39;',
  })[character])
}

function displayContext(contextData) {
  if (!contextData || typeof contextData !== 'object') {
    return []
  }

  return Object.entries(contextData).map(([key, value]) => ({
    label: key
      .replace(/_/g, ' ')
      .replace(/\b\w/g, (letter) => letter.toUpperCase()),
    value: typeof value === 'string' ? value : JSON.stringify(value),
  }))
}

function printRegistrationReport(group) {
  const printWindow = window.open('', '_blank')

  if (!printWindow) {
    throw new Error('Please allow pop-ups to print the report.')
  }

  const details = [
    ['Registration', group.registration_number],
    ['Farm', group.farm_name],
    ['Flock', group.flock_number],
    ['Species', group.species],
    ...displayContext(group.context_data).map(({ label, value }) => [
      label,
      value,
    ]),
  ].filter(([, value]) => value)

  const detailRows = details
    .map(
      ([label, value]) =>
        `<div class="detail"><strong>${escapeHTML(label)}</strong><span>${escapeHTML(value)}</span></div>`
    )
    .join('')

  const resultRows = group.results
    .map(
      (result) => `
        <tr>
          <td>${escapeHTML(result.sample_number)}</td>
          <td>${escapeHTML(result.test_code)} — ${escapeHTML(result.test_name)}</td>
          <td>${escapeHTML(result.result_value)} ${escapeHTML(result.unit || '')}</td>
          <td>${escapeHTML(result.reference_range || '—')}</td>
          <td>${escapeHTML(new Date(result.created_at).toLocaleString())}</td>
        </tr>
      `
    )
    .join('')

  const title =
    group.registration_type === 'veterinary'
      ? 'Veterinary Diagnostic Report'
      : 'Laboratory Results Report'

  printWindow.document.write(`
    <!doctype html>
    <html>
      <head>
        <meta charset="utf-8">
        <title>${escapeHTML(title)} — ${escapeHTML(group.registration_number)}</title>
        <style>
          @page { margin: 18mm; }
          body { color: #172b3a; font: 12px/1.5 Arial, sans-serif; }
          header { border-bottom: 3px solid #0f766e; margin-bottom: 22px; padding-bottom: 14px; }
          h1 { color: #17365d; font-size: 23px; margin: 0 0 4px; }
          .subtitle { color: #526579; margin: 0; }
          .details { display: grid; grid-template-columns: 1fr 1fr; gap: 8px 20px; margin: 18px 0 26px; }
          .detail { border-bottom: 1px solid #dce5eb; display: flex; gap: 12px; padding: 6px 0; }
          .detail strong { min-width: 130px; }
          table { border-collapse: collapse; width: 100%; }
          th { background: #eaf3f3; color: #17365d; text-align: left; }
          th, td { border: 1px solid #cbd5e1; padding: 8px; vertical-align: top; }
          .approval { border-top: 1px solid #94a3b8; margin-top: 46px; padding-top: 8px; width: 270px; }
          footer { color: #526579; font-size: 10px; margin-top: 30px; }
        </style>
      </head>
      <body>
        <header>
          <h1>${escapeHTML(title)}</h1>
          <p class="subtitle">Final results for ${escapeHTML(group.registration_number)}</p>
        </header>
        <section class="details">${detailRows}</section>
        <table>
          <thead>
            <tr><th>Sample</th><th>Test</th><th>Result</th><th>Reference</th><th>Reported</th></tr>
          </thead>
          <tbody>${resultRows}</tbody>
        </table>
        <div class="approval">Authorized reviewer</div>
        <footer>Generated ${escapeHTML(new Date().toLocaleString())}. This report contains finalized results only.</footer>
        <script>window.addEventListener('load', () => { window.focus(); window.print(); });</script>
      </body>
    </html>
  `)
  printWindow.document.close()
}

function Results({ results, samples = [], token, userRole, onResultsChanged }) {
  const [tests, setTests] = useState([])
  const [testCatalog, setTestCatalog] = useState([])
  const [testsLoading, setTestsLoading] = useState(true)
  const [assignmentSampleId, setAssignmentSampleId] = useState('')
  const [assignmentCatalogId, setAssignmentCatalogId] = useState('')
  const [savingAssignment, setSavingAssignment] = useState(false)
  const [search, setSearch] = useState('')
  const [activeTestId, setActiveTestId] = useState(null)
  const [drafts, setDrafts] = useState({})
  const [savingTestId, setSavingTestId] = useState(null)
  const [savingResultId, setSavingResultId] = useState(null)
  const [auditResultId, setAuditResultId] = useState(null)
  const [auditLogs, setAuditLogs] = useState([])
  const [auditLoading, setAuditLoading] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')

  const canEnterResults = ['admin', 'technician'].includes(userRole)
  const canReviewResults = ['admin', 'reviewer'].includes(userRole)

  useEffect(() => {
    let cancelled = false

    async function loadTests() {
      try {
        const [data, catalogData] = await Promise.all([
          getTests(token),
          getTestCatalog(token),
        ])
        if (!cancelled) {
          setTests(data)
          setTestCatalog(catalogData)
        }
      } catch (requestError) {
        if (!cancelled) {
          setError(requestError.message || 'Unable to load assigned tests.')
        }
      } finally {
        if (!cancelled) {
          setTestsLoading(false)
        }
      }
    }

    if (token) {
      loadTests()
    }

    return () => {
      cancelled = true
    }
  }, [token])

  async function handleAssignTest(event) {
    event.preventDefault()

    if (!assignmentSampleId || !assignmentCatalogId) {
      setError('Select a sample and catalog test.')
      return
    }

    setSavingAssignment(true)
    setError('')
    setSuccess('')

    try {
      await createTest(token, {
        sample_id: Number(assignmentSampleId),
        catalog_id: Number(assignmentCatalogId),
      })
      setTests(await getTests(token))
      setAssignmentCatalogId('')
      setSuccess('Catalog test assigned to the sample.')
    } catch (requestError) {
      setError(requestError.message || 'Unable to assign this test.')
    } finally {
      setSavingAssignment(false)
    }
  }

  const resultsByTest = useMemo(() => {
    const grouped = new Map()
    results.forEach((result) => {
      const current = grouped.get(result.test_id) || []
      current.push(result)
      grouped.set(result.test_id, current)
    })
    return grouped
  }, [results])

  const pendingTests = tests.filter(
    (test) => !(resultsByTest.get(test.id) || []).length
  )
  const assignedCatalogIds = new Set(
    tests
      .filter(
        (test) => String(test.sample_id) === String(assignmentSampleId)
      )
      .map((test) => test.catalog_id)
      .filter(Boolean)
  )
  const assignableCatalog = testCatalog.filter(
    (entry) => !assignedCatalogIds.has(entry.id)
  )

  const filteredResults = results.filter((result) => {
    const searchTerm = search.trim().toLowerCase()

    return [
      result.patient_name,
      result.order_number,
      result.registration_number,
      result.farm_name,
      result.flock_number,
      result.species,
      result.sample_number,
      result.test_name,
      result.test_code,
      result.result_value,
      result.status,
    ].some((value) =>
      String(value ?? '').toLowerCase().includes(searchTerm)
    )
  })

  const reportGroups = useMemo(() => {
    const groups = new Map()

    results.forEach((result) => {
      if (!result.registration_id) {
        return
      }

      const key = String(result.registration_id)
      const group = groups.get(key) || {
        registration_id: result.registration_id,
        registration_number: result.registration_number,
        registration_type: result.registration_type,
        farm_name: result.farm_name,
        flock_number: result.flock_number,
        species: result.species,
        context_data: result.context_data,
        results: [],
      }
      group.results.push(result)
      groups.set(key, group)
    })

    return [...groups.values()].map((group) => {
      const assignedTests = tests.filter(
        (test) => Number(test.registration_id) === Number(group.registration_id)
      )
      const hasFinalResultForEveryTest =
        assignedTests.length > 0 &&
        assignedTests.every((test) =>
          group.results.some(
            (result) =>
              result.test_id === test.id && result.status === 'FINAL'
          )
        )

      return {
        ...group,
        ready: hasFinalResultForEveryTest,
        finalResults: group.results.filter(
          (result) => result.status === 'FINAL'
        ),
      }
    })
  }, [results, tests])

  function updateDraft(testId, field, value) {
    setDrafts((previous) => ({
      ...previous,
      [testId]: {
        ...emptyDraft,
        ...previous[testId],
        [field]: value,
      },
    }))
  }

  async function handleCreateResult(event, test) {
    event.preventDefault()
    const draft = drafts[test.id] || emptyDraft

    if (!draft.result_value.trim()) {
      setError('Enter a qualitative or quantitative result.')
      return
    }

    setSavingTestId(test.id)
    setError('')
    setSuccess('')

    try {
      await createResult(token, {
        test_id: test.id,
        result_value: draft.result_value.trim(),
        unit: draft.unit.trim() || null,
        reference_range: draft.reference_range.trim() || null,
      })

      setActiveTestId(null)
      setDrafts((previous) => ({
        ...previous,
        [test.id]: emptyDraft,
      }))
      setSuccess(`Result saved as preliminary for ${test.test_name}.`)

      try {
        await onResultsChanged()
      } catch {
        setError('Result saved, but the result list could not be refreshed.')
      }
    } catch (requestError) {
      setError(requestError.message || 'Unable to save the result.')
    } finally {
      setSavingTestId(null)
    }
  }

  async function handleFinalize(result) {
    setSavingResultId(result.id)
    setError('')
    setSuccess('')

    try {
      await updateResultStatus(token, result.id, 'FINAL')
      setSuccess(`Result for ${result.test_name} was finalized.`)

      try {
        await onResultsChanged()
      } catch {
        setError('Result finalized, but the result list could not be refreshed.')
      }
    } catch (requestError) {
      setError(requestError.message || 'Unable to finalize this result.')
    } finally {
      setSavingResultId(null)
    }
  }

  async function toggleAudit(resultId) {
    if (auditResultId === resultId) {
      setAuditResultId(null)
      setAuditLogs([])
      return
    }

    setAuditResultId(resultId)
    setAuditLoading(true)
    setError('')

    try {
      const data = await getResultAudit(token, resultId)
      setAuditLogs(data.audit_logs)
    } catch (requestError) {
      setAuditResultId(null)
      setError(requestError.message || 'Unable to load result history.')
    } finally {
      setAuditLoading(false)
    }
  }

  function handlePrintReport(group) {
    setError('')
    try {
      printRegistrationReport(group)
    } catch (requestError) {
      setError(requestError.message || 'Unable to open the report.')
    }
  }

  return (
    <div className="results-workspace">
      <header className="results-hero">
        <div>
          <p className="results-eyebrow">Laboratory workflow</p>
          <h2>Results, review &amp; reports</h2>
          <p>
            Record findings, route preliminary results for review, and print
            finalized registration reports.
          </p>
        </div>
      </header>

      {error && <p className="results-message results-error" role="alert">{error}</p>}
      {success && <p className="results-message results-success" role="status">{success}</p>}

      {canEnterResults && (
        <section className="results-panel" aria-labelledby="assign-test-title">
          <div className="results-section-heading">
            <div>
              <p className="results-eyebrow">Investigation</p>
              <h3 id="assign-test-title">Assign a catalog test</h3>
            </div>
          </div>
          {samples.length === 0 ? (
            <p className="results-empty">Register or create a sample before assigning tests.</p>
          ) : testCatalog.length === 0 ? (
            <p className="results-empty">
              No active tests are configured in this laboratory catalog.
            </p>
          ) : (
            <form className="results-assignment-form" onSubmit={handleAssignTest}>
              <label>
                Sample
                <select
                  required
                  value={assignmentSampleId}
                  onChange={(event) => {
                    setAssignmentSampleId(event.target.value)
                    setAssignmentCatalogId('')
                  }}
                >
                  <option value="">Select a sample</option>
                  {samples.map((sample) => (
                    <option key={sample.id} value={sample.id}>
                      {sample.sample_number} · {sample.sample_type}
                      {sample.registration_number
                        ? ` · ${sample.registration_number}`
                        : sample.order_number
                          ? ` · ${sample.order_number}`
                          : ''}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Catalog test
                <select
                  required
                  disabled={!assignmentSampleId || assignableCatalog.length === 0}
                  value={assignmentCatalogId}
                  onChange={(event) => setAssignmentCatalogId(event.target.value)}
                >
                  <option value="">Select a test</option>
                  {assignableCatalog.map((entry) => (
                    <option key={entry.id} value={entry.id}>
                      {entry.test_code} — {entry.test_name}
                      {entry.category ? ` · ${entry.category}` : ''}
                    </option>
                  ))}
                </select>
              </label>
              <button
                type="submit"
                className="results-primary-button"
                disabled={
                  savingAssignment ||
                  !assignmentSampleId ||
                  !assignmentCatalogId
                }
              >
                {savingAssignment ? 'Assigning…' : 'Assign test'}
              </button>
            </form>
          )}
        </section>
      )}

      {canEnterResults && (
        <section className="results-panel" aria-labelledby="pending-tests-title">
          <div className="results-section-heading">
            <div>
              <p className="results-eyebrow">Testing</p>
              <h3 id="pending-tests-title">Tests awaiting results</h3>
            </div>
            <span className="results-count">
              {testsLoading ? 'Loading…' : pendingTests.length}
            </span>
          </div>

          {testsLoading ? (
            <p className="results-empty">Loading assigned tests…</p>
          ) : pendingTests.length === 0 ? (
            <p className="results-empty">Every assigned test has a result.</p>
          ) : (
            <div className="results-test-list">
              {pendingTests.map((test) => (
                <article className="results-test-card" key={test.id}>
                  <div className="results-test-overview">
                    <div>
                      <strong>{test.test_name}</strong>
                      <p>
                        {test.test_code} · Sample {test.sample_number}
                        {test.registration_number
                          ? ` · Registration ${test.registration_number}`
                          : test.order_number
                            ? ` · Order ${test.order_number}`
                            : ''}
                      </p>
                    </div>
                    <button
                      type="button"
                      className="results-secondary-button"
                      onClick={() => {
                        setActiveTestId(
                          activeTestId === test.id ? null : test.id
                        )
                        setError('')
                      }}
                    >
                      {activeTestId === test.id ? 'Cancel' : 'Enter result'}
                    </button>
                  </div>

                  {activeTestId === test.id && (
                    <form
                      className="results-entry-form"
                      onSubmit={(event) => handleCreateResult(event, test)}
                    >
                      <label>
                        {test.catalog?.result_type === 'qualitative'
                          ? 'Qualitative result'
                          : 'Result value'}
                        {test.catalog?.result_type === 'qualitative' ? (
                          <select
                            required
                            value={(drafts[test.id] || emptyDraft).result_value}
                            onChange={(event) =>
                              updateDraft(
                                test.id,
                                'result_value',
                                event.target.value
                              )
                            }
                          >
                            <option value="">Select a result</option>
                            {(test.catalog.qualitative_values || []).map(
                              (value) => (
                                <option key={value} value={value}>
                                  {value}
                                </option>
                              )
                            )}
                          </select>
                        ) : (
                          <input
                            type={
                              test.catalog?.result_type === 'quantitative'
                                ? 'number'
                                : 'text'
                            }
                            step={
                              test.catalog?.result_type === 'quantitative'
                                ? 'any'
                                : undefined
                            }
                            inputMode="decimal"
                            maxLength={100}
                            required
                            value={(drafts[test.id] || emptyDraft).result_value}
                            onChange={(event) =>
                              updateDraft(
                                test.id,
                                'result_value',
                                event.target.value
                              )
                            }
                            placeholder={
                              test.catalog?.result_type === 'quantitative'
                                ? 'Enter a numeric result'
                                : 'Enter a result'
                            }
                          />
                        )}
                      </label>
                      {test.catalog ? (
                        <p className="results-catalog-guidance">
                          {test.catalog.unit
                            ? `Unit: ${test.catalog.unit}`
                            : 'No unit configured'}
                          {test.catalog.reference_min !== null ||
                          test.catalog.reference_max !== null
                            ? ` · Reference: ${test.catalog.reference_min ?? '—'} to ${test.catalog.reference_max ?? '—'}`
                            : ''}
                        </p>
                      ) : (
                        <>
                          <label>
                            Unit
                            <input
                              type="text"
                              maxLength={50}
                              value={(drafts[test.id] || emptyDraft).unit}
                              onChange={(event) =>
                                updateDraft(test.id, 'unit', event.target.value)
                              }
                              placeholder="Optional"
                            />
                          </label>
                          <label>
                            Reference range
                            <input
                              type="text"
                              maxLength={100}
                              value={
                                (drafts[test.id] || emptyDraft).reference_range
                              }
                              onChange={(event) =>
                                updateDraft(
                                  test.id,
                                  'reference_range',
                                  event.target.value
                                )
                              }
                              placeholder="Optional"
                            />
                          </label>
                        </>
                      )}
                      <button
                        type="submit"
                        className="results-primary-button"
                        disabled={savingTestId === test.id}
                      >
                        {savingTestId === test.id
                          ? 'Saving…'
                          : 'Save preliminary result'}
                      </button>
                    </form>
                  )}
                </article>
              ))}
            </div>
          )}
        </section>
      )}

      {reportGroups.length > 0 && (
        <section className="results-panel" aria-labelledby="reports-title">
          <div className="results-section-heading">
            <div>
              <p className="results-eyebrow">Reporting</p>
              <h3 id="reports-title">Registration reports</h3>
            </div>
          </div>
          <div className="results-report-list">
            {reportGroups.map((group) => (
              <article
                className="results-report-card"
                key={group.registration_id}
              >
                <div>
                  <strong>{group.registration_number}</strong>
                  <p>
                    {[group.farm_name, group.flock_number, group.species]
                      .filter(Boolean)
                      .join(' · ') || 'Registration-based samples'}
                  </p>
                  <span className={group.ready ? 'results-ready' : 'results-not-ready'}>
                    {group.ready
                      ? 'All assigned tests have final results'
                      : 'Final results are required for every assigned test'}
                  </span>
                </div>
                <button
                  type="button"
                  className="results-primary-button"
                  disabled={!group.ready || testsLoading}
                  onClick={() => handlePrintReport(group)}
                >
                  Print report
                </button>
              </article>
            ))}
          </div>
        </section>
      )}

      <section className="results-panel" aria-labelledby="results-list-title">
        <div className="results-section-heading results-list-heading">
          <div>
            <p className="results-eyebrow">Results record</p>
            <h3 id="results-list-title">Laboratory results</h3>
          </div>
          <input
            type="search"
            placeholder="Search sample, registration, test, or result…"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            aria-label="Search laboratory results"
          />
        </div>

        <div className="table-container">
          <table className="patient-table results-table">
            <thead>
              <tr>
                <th>Sample / Registration</th>
                <th>Farm / Flock</th>
                <th>Test</th>
                <th>Result</th>
                <th>Reference</th>
                <th>Status</th>
                <th>Recorded</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {filteredResults.map((result) => (
                <FragmentRow
                  key={result.id}
                  result={result}
                  canReviewResults={canReviewResults}
                  savingResultId={savingResultId}
                  onFinalize={handleFinalize}
                  auditResultId={auditResultId}
                  auditLogs={auditLogs}
                  auditLoading={auditLoading}
                  onToggleAudit={toggleAudit}
                />
              ))}
            </tbody>
          </table>
        </div>

        {filteredResults.length === 0 && (
          <p className="results-empty">No matching results found.</p>
        )}
      </section>
    </div>
  )
}

function FragmentRow({
  result,
  canReviewResults,
  savingResultId,
  onFinalize,
  auditResultId,
  auditLogs,
  auditLoading,
  onToggleAudit,
}) {
  const isAuditOpen = auditResultId === result.id

  return (
    <>
      <tr>
        <td>
          <strong>{result.sample_number}</strong>
          <span className="results-subtext">
            {result.registration_number || result.order_number || result.patient_name || '—'}
          </span>
        </td>
        <td>
          {result.farm_name || '—'}
          <span className="results-subtext">
            {[result.flock_number, result.species].filter(Boolean).join(' · ') || '—'}
          </span>
        </td>
        <td>
          <strong>{result.test_name}</strong>
          <span className="results-subtext">{result.test_code}</span>
        </td>
        <td>{result.result_value} {result.unit || ''}</td>
        <td>{result.reference_range || '—'}</td>
        <td>
          <span className={`status-badge status-${String(result.status).toLowerCase()}`}>
            {result.status}
          </span>
        </td>
        <td>{result.created_at ? new Date(result.created_at).toLocaleString() : '—'}</td>
        <td>
          <div className="results-row-actions">
            {canReviewResults && result.status === 'PRELIMINARY' && (
              <button
                type="button"
                className="results-primary-button"
                disabled={savingResultId === result.id}
                onClick={() => onFinalize(result)}
              >
                {savingResultId === result.id ? 'Reviewing…' : 'Approve'}
              </button>
            )}
            <button
              type="button"
              className="results-secondary-button"
              onClick={() => onToggleAudit(result.id)}
            >
              {isAuditOpen ? 'Hide history' : 'History'}
            </button>
          </div>
        </td>
      </tr>
      {isAuditOpen && (
        <tr className="results-audit-row">
          <td colSpan="8">
            {auditLoading ? (
              <p>Loading result history…</p>
            ) : auditLogs.length === 0 ? (
              <p>No history entries are available.</p>
            ) : (
              <ol className="results-audit-list">
                {auditLogs.map((log) => (
                  <li key={log.id}>
                    <strong>{log.action.replace(/_/g, ' ')}</strong>
                    <span>{log.actor_username || 'Unknown'} · {new Date(log.created_at).toLocaleString()}</span>
                    {log.new_values?.status && (
                      <span>
                        {log.old_values?.status || 'Created'} → {log.new_values.status}
                      </span>
                    )}
                  </li>
                ))}
              </ol>
            )}
          </td>
        </tr>
      )}
    </>
  )
}

export default Results
