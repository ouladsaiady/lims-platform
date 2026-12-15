import assert from 'node:assert/strict'
import test from 'node:test'
import { updateResultStatus } from './api.js'

test('HTTP 409 errors preserve status and structured response details', async (context) => {
  const originalFetch = globalThis.fetch
  globalThis.fetch = async () => new Response(
    JSON.stringify({
      error: 'Required quality control is incomplete or failed',
      quality_control: [{ control_type: 'BLANK', status: 'STALE' }],
    }),
    {
      status: 409,
      headers: { 'content-type': 'application/json' },
    }
  )
  context.after(() => {
    globalThis.fetch = originalFetch
  })

  await assert.rejects(
    updateResultStatus('test-token', 7, { status: 'RELEASED' }),
    (error) => {
      assert.equal(error.status, 409)
      assert.equal(error.message, 'Required quality control is incomplete or failed')
      assert.equal(error.data.quality_control[0].status, 'STALE')
      return true
    }
  )
})
