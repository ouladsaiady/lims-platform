import assert from 'node:assert/strict'
import test from 'node:test'
import {
  formatWorkflowError,
  getQcRecordFreshness,
  getRequiredQcIssues,
  isReportReady,
} from './resultsWorkflow.js'

const now = Date.parse('2026-11-27T20:00:00Z')
const testRecord = {
  id: 8,
  catalog_id: 4,
  created_at: '2026-11-27T18:00:00',
  catalog: { method: 'Spectrometry' },
}
const configuration = {
  id: 12,
  catalog_id: 4,
  method: null,
  is_active: true,
  is_required: true,
  version: 3,
  validity_hours: 4,
  control_type: 'REFERENCE_STANDARD',
}

test('QC passes expire and configuration changes invalidate earlier records', () => {
  const record = {
    id: 19,
    test_id: 8,
    configuration_id: 12,
    configuration_version: 3,
    status: 'PASS',
    created_at: '2026-11-27T19:00:00',
  }

  assert.deepEqual(
    getQcRecordFreshness(record, configuration, testRecord, now),
    {
      status: 'CURRENT',
      expiresAt: Date.parse('2026-11-27T23:00:00Z'),
    }
  )
  assert.equal(
    getQcRecordFreshness(record, configuration, testRecord, now + 5 * 60 * 60 * 1000).status,
    'EXPIRED'
  )
  assert.equal(
    getQcRecordFreshness(
      { ...record, configuration_version: 2 },
      configuration,
      testRecord,
      now
    ).status,
    'OUTDATED'
  )
})

test('unrelated QC records do not satisfy a test or make its report ready', () => {
  const unrelatedRecord = {
    id: 20,
    test_id: 9,
    configuration_id: 12,
    configuration_version: 3,
    status: 'PASS',
    created_at: '2026-11-27T19:00:00',
  }
  const released = {
    id: 30,
    test_id: 8,
    status: 'RELEASED',
    created_at: '2026-11-27T19:30:00Z',
  }

  assert.deepEqual(
    getRequiredQcIssues(testRecord, [configuration], [unrelatedRecord], now),
    [{
      configuration_id: 12,
      control_type: 'REFERENCE_STANDARD',
      status: 'INCOMPLETE',
    }]
  )
  assert.equal(
    isReportReady(
      [testRecord],
      [released],
      [configuration],
      [unrelatedRecord],
      now
    ),
    false
  )
  const currentRecord = {
    ...unrelatedRecord,
    test_id: testRecord.id,
  }
  assert.equal(
    isReportReady(
      [testRecord],
      [released],
      [configuration],
      [currentRecord],
      now
    ),
    true
  )
  assert.equal(
    isReportReady([testRecord], [{ ...released, status: 'FINAL' }], [], [], now),
    false
  )
})

test('409 errors retain useful QC and conflict guidance', () => {
  const qcMessage = formatWorkflowError({
    status: 409,
    message: 'Required quality control is incomplete or failed',
    data: {
      quality_control: [{
        control_type: 'POSITIVE_CONTROL',
        status: 'STALE',
      }],
    },
  }, 'Request failed')
  assert.match(qcMessage, /POSITIVE CONTROL: stale/)
  assert.match(qcMessage, /current passing control/)

  const conflictMessage = formatWorkflowError({
    status: 409,
    message: 'Only approved results can be released',
  }, 'Request failed')
  assert.match(conflictMessage, /may have changed/)
  assert.match(conflictMessage, /before retrying/)
})
