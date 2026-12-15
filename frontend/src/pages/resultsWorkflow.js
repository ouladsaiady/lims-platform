export function parseUtcTimestamp(value) {
  if (!value) {
    return null
  }

  const timestamp = Date.parse(
    /(?:Z|[+-]\d{2}:\d{2})$/i.test(value) ? value : `${value}Z`
  )
  return Number.isFinite(timestamp) ? timestamp : null
}

export function getQcRecordFreshness(record, configuration, test, now = Date.now()) {
  if (!record || !configuration || !test) {
    return { status: 'INCOMPLETE', expiresAt: null }
  }
  if (record.status !== 'PASS') {
    return { status: record.status, expiresAt: null }
  }
  if (Number(record.configuration_version) !== Number(configuration.version)) {
    return { status: 'OUTDATED', expiresAt: null }
  }

  const recordedAt = parseUtcTimestamp(record.created_at)
  const testCreatedAt = parseUtcTimestamp(test.created_at)
  const validityHours = Number(configuration.validity_hours)
  if (
    recordedAt === null ||
    testCreatedAt === null ||
    !Number.isFinite(validityHours) ||
    validityHours <= 0
  ) {
    return { status: 'EXPIRED', expiresAt: null }
  }

  const expiresAt = recordedAt + validityHours * 60 * 60 * 1000
  if (recordedAt < testCreatedAt || now >= expiresAt) {
    return { status: 'EXPIRED', expiresAt }
  }
  return { status: 'CURRENT', expiresAt }
}

function configurationMatchesTest(configuration, test) {
  const catalogMatches =
    configuration.catalog_id !== null &&
    configuration.catalog_id !== undefined &&
    Number(configuration.catalog_id) === Number(test.catalog_id)
  const methodMatches =
    configuration.method &&
    test.catalog?.method &&
    configuration.method.trim().toLowerCase() ===
      test.catalog.method.trim().toLowerCase()

  return catalogMatches || methodMatches
}

function latestByCreatedAt(records) {
  return [...records].sort((left, right) => {
    const timeDifference =
      (parseUtcTimestamp(right.created_at) || 0) -
      (parseUtcTimestamp(left.created_at) || 0)
    return timeDifference || Number(right.id) - Number(left.id)
  })[0]
}

export function getRequiredQcIssues(
  test,
  configurations,
  records,
  now = Date.now()
) {
  return configurations
    .filter(
      (configuration) =>
        configuration.is_active &&
        configuration.is_required &&
        configurationMatchesTest(configuration, test)
    )
    .flatMap((configuration) => {
      const latestRecord = latestByCreatedAt(
        records.filter(
          (record) =>
            Number(record.configuration_id) === Number(configuration.id) &&
            Number(record.test_id) === Number(test.id)
        )
      )
      const freshness = getQcRecordFreshness(
        latestRecord,
        configuration,
        test,
        now
      )

      return freshness.status === 'CURRENT'
        ? []
        : [{
            configuration_id: configuration.id,
            control_type: configuration.control_type,
            status: freshness.status,
          }]
    })
}

export function isReportReady(
  assignedTests,
  results,
  configurations,
  records,
  now = Date.now()
) {
  return (
    assignedTests.length > 0 &&
    assignedTests.every((test) => {
      const latestResult = latestByCreatedAt(
        results.filter(
          (result) => Number(result.test_id) === Number(test.id)
        )
      )
      return (
        latestResult?.status === 'RELEASED' &&
        getRequiredQcIssues(test, configurations, records, now).length === 0
      )
    })
  )
}

function formatQcIssues(issues) {
  return issues
    .map(
      (issue) =>
        `${String(issue.control_type || 'QC').replaceAll('_', ' ')}: ${String(issue.status).toLowerCase()}`
    )
    .join('; ')
}

export function formatWorkflowError(error, fallbackMessage) {
  const message = error?.message || fallbackMessage
  if (error?.status !== 409) {
    return message
  }

  const qualityControlIssues = error.data?.quality_control
  if (Array.isArray(qualityControlIssues) && qualityControlIssues.length > 0) {
    return `${message}. Required controls: ${formatQcIssues(qualityControlIssues)}. Record a current passing control before release.`
  }

  const incompleteTests = error.data?.incomplete_tests
  if (Array.isArray(incompleteTests) && incompleteTests.length > 0) {
    const details = incompleteTests
      .map((test) => {
        const qualityControl = Array.isArray(test.quality_control)
          ? ` (${formatQcIssues(test.quality_control)})`
          : ''
        return `${test.test_name || `Test ${test.test_id}`}: ${String(test.status).toLowerCase()}${qualityControl}`
      })
      .join('; ')
    return `${message}. Blocked tests: ${details}`
  }

  return `${message}. The result may have changed; the latest data is being refreshed. Review it before retrying.`
}
