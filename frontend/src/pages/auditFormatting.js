const entityLabels = {
  Farm: 'Farm',
  Flock: 'Flock',
  Order: 'Order',
  Patient: 'Patient',
  QualityControlConfiguration: 'QC requirement',
  QualityControlRecord: 'QC record',
  Registration: 'Registration',
  RegistrationInvestigation: 'Registration investigation',
  OrderInvestigation: 'Order investigation',
  Result: 'Result',
  Sample: 'Sample',
  SampleType: 'Sample type',
  Test: 'Test',
  TestCatalog: 'Test catalog entry',
  User: 'Employee',
}

const employeeReferenceFields = new Set([
  'actor_id',
  'created_by',
  'employee_id',
  'operator_id',
  'registered_by',
  'released_by',
  'reviewed_by',
  'updated_by',
  'user_id',
])

const enumFields = new Set([
  'action',
  'abnormal_flag',
  'control_type',
  'result_type',
  'role',
  'status',
])

const fieldLabels = {
  abnormal_flag: 'Abnormal flag',
  actor_id: 'Employee',
  catalog_id: 'Test catalog entry',
  configuration_id: 'QC configuration',
  control_type: 'Control type',
  created_at: 'Recorded at',
  date_of_birth: 'Date of birth',
  employee_id: 'Employee',
  entity_id: 'Record ID',
  entity_type: 'Record type',
  expected_value: 'Expected value',
  expected_value_snapshot: 'Expected value',
  farm_id: 'Farm',
  final_conclusion: 'Final conclusion',
  flock_id: 'Flock',
  investigation_notes: 'Investigation notes',
  is_active: 'Active',
  is_critical: 'Critical result',
  is_required: 'Required before release',
  laboratory_id: 'Laboratory',
  method: 'Testing method',
  new_values: 'New values',
  old_values: 'Previous values',
  operator_id: 'Operator',
  patient_id: 'Patient',
  preliminary_findings: 'Preliminary findings',
  qualitative_interpretations: 'Qualitative interpretations',
  qualitative_values: 'Allowed result values',
  reason: 'Reason',
  reference_max: 'Reference maximum',
  reference_min: 'Reference minimum',
  reference_range: 'Reference range',
  registration_id: 'Registration',
  registration_number: 'Registration number',
  released_at: 'Released at',
  released_by: 'Released by',
  result_value: 'Result value',
  reviewed_at: 'Reviewed at',
  reviewed_by: 'Reviewed by',
  sample_id: 'Sample',
  sample_number: 'Sample number',
  sample_type: 'Sample type',
  status: 'Status',
  suspected_diseases: 'Suspected diseases or conditions',
  test_code: 'Test code',
  test_id: 'Test',
  test_name: 'Test name',
  tolerance: 'Numeric tolerance',
  tolerance_snapshot: 'Numeric tolerance',
  unit: 'Unit',
  validity_hours: 'QC validity (hours)',
  version: 'Configuration version',
}

function asRecord(value) {
  return value && typeof value === 'object' && !Array.isArray(value)
    ? value
    : {}
}

function humanizeWords(value) {
  const words = String(value ?? '')
    .replace(/([a-z0-9])([A-Z])/g, '$1 $2')
    .replace(/[_-]+/g, ' ')
    .trim()
    .split(/\s+/)
    .filter(Boolean)

  if (words.length === 0) return 'Unknown'
  return words
    .map((word) => `${word.charAt(0).toUpperCase()}${word.slice(1).toLowerCase()}`)
    .join(' ')
}

export function humanizeAuditFieldName(field) {
  const key = String(field ?? '')
  return fieldLabels[key] || humanizeWords(key)
}

export function createEmployeeLookup(employees) {
  if (!Array.isArray(employees)) return new Map()

  return new Map(
    employees
      .filter((employee) => employee?.id !== null && employee?.id !== undefined)
      .map((employee) => [
        String(employee.id),
        employee.display_name || employee.name || employee.username || null,
      ])
      .filter(([, name]) => typeof name === 'string' && name.trim())
      .map(([id, name]) => [id, name.trim()])
  )
}

function employeeReference(value, employeeLookup) {
  if (value === '') return 'Empty value'

  const id = String(value)
  const name = employeeLookup instanceof Map
    ? employeeLookup.get(id)
    : employeeLookup?.[id]
  return name || `Employee #${id}`
}

export function resolveAuditActor(log, employeeLookup) {
  const username = log?.actor_username
  if (typeof username === 'string' && username.trim() && username !== 'Unknown') {
    return username
  }

  if (log?.actor_id !== null && log?.actor_id !== undefined) {
    return employeeReference(log.actor_id, employeeLookup)
  }

  return username || 'Unknown'
}

