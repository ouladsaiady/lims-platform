import { useEffect, useMemo, useState } from 'react'
import {
  createResult,
  createTest,
  createQualityControlConfiguration,
  createQualityControlRecord,
  correctResult,
  getQualityControlConfigurations,
  getQualityControlRecords,
  getOrderReport,
  getOrders,
  getRegistrationReport,
  getRegistrations,
  getResultAudit,
  getTestCatalog,
  getTests,
  submitResultForReview,
  submitLegacyFinalForReview,
  updateRegistrationInvestigation,
  updateOrderInvestigation,
  updateQualityControlConfiguration,
  updateResultStatus,
} from '../services/api'
import {
  formatWorkflowError,
  getQcRecordFreshness,
  getRequiredQcIssues,
  isReportReady,
} from './resultsWorkflow'

const emptyDraft = {
  result_value: '',
  unit: '',
  reference_range: '',
}
const initialQcClock = Date.now()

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

function printRegistrationReport(report) {
  const printWindow = window.open('', '_blank')

  if (!printWindow) {
    throw new Error('Please allow pop-ups to print the report.')
  }

  const registration = report.registration
  const order = report.order
  const investigation = registration || order
  const details = [
    ['Laboratory', report.laboratory.name],
    ['Registration', registration?.registration_number],
    ['Order', order?.order_number],
    ['Patient', order?.patient_name],
    ['Farm', report.farm_name],
    ['Flock', report.flock_number],
    ['Suspected diseases', (investigation?.suspected_diseases || []).join(', ')],
    ...displayContext(registration?.context_data).map(({ label, value }) => [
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

  const resultRows = report.samples.flatMap((sample) =>
    sample.tests.map((result) => `
        <tr>
          <td>${escapeHTML(sample.sample_number)}<br><small>${escapeHTML(sample.sample_type || '—')}</small></td>
          <td>${escapeHTML(result.test_code)} — ${escapeHTML(result.test_name)}</td>
          <td>${escapeHTML(result.method || '—')}</td>
          <td>${escapeHTML(result.result_value)} ${escapeHTML(result.unit || '')}</td>
          <td>${escapeHTML(result.reference_range || '—')}</td>
          <td>${escapeHTML(result.abnormal_flag || '—')}${result.is_critical ? ' · CRITICAL' : ''}</td>
          <td>${escapeHTML(result.interpretation || '—')}</td>
          <td>${escapeHTML(result.reviewer_name || '—')}<br><small>${escapeHTML(result.reviewed_at || '—')}</small></td>
        </tr>
      `)
  ).join('')

  const title = 'Laboratory Diagnostic Report'
  const reportNumber = registration?.registration_number || order?.order_number

  printWindow.document.write(`
    <!doctype html>
    <html>
      <head>
        <meta charset="utf-8">
        <title>${escapeHTML(title)} — ${escapeHTML(reportNumber)}</title>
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
          <p class="subtitle">Final results for ${escapeHTML(reportNumber)}</p>
        </header>
        <section class="details">${detailRows}</section>
        <table>
          <thead>
            <tr><th>Sample / type</th><th>Test</th><th>Method</th><th>Result</th><th>Reference</th><th>Flag</th><th>Interpretation</th><th>Reviewer / reviewed at</th></tr>
          </thead>
          <tbody>${resultRows}</tbody>
        </table>
        <section>
          <h2>Investigation findings</h2>
          <p>${escapeHTML(investigation?.investigation_notes || '—')}</p>
          <p><strong>Preliminary findings:</strong> ${escapeHTML(investigation?.preliminary_findings || '—')}</p>
          <p><strong>Final conclusion:</strong> ${escapeHTML(investigation?.final_conclusion || '—')}</p>
        </section>
        <footer>Generated ${escapeHTML(report.generated_at)}. Released results only.</footer>
        <script>window.addEventListener('load', () => { window.focus(); window.print(); });</script>
      </body>
    </html>
  `)
  printWindow.document.close()
}

function Results({ results, samples = [], token, userRole, onResultsChanged }) {
  const [tests, setTests] = useState([])
  const [testCatalog, setTestCatalog] = useState([])
  const [registrations, setRegistrations] = useState([])
  const [orders, setOrders] = useState([])
  const [qcConfigurations, setQcConfigurations] = useState([])
  const [qcRecords, setQcRecords] = useState([])
  const [qcClock, setQcClock] = useState(initialQcClock)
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
  const [selectedRegistrationId, setSelectedRegistrationId] = useState('')
  const [investigationForm, setInvestigationForm] = useState({
    suspected_diseases: '',
    investigation_notes: '',
    preliminary_findings: '',
    final_conclusion: '',
  })
  const [qcForm, setQcForm] = useState({
    catalog_id: '',
    method: '',
    control_type: 'POSITIVE_CONTROL',
    expected_value: '',
    tolerance: '',
    validity_hours: 24,
    is_required: true,
  })
  const [qcValidityDrafts, setQcValidityDrafts] = useState({})
  const [qcRecordForm, setQcRecordForm] = useState({
    test_id: '',
    configuration_id: '',
    observed_value: '',
  })
  const [auditLoading, setAuditLoading] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')

  const canEnterResults = ['admin', 'technician'].includes(userRole)
  const canReviewResults = ['admin', 'reviewer'].includes(userRole)
  const canEditInvestigation = ['admin', 'technician', 'reviewer'].includes(userRole)

  async function refreshAfterConflict(requestError) {
    if (requestError.status !== 409) {
      return ''
    }

    try {
      const [configurationData, recordData] = await Promise.all([
        getQualityControlConfigurations(token),
        getQualityControlRecords(token),
      ])
      setQcConfigurations(configurationData)
      setQcRecords(recordData)
      await onResultsChanged()
      return ''
    } catch (refreshError) {
      return ` Could not refresh current workflow data: ${refreshError.message || 'refresh failed'}.`
    }
  }

  useEffect(() => {
    const timer = window.setInterval(() => setQcClock(Date.now()), 60_000)
    return () => window.clearInterval(timer)
  }, [])

  useEffect(() => {
    let cancelled = false

    async function loadTests() {
      try {
        const [data, catalogData, registrationData, orderData, qcData, qcRecordData] = await Promise.all([
          getTests(token),
          getTestCatalog(token),
          getRegistrations(token),
          getOrders(token),
          getQualityControlConfigurations(token),
          getQualityControlRecords(token),
        ])
        if (!cancelled) {
          setTests(data)
          setTestCatalog(catalogData)
          setRegistrations(registrationData)
          setOrders(orderData)
          setQcConfigurations(qcData)
          setQcRecords(qcRecordData)
        }
      } catch (requestError) {
        if (!cancelled) {
          setError(requestError.message || 'Unable to load laboratory workflow data.')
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

  function selectInvestigation(registrationId) {
    setSelectedRegistrationId(registrationId)
    const [subjectType, subjectId] = String(registrationId).split(':')
    const subjectList = subjectType === 'registration' ? registrations : orders
    const subject = subjectList.find((entry) => String(entry.id) === subjectId)
    setInvestigationForm({
      suspected_diseases: (subject?.suspected_diseases || []).join('\n'),
      investigation_notes: subject?.investigation_notes || '',
      preliminary_findings: subject?.preliminary_findings || '',
      final_conclusion: subject?.final_conclusion || '',
    })
  }

  async function handleSaveInvestigation(event) {
    event.preventDefault()
    if (!selectedRegistrationId) return
    setError('')
    setSuccess('')
    try {
      const [subjectType, subjectId] = selectedRegistrationId.split(':')
      const payload = {
          suspected_diseases: investigationForm.suspected_diseases
            .split('\n')
            .map((value) => value.trim())
            .filter(Boolean),
          investigation_notes: investigationForm.investigation_notes,
          preliminary_findings: investigationForm.preliminary_findings,
          final_conclusion: investigationForm.final_conclusion,
      }
      if (subjectType === 'registration') {
        const saved = await updateRegistrationInvestigation(token, subjectId, payload)
        setRegistrations((previous) =>
          previous.map((entry) => entry.id === saved.id ? { ...entry, ...saved } : entry)
        )
      } else {
        const saved = await updateOrderInvestigation(token, subjectId, payload)
        setOrders((previous) =>
          previous.map((entry) => entry.id === saved.id ? { ...entry, ...saved } : entry)
        )
      }
      setSuccess('Investigation details saved to registration history.')
    } catch (requestError) {
      setError(requestError.message || 'Unable to save investigation details.')
    }
  }

  async function handleCreateQCConfiguration(event) {
    event.preventDefault()
    setError('')
    setSuccess('')
    try {
      await createQualityControlConfiguration(token, {
        catalog_id: qcForm.catalog_id ? Number(qcForm.catalog_id) : null,
        method: qcForm.method.trim() || null,
        control_type: qcForm.control_type,
        expected_value: qcForm.expected_value.trim(),
        tolerance: qcForm.tolerance === '' ? null : Number(qcForm.tolerance),
        validity_hours: Number(qcForm.validity_hours),
        is_required: qcForm.is_required,
      })
      setQcConfigurations(await getQualityControlConfigurations(token))
      setQcForm({
        catalog_id: '',
        method: '',
        control_type: 'POSITIVE_CONTROL',
        expected_value: '',
        tolerance: '',
        validity_hours: 24,
        is_required: true,
      })
      setSuccess('Quality control requirement saved.')
    } catch (requestError) {
      setError(requestError.message || 'Unable to save quality control configuration.')
    }
  }

  async function toggleQCConfiguration(configuration) {
    setError('')
    setSuccess('')
    try {
      await updateQualityControlConfiguration(token, configuration.id, {
        is_active: !configuration.is_active,
      })
      setQcConfigurations(await getQualityControlConfigurations(token))
      setSuccess(`QC requirement ${configuration.is_active ? 'deactivated' : 'activated'}.`)
    } catch (requestError) {
      setError(requestError.message || 'Unable to update QC requirement.')
    }
  }

  async function handleSaveQCValidity(configuration) {
    const validityHours = Number(
      qcValidityDrafts[configuration.id] ?? configuration.validity_hours
    )
    if (!Number.isInteger(validityHours) || validityHours < 1 || validityHours > 168) {
      setError('QC validity must be a whole number from 1 to 168 hours.')
      return
    }

    setError('')
    setSuccess('')
    try {
      await updateQualityControlConfiguration(token, configuration.id, {
        validity_hours: validityHours,
      })
      setQcConfigurations(await getQualityControlConfigurations(token))
      setQcRecords(await getQualityControlRecords(token))
      setQcValidityDrafts((previous) => ({
        ...previous,
        [configuration.id]: validityHours,
      }))
      setSuccess('QC validity updated. Existing passes must be repeated for the new configuration version.')
    } catch (requestError) {
      setError(formatWorkflowError(requestError, 'Unable to update QC validity.'))
    }
  }

  async function handleCreateQCRecord(event) {
    event.preventDefault()
    setError('')
    setSuccess('')
    try {
      const record = await createQualityControlRecord(token, {
        test_id: Number(qcRecordForm.test_id),
        configuration_id: Number(qcRecordForm.configuration_id),
        observed_value: qcRecordForm.observed_value.trim(),
      })
      setQcRecords((previous) => [record, ...previous])
      setSuccess(`QC ${record.status.toLowerCase()} for ${record.test_name}.`)
      setQcRecordForm((previous) => ({ ...previous, observed_value: '' }))
    } catch (requestError) {
      setError(requestError.message || 'Unable to save quality control record.')
    }
  }

  async function handleResultTransition(result, status, reason = null) {
    if (status === 'REJECTED' && !reason?.trim()) {
      setError('A reason is required to reject a result.')
      return
    }

    setSavingResultId(result.id)
    setError('')
    setSuccess('')
    try {
      if (status === 'PENDING_REVIEW') {
        await submitResultForReview(token, result.id)
      } else {
        await updateResultStatus(token, result.id, { status, reason })
      }
      setSuccess(`Result for ${result.test_name} moved to ${status.toLowerCase().replaceAll('_', ' ')}.`)
      await onResultsChanged()
    } catch (requestError) {
      const refreshMessage = await refreshAfterConflict(requestError)
      setError(
        `${formatWorkflowError(requestError, 'Unable to update result status.')}${refreshMessage}`
      )
    } finally {
      setSavingResultId(null)
    }
  }

  async function handleCorrection(result) {
    const resultValue = window.prompt('Corrected result value:', result.result_value)
    if (resultValue === null) return
    const reason = window.prompt('Reason for this post-approval correction:')
    if (reason === null) return
    setSavingResultId(result.id)
    setError('')
    setSuccess('')
    try {
      await correctResult(token, result.id, { result_value: resultValue, reason })
      setSuccess('Correction saved and returned to pending review.')
      await onResultsChanged()
    } catch (requestError) {
      const refreshMessage = await refreshAfterConflict(requestError)
      setError(
        `${formatWorkflowError(requestError, 'Unable to correct this result.')}${refreshMessage}`
      )
    } finally {
      setSavingResultId(null)
    }
  }

  async function handleLegacyFinalReview(result) {
    const reason = window.prompt(
      'Reason this legacy FINAL result must be reviewed again:'
    )
    if (reason === null) return
    if (!reason.trim()) {
      setError('A reason is required to re-review a legacy FINAL result.')
      return
    }

    setSavingResultId(result.id)
    setError('')
    setSuccess('')
    try {
      await submitLegacyFinalForReview(token, result.id, reason.trim())
      setSuccess('Legacy result returned to pending review. Approval and current QC are required before release.')
      await onResultsChanged()
    } catch (requestError) {
      const refreshMessage = await refreshAfterConflict(requestError)
      setError(
        `${formatWorkflowError(requestError, 'Unable to re-review this legacy result.')}${refreshMessage}`
      )
    } finally {
      setSavingResultId(null)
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
  const investigationRegistrations = registrations.filter((registration) =>
    samples.some(
      (sample) => Number(sample.registration_id) === Number(registration.id)
    )
  )
  const investigationOrders = orders.filter((order) =>
    samples.some((sample) => Number(sample.order_id) === Number(order.id))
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

    function ensureGroup(item) {
      const reportType = item.registration_id ? 'registration' : 'order'
      const reportId = item.registration_id || item.order_id
      if (!reportId) {
        return null
      }

      const key = `${reportType}:${reportId}`
      const group = groups.get(key) || {
        key,
        report_type: reportType,
        report_id: reportId,
        registration_id: item.registration_id,
        registration_number: item.registration_number,
        registration_type: item.registration_type,
        order_id: item.order_id,
        order_number: item.order_number,
        patient_name: item.patient_name,
        farm_name: item.farm_name,
        flock_number: item.flock_number,
        species: item.species,
        context_data: item.context_data,
        results: [],
      }
      groups.set(key, group)
      return group
    }

    tests.forEach((test) => ensureGroup(test))
    results.forEach((result) => {
      const group = ensureGroup(result)
      if (group) group.results.push(result)
    })

    return [...groups.values()].map((group) => {
      const assignedTests = tests.filter(
        (test) => group.report_type === 'registration'
          ? Number(test.registration_id) === Number(group.report_id)
          : Number(test.order_id) === Number(group.report_id)
      )
      const qcBlockers = assignedTests.flatMap((test) => {
        const latestResult = group.results
          .filter((result) => Number(result.test_id) === Number(test.id))
          .sort((left, right) =>
            new Date(right.created_at) - new Date(left.created_at)
          )[0]
        if (latestResult?.status !== 'RELEASED') {
          return []
        }
        return getRequiredQcIssues(
          test,
          qcConfigurations,
          qcRecords,
          qcClock
        ).map(
          (issue) => ({ ...issue, test_name: test.test_name })
        )
      })

      return {
        ...group,
        qcBlockers,
        ready: isReportReady(
          assignedTests,
          group.results,
          qcConfigurations,
          qcRecords,
          qcClock
        ),
      }
    })
  }, [qcClock, qcConfigurations, qcRecords, results, tests])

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

  async function handlePrintReport(group) {
    setError('')
    try {
      const report = group.report_type === 'registration'
        ? await getRegistrationReport(token, group.report_id)
        : await getOrderReport(token, group.report_id)
      printRegistrationReport(report)
    } catch (requestError) {
      const refreshMessage = await refreshAfterConflict(requestError)
      setError(
        `${formatWorkflowError(requestError, 'Unable to generate the final report.')}${refreshMessage}`
      )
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

      {canEditInvestigation && (
        <section className="results-panel" aria-labelledby="investigation-title">
          <div className="results-section-heading">
            <div>
              <p className="results-eyebrow">Diagnostic investigation</p>
              <h3 id="investigation-title">Investigation details</h3>
            </div>
          </div>
          {investigationRegistrations.length === 0 && investigationOrders.length === 0 ? (
            <p className="results-empty">Create a registration and sample to start an investigation.</p>
          ) : (
            <form className="results-entry-form" onSubmit={handleSaveInvestigation}>
              <label>
                Registration or order
                <select
                  required
                  value={selectedRegistrationId}
                  onChange={(event) => selectInvestigation(event.target.value)}
                >
                  <option value="">Select an investigation</option>
                  {investigationRegistrations.map((registration) => (
                    <option key={`registration:${registration.id}`} value={`registration:${registration.id}`}>
                      {registration.registration_number} · {registration.registration_type}
                    </option>
                  ))}
                  {investigationOrders.map((order) => (
                    <option key={`order:${order.id}`} value={`order:${order.id}`}>
                      {order.order_number} · {order.patient_name}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Suspected diseases or conditions (one per line)
                <textarea
                  rows={2}
                  value={investigationForm.suspected_diseases}
                  onChange={(event) =>
                    setInvestigationForm({
                      ...investigationForm,
                      suspected_diseases: event.target.value,
                    })
                  }
                />
              </label>
              <label>
                Investigation notes
                <textarea
                  rows={3}
                  value={investigationForm.investigation_notes}
                  onChange={(event) =>
                    setInvestigationForm({
                      ...investigationForm,
                      investigation_notes: event.target.value,
                    })
                  }
                />
              </label>
              <label>
                Preliminary findings
                <textarea
                  rows={3}
                  value={investigationForm.preliminary_findings}
                  onChange={(event) =>
                    setInvestigationForm({
                      ...investigationForm,
                      preliminary_findings: event.target.value,
                    })
                  }
                />
              </label>
              <label>
                Final conclusion
                <textarea
                  rows={3}
                  value={investigationForm.final_conclusion}
                  onChange={(event) =>
                    setInvestigationForm({
                      ...investigationForm,
                      final_conclusion: event.target.value,
                    })
                  }
                />
              </label>
              <button
                type="submit"
                className="results-primary-button"
                disabled={!selectedRegistrationId}
              >
                Save investigation
              </button>
            </form>
          )}
        </section>
      )}

      {(canEnterResults || canReviewResults) && (
        <section className="results-panel" aria-labelledby="qc-title">
          <div className="results-section-heading">
            <div>
              <p className="results-eyebrow">Quality control</p>
              <h3 id="qc-title">QC requirements and records</h3>
            </div>
          </div>
          {userRole === 'admin' && (
            <form className="results-entry-form" onSubmit={handleCreateQCConfiguration}>
              <strong>Configure a laboratory QC requirement</strong>
              <label>
                Test catalog (optional when method is specified)
                <select
                  value={qcForm.catalog_id}
                  onChange={(event) =>
                    setQcForm({ ...qcForm, catalog_id: event.target.value })
                  }
                >
                  <option value="">Any matching method</option>
                  {testCatalog.map((entry) => (
                    <option key={entry.id} value={entry.id}>
                      {entry.test_code} — {entry.test_name}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Method
                <input
                  maxLength={150}
                  value={qcForm.method}
                  onChange={(event) =>
                    setQcForm({ ...qcForm, method: event.target.value })
                  }
                  placeholder="Optional when a test is selected"
                />
              </label>
              <label>
                Control type
                <select
                  value={qcForm.control_type}
                  onChange={(event) =>
                    setQcForm({ ...qcForm, control_type: event.target.value })
                  }
                >
                  <option value="POSITIVE_CONTROL">Positive control</option>
                  <option value="NEGATIVE_CONTROL">Negative control</option>
                  <option value="BLANK">Blank</option>
                  <option value="REFERENCE_STANDARD">Reference standard</option>
                </select>
              </label>
              <label>
                Expected value
                <input
                  required
                  maxLength={100}
                  value={qcForm.expected_value}
                  onChange={(event) =>
                    setQcForm({ ...qcForm, expected_value: event.target.value })
                  }
                />
              </label>
              <label>
                Numeric tolerance (optional)
                <input
                  type="number"
                  min="0"
                  step="any"
                  value={qcForm.tolerance}
                  onChange={(event) =>
                    setQcForm({ ...qcForm, tolerance: event.target.value })
                  }
                />
              </label>
              <label>
                QC validity (hours)
                <input
                  type="number"
                  min="1"
                  max="168"
                  step="1"
                  required
                  value={qcForm.validity_hours}
                  onChange={(event) =>
                    setQcForm({
                      ...qcForm,
                      validity_hours: event.target.value,
                    })
                  }
                />
              </label>
              <label>
                <input
                  type="checkbox"
                  checked={qcForm.is_required}
                  onChange={(event) =>
                    setQcForm({ ...qcForm, is_required: event.target.checked })
                  }
                />
                Required before result release
              </label>
              <button type="submit" className="results-primary-button">
                Save QC requirement
              </button>
            </form>
          )}
          {qcConfigurations.length === 0 ? (
            <p className="results-empty">No QC requirements configured.</p>
          ) : (
            <ul className="results-qc-list">
              {qcConfigurations.map((configuration) => (
                <li key={configuration.id}>
                  <div>
                    <strong>
                      {configuration.control_type.replaceAll('_', ' ')} · {configuration.test_name || configuration.method}
                    </strong>
                    <span className="results-subtext">
                      Expected {configuration.expected_value} · valid for {configuration.validity_hours} hours
                      {configuration.is_required ? ' · required' : ' · optional'}
                      {configuration.is_active ? '' : ' · inactive'} · version {configuration.version}
                    </span>
                  </div>
                  {userRole === 'admin' && (
                    <div className="results-qc-controls">
                      <form onSubmit={(event) => {
                        event.preventDefault()
                        handleSaveQCValidity(configuration)
                      }}>
                        <label>
                          Validity (hours)
                          <input
                            type="number"
                            min="1"
                            max="168"
                            step="1"
                            required
                            value={
                              qcValidityDrafts[configuration.id] ??
                              configuration.validity_hours
                            }
                            onChange={(event) =>
                              setQcValidityDrafts((previous) => ({
                                ...previous,
                                [configuration.id]: event.target.value,
                              }))
                            }
                          />
                        </label>
                        <button
                          type="submit"
                          className="results-secondary-button"
                        >
                          Update validity
                        </button>
                      </form>
                      {configuration.is_required ? (
                        <span className="results-qc-policy-note">
                          Required policies cannot be disabled in place.
                        </span>
                      ) : (
                        <button
                          type="button"
                          className="results-secondary-button"
                          onClick={() => toggleQCConfiguration(configuration)}
                        >
                          {configuration.is_active ? 'Deactivate' : 'Activate'}
                        </button>
                      )}
                    </div>
                  )}
                </li>
              ))}
            </ul>
          )}
          {canEnterResults && (
          <form className="results-entry-form" onSubmit={handleCreateQCRecord}>
            <strong>Record a control for a test</strong>
            <label>
              Test
              <select
                required
                value={qcRecordForm.test_id}
                onChange={(event) =>
                  setQcRecordForm({ ...qcRecordForm, test_id: event.target.value })
                }
              >
                <option value="">Select a test</option>
                {tests.map((test) => (
                  <option key={test.id} value={test.id}>
                    {test.test_name} · {test.sample_number}
                  </option>
                ))}
              </select>
            </label>
            <label>
              QC configuration
              <select
                required
                value={qcRecordForm.configuration_id}
                onChange={(event) =>
                  setQcRecordForm({
                    ...qcRecordForm,
                    configuration_id: event.target.value,
                  })
                }
              >
                <option value="">Select a control</option>
                {qcConfigurations.filter((entry) => entry.is_active).map((entry) => (
                  <option key={entry.id} value={entry.id}>
                    {entry.control_type.replaceAll('_', ' ')} · {entry.test_name || entry.method}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Observed value
              <input
                required
                maxLength={100}
                value={qcRecordForm.observed_value}
                onChange={(event) =>
                  setQcRecordForm({
                    ...qcRecordForm,
                    observed_value: event.target.value,
                  })
                }
              />
            </label>
            <button type="submit" className="results-primary-button">
              Record QC
            </button>
          </form>
          )}
          <ul className="results-qc-list">
            {qcRecords.slice(0, 10).map((record) => {
              const configuration = qcConfigurations.find(
                (entry) => Number(entry.id) === Number(record.configuration_id)
              )
              const test = tests.find(
                (entry) => Number(entry.id) === Number(record.test_id)
              )
              const freshness = getQcRecordFreshness(
                record,
                configuration,
                test,
                qcClock
              )
              const currentPass =
                record.status === 'PASS' && freshness.status === 'CURRENT'

              return (
                <li key={record.id}>
                  <span>
                    {record.test_name} · {record.control_type.replaceAll('_', ' ')} · {record.operator_name}
                  </span>
                  <strong className={currentPass ? 'results-ready' : 'results-not-ready'}>
                    {record.status === 'PASS'
                      ? currentPass
                        ? `PASS · expires ${new Date(freshness.expiresAt).toLocaleString()}`
                        : `PASS · ${freshness.status.toLowerCase()}`
                      : record.status}
                  </strong>
                </li>
              )
            })}
          </ul>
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
                key={group.key}
              >
                <div>
                  <strong>{group.registration_number || group.order_number}</strong>
                  <p>
                    {[group.patient_name, group.farm_name, group.flock_number, group.species]
                      .filter(Boolean)
                      .join(' · ') || 'Laboratory samples'}
                  </p>
                  <span className={group.ready ? 'results-ready' : 'results-not-ready'}>
                    {group.ready
                      ? 'All assigned tests are released with current required QC'
                      : group.qcBlockers.length > 0
                        ? 'Current required QC is needed before report generation'
                        : 'Every assigned test must be released before report generation'}
                  </span>
                  {group.qcBlockers.length > 0 && (
                    <ul className="results-report-blockers">
                      {group.qcBlockers.map((blocker) => (
                        <li key={`${blocker.test_name}:${blocker.configuration_id}`}>
                          {blocker.test_name}: {blocker.control_type.replaceAll('_', ' ')} · {blocker.status.toLowerCase()}
                        </li>
                      ))}
                    </ul>
                  )}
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
                  canEnterResults={canEnterResults}
                  canReviewResults={canReviewResults}
                  savingResultId={savingResultId}
                  onResultTransition={handleResultTransition}
                  onCorrection={handleCorrection}
                  onLegacyReview={handleLegacyFinalReview}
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
  canEnterResults,
  canReviewResults,
  savingResultId,
  onResultTransition,
  onCorrection,
  onLegacyReview,
  auditResultId,
  auditLogs,
  auditLoading,
  onToggleAudit,
}) {
  const isAuditOpen = auditResultId === result.id
  const isLocked = ['RELEASED', 'FINAL'].includes(result.status)

  return (
    <>
      <tr className={result.is_critical ? 'results-critical-row' : result.abnormal_flag && result.abnormal_flag !== 'NORMAL' ? 'results-abnormal-row' : undefined}>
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
        <td className={result.is_critical ? 'results-critical-result' : undefined}>
          <strong>{result.result_value} {result.unit || ''}</strong>
          {result.abnormal_flag && (
            <span className="results-subtext">
              {result.abnormal_flag}{result.is_critical ? ' · CRITICAL' : ''}
              {result.interpretation ? ` · ${result.interpretation}` : ''}
            </span>
          )}
        </td>
        <td>{result.reference_range || '—'}</td>
        <td>
          <span className={`status-badge status-${String(result.status).toLowerCase()}`}>
            {result.status}
          </span>
        </td>
        <td>{result.created_at ? new Date(result.created_at).toLocaleString() : '—'}</td>
        <td>
          <div className="results-row-actions">
            {canEnterResults && ['PRELIMINARY', 'DRAFT', 'REJECTED'].includes(result.status) && (
              <button
                type="button"
                className="results-primary-button"
                disabled={savingResultId === result.id}
                onClick={() => onResultTransition(result, 'PENDING_REVIEW')}
              >
                Submit for review
              </button>
            )}
            {canReviewResults && result.status === 'PENDING_REVIEW' && (
              <>
                <button
                  type="button"
                  className="results-primary-button"
                  disabled={savingResultId === result.id}
                  onClick={() => onResultTransition(result, 'APPROVED')}
                >
                  Approve
                </button>
                <button
                  type="button"
                  className="results-secondary-button"
                  disabled={savingResultId === result.id}
                  onClick={() => {
                    const reason = window.prompt('Reason for rejecting this result:')
                    if (reason !== null) {
                      onResultTransition(result, 'REJECTED', reason)
                    }
                  }}
                >
                  Reject
                </button>
              </>
            )}
            {canReviewResults && result.status === 'APPROVED' && (
              <>
                <button
                  type="button"
                  className="results-primary-button"
                  disabled={savingResultId === result.id}
                  onClick={() => onResultTransition(result, 'RELEASED')}
                >
                  Release
                </button>
                <button
                  type="button"
                  className="results-secondary-button"
                  disabled={savingResultId === result.id || isLocked}
                  onClick={() => onCorrection(result)}
                >
                  Correct
                </button>
              </>
            )}
            {canReviewResults && result.status === 'FINAL' && (
              <button
                type="button"
                className="results-secondary-button"
                disabled={savingResultId === result.id}
                onClick={() => onLegacyReview(result)}
              >
                Re-review legacy FINAL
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
