import assert from 'node:assert/strict'
import test from 'node:test'
import {
  createEmployeeLookup,
  formatAuditValue,
  getAdvancedAuditDetails,
  getAuditActivitySummary,
  getAuditChanges,
  getAuditEventTitle,
  getAuditStatusTransition,
  humanizeAuditFieldName,
  resolveAuditActor,
} from './auditFormatting.js'

test('formats a result status transition as a clear event', () => {
  const log = {
    action: 'UPDATE_STATUS',
    entity_type: 'Result',
    old_values: { status: 'APPROVED' },
    new_values: { status: 'RELEASED' },
  }

  assert.deepEqual(getAuditStatusTransition(log), {
    previous: 'Approved',
    next: 'Released',
  })
  assert.equal(getAuditEventTitle(log), 'Result released')
  assert.equal(
    getAuditActivitySummary(log),
    'Status changed from Approved to Released.'
  )
  assert.deepEqual(getAuditChanges(log), [
    {
      field: 'status',
      label: 'Status',
      previousValue: 'Approved',
      newValue: 'Released',
    },
  ])
})

test('shows readable labels and only fields whose values changed', () => {
  const employees = createEmployeeLookup([
    { id: 17, username: 'reviewer' },
  ])
  const changes = getAuditChanges(
    {
      action: 'UPDATE',
      old_values: {
        released_by: null,
        unit: 'mg/dL',
        result_value: 150,
      },
      new_values: {
        released_by: 17,
        unit: 'mg/dL',
        result_value: 152,
      },
    },
    employees
  )

  assert.equal(humanizeAuditFieldName('released_by'), 'Released by')
  assert.deepEqual(changes, [
    {
      field: 'released_by',
      label: 'Released by',
      previousValue: 'No value',
      newValue: 'reviewer',
    },
    {
      field: 'result_value',
      label: 'Result value',
      previousValue: '150',
      newValue: '152',
    },
  ])
})

test('formats null, booleans, statuses, numeric values, and dates', () => {
  assert.equal(formatAuditValue(null), 'No value')
  assert.equal(formatAuditValue(undefined), 'Not captured')
  assert.equal(formatAuditValue(false), 'No')
  assert.equal(formatAuditValue('PENDING_REVIEW', 'status'), 'Pending Review')
  assert.equal(formatAuditValue(12.5), '12.5')
  assert.match(formatAuditValue('2024-03-08', 'date_of_birth'), /2024/)
})

test('distinguishes absent snapshot fields from null and hides empty-only fields', () => {
  const changes = getAuditChanges({
    old_values: {
      cleared: 'Previously recorded',
      became_available: null,
      blank_text: '',
      empty_list: [],
      empty_object: {},
    },
    new_values: {
      cleared: null,
      became_available: 'New information',
      not_captured_before: 'Added information',
      blank_text: '   ',
      empty_list: [],
      empty_object: {},
    },
  })

  assert.deepEqual(changes, [
    {
      field: 'cleared',
      label: 'Cleared',
      previousValue: 'Previously recorded',
      newValue: 'No value',
    },
    {
      field: 'became_available',
      label: 'Became Available',
      previousValue: 'No value',
      newValue: 'New information',
    },
    {
      field: 'not_captured_before',
      label: 'Not Captured Before',
      previousValue: 'Not captured',
      newValue: 'Added information',
    },
  ])
})

test('preserves long text values for wrapping in the details panel', () => {
  const longValue = `employee_${'long-username-'.repeat(30)}`
  const changes = getAuditChanges({
    old_values: { operator_name: 'Old operator' },
    new_values: { operator_name: longValue },
  })

  assert.equal(changes[0].newValue, longValue)
})

test('resolves employee references from the supplied laboratory employee list', () => {
  const employees = createEmployeeLookup([
    { id: 3, display_name: 'Taylor Chen', username: 'tchen' },
    { id: 4, username: 'morgan' },
  ])

  assert.equal(formatAuditValue(3, 'reviewed_by', employees), 'Taylor Chen')
  assert.equal(formatAuditValue(4, 'operator_id', employees), 'morgan')
  assert.equal(formatAuditValue(99, 'released_by', employees), 'Employee #99')
  assert.equal(
    resolveAuditActor({ actor_id: 3 }, employees),
    'Taylor Chen'
  )
  assert.equal(
    resolveAuditActor({ actor_username: 'signed-in-user', actor_id: 3 }, employees),
    'signed-in-user'
  )
})

test('handles unknown event types and nested values without throwing', () => {
  const log = {
    action: 'FUTURE_EVENT',
    entity_type: 'FutureType',
    old_values: { details: { count: 1 } },
    new_values: {
      details: { count: 2, metadata: { enabled: true } },
    },
  }

  assert.equal(getAuditEventTitle(log), 'Future Type future event')
  assert.equal(
    getAuditActivitySummary(log),
    'Future Event activity recorded for future type.'
  )
  assert.equal(getAuditChanges(log)[0].previousValue, 'Count: 1')
  assert.equal(
    getAuditChanges(log)[0].newValue,
    'Count: 2; Metadata: Enabled: Yes'
  )
})

test('keeps original technical details collapsed and admin-only', () => {
  const log = {
    action: 'UPDATE',
    old_values: { result_value: 10 },
    new_values: { result_value: 11 },
  }
  const details = getAdvancedAuditDetails(log, 'admin')

  assert.equal(details.summary, 'Advanced technical details')
  assert.equal(details.expandedByDefault, false)
  assert.deepEqual(JSON.parse(details.json), log)
  assert.equal(getAdvancedAuditDetails(log, 'technician'), null)
})