function formatAuditDate(value) {
  const input = String(value)
  const dateOnly = /^(\d{4})-(\d{2})-(\d{2})$/.exec(input)
  if (dateOnly) {
    const [, year, month, day] = dateOnly
    const date = new Date(Number(year), Number(month) - 1, Number(day), 12)
    return new Intl.DateTimeFormat(undefined, { dateStyle: 'medium' }).format(date)
  }

  const date = new Date(input)
  if (Number.isNaN(date.getTime())) return input

  const includesTime = /[T ]\d{2}:\d{2}/.test(input)
  return new Intl.DateTimeFormat(
    undefined,
    includesTime
      ? { dateStyle: 'medium', timeStyle: 'short' }
      : { dateStyle: 'medium' }
  ).format(date)
}

function isDateField(fieldName) {
  return /(^date_|_date$|_at$|timestamp|_time$)/i.test(fieldName)
}

function isEnumField(fieldName) {
  return enumFields.has(fieldName) || /(^|_)status$/i.test(fieldName)
}

function humanizeEnum(value) {
  return humanizeWords(value)
}

function formatNestedValue(value, fieldName, employeeLookup, seen) {
  if (value === null) return 'No value'
  if (value === undefined) return 'Not captured'

  if (employeeReferenceFields.has(fieldName)) {
    return employeeReference(value, employeeLookup)
  }

  if (typeof value === 'boolean') return value ? 'Yes' : 'No'

  if (typeof value === 'number') {
    return new Intl.NumberFormat(undefined, {
      maximumFractionDigits: 20,
    }).format(value)
  }

  if (typeof value === 'string') {
    if (!value.trim()) return 'Empty value'
    if (isDateField(fieldName)) return formatAuditDate(value)
    if (isEnumField(fieldName)) return humanizeEnum(value)
    return value
  }

  if (Array.isArray(value)) {
    if (seen.has(value)) return 'Nested details unavailable'
    seen.add(value)
    const formatted = value.map((item) =>
      formatNestedValue(item, fieldName, employeeLookup, seen)
    )
    seen.delete(value)
    return formatted.length ? formatted.join(', ') : 'None'
  }

  if (typeof value === 'object') {
    if (seen.has(value)) return 'Nested details unavailable'
    seen.add(value)
    const formatted = Object.entries(value).map(
      ([key, item]) =>
        `${humanizeAuditFieldName(key)}: ${formatNestedValue(
          item,
          key,
          employeeLookup,
          seen
        )}`
    )
    seen.delete(value)
    return formatted.length ? formatted.join('; ') : 'No details'
  }

  return 'Value unavailable'
}

export function formatAuditValue(value, fieldName = '', employeeLookup = new Map()) {
  return formatNestedValue(value, String(fieldName), employeeLookup, new WeakSet())
}

function valuesEqual(left, right, compared = new WeakMap()) {
  if (Object.is(left, right)) return true
  if (
    left === null ||
    right === null ||
    typeof left !== 'object' ||
    typeof right !== 'object'
  ) {
    return false
  }

  let comparedRight = compared.get(left)
  if (comparedRight?.has(right)) return true
  if (!comparedRight) {
    comparedRight = new WeakSet()
    compared.set(left, comparedRight)
  }
  comparedRight.add(right)

  if (Array.isArray(left) !== Array.isArray(right)) return false
  const leftKeys = Object.keys(left)
  const rightKeys = Object.keys(right)
  if (leftKeys.length !== rightKeys.length) return false

  return leftKeys.every(
    (key) =>
      Object.prototype.hasOwnProperty.call(right, key) &&
      valuesEqual(left[key], right[key], compared)
  )
}

function isEmptySnapshotValue(value) {
  if (value === null || value === undefined) return true
  if (typeof value === 'string') return value.trim() === ''
  if (Array.isArray(value)) return value.length === 0
  if (typeof value === 'object') return Object.keys(value).length === 0
  return false
}

export function getAuditChanges(log, employeeLookup = new Map()) {
  const previous = asRecord(log?.old_values)
  const next = asRecord(log?.new_values)
  const fields = [...new Set([...Object.keys(previous), ...Object.keys(next)])]

  return fields
    .filter((field) => {
      const hasPrevious = Object.prototype.hasOwnProperty.call(previous, field)
      const hasNext = Object.prototype.hasOwnProperty.call(next, field)
      if (hasPrevious && hasNext && valuesEqual(previous[field], next[field])) {
        return false
      }

      return !(
        isEmptySnapshotValue(previous[field]) &&
        isEmptySnapshotValue(next[field])
      )
    })
    .map((field) => ({
      field,
      label: humanizeAuditFieldName(field),
      previousValue: Object.prototype.hasOwnProperty.call(previous, field)
        ? formatAuditValue(previous[field], field, employeeLookup)
        : 'Not captured',
      newValue: Object.prototype.hasOwnProperty.call(next, field)
        ? formatAuditValue(next[field], field, employeeLookup)
        : 'Not captured',
    }))
}

export function getAuditStatusTransition(log, employeeLookup = new Map()) {
  const previous = asRecord(log?.old_values).status
  const next = asRecord(log?.new_values).status
  if (
    previous === null ||
    previous === undefined ||
    next === null ||
    next === undefined ||
    valuesEqual(previous, next)
  ) {
    return null
  }

  return {
    previous: formatAuditValue(previous, 'status', employeeLookup),
    next: formatAuditValue(next, 'status', employeeLookup),
  }
}

function entityLabel(entityType) {
  return entityLabels[entityType] || humanizeWords(entityType || 'record')
}

export function getAuditEntityLabel(entityType) {
  return entityLabel(entityType)
}

function statusTitle(status) {
  const titles = {
    APPROVED: 'approved',
    PENDING_REVIEW: 'returned to review',
    REJECTED: 'rejected',
    RELEASED: 'released',
  }
  return titles[String(status ?? '').toUpperCase()] || null
}

export function getAuditEventTitle(log) {
  const action = String(log?.action ?? '').toUpperCase()
  const entity = entityLabel(log?.entity_type)
  const transition = getAuditStatusTransition(log)

  if (action === 'LEGACY_REVIEW') return 'Legacy result sent for re-review'
  if (action === 'CORRECTION') return 'Result corrected'

  const isResult = String(log?.entity_type ?? '').toLowerCase() === 'result'
  const targetTitle =
    transition && statusTitle(asRecord(log?.new_values).status)
  if (isResult && targetTitle) return `Result ${targetTitle}`

  if (action === 'STATUS_CHANGE' || action === 'UPDATE_STATUS') {
    return `${entity} status changed`
  }

  const actionTitles = {
    CREATE: 'created',
    DELETE: 'deleted',
    UPDATE: 'updated',
  }
  const verb = actionTitles[action] || humanizeWords(action).toLowerCase()
  return `${entity} ${verb}`
}

export function getAuditActivitySummary(log, changes = getAuditChanges(log)) {
  const action = String(log?.action ?? '').toUpperCase()
  const transition = getAuditStatusTransition(log)
  const entity = entityLabel(log?.entity_type).toLowerCase()

  if (transition) {
    return `Status changed from ${transition.previous} to ${transition.next}.`
  }
  if (action === 'LEGACY_REVIEW') {
    return 'Legacy FINAL result returned to pending review.'
  }
  if (action === 'CORRECTION') {
    return 'Result correction recorded and returned for review.'
  }
  if (action === 'CREATE') {
    return `A new ${entity} record was created.`
  }
  if (action === 'DELETE') {
    return `The ${entity} record was deleted.`
  }
  if (action === 'UPDATE') {
    return changes.length
      ? `${changes.length} ${changes.length === 1 ? 'field was' : 'fields were'} updated.`
      : `The ${entity} record was updated.`
  }

  const actionName = humanizeWords(log?.action || 'Unknown action')
  return `${actionName} activity recorded for ${entity}.`
}

export function getAuditActionLabel(action) {
  const labels = {
    CREATE: 'Created',
    CORRECTION: 'Corrected',
    DELETE: 'Deleted',
    LEGACY_REVIEW: 'Re-review',
    STATUS_CHANGE: 'Status changed',
    UPDATE: 'Updated',
    UPDATE_STATUS: 'Status changed',
  }
  return labels[String(action ?? '').toUpperCase()] || humanizeWords(action)
}

export function getAdvancedAuditDetails(log, userRole) {
  if (userRole !== 'admin' || !log || typeof log !== 'object') return null

  let json
  try {
    json = JSON.stringify(log, null, 2)
  } catch {
    json = 'Original technical details are unavailable.'
  }

  return {
    summary: 'Advanced technical details',
    json: json ?? 'Original technical details are unavailable.',
    expandedByDefault: false,
  }
}

export function formatAuditTimestamp(value) {
  if (!value) return 'Time unavailable'
  return formatAuditDate(value)
}
