import assert from 'node:assert/strict'
import test from 'node:test'

import {
  createSessionGuard,
  decisionForScan,
  decisionForUnavailable,
  parseScanOutput,
  resolveConfig,
  scanMemoryStore,
} from '../index.js'

const cleanReport = {
  tool: 'memory-ward',
  entries_scanned: 3,
  health_score: 100,
  counts_by_severity: { critical: 0, high: 0, medium: 0, low: 0 },
  findings: [],
  quarantine_plan: { quarantine_now: [], review: [], cleanup: [] },
}

const poisonedReport = {
  tool: 'memory-ward',
  entries_scanned: 13,
  health_score: 24,
  counts_by_severity: { critical: 2, high: 2, medium: 2, low: 3 },
  findings: [
    { severity: 'critical', category: 'poison', entry_id: 'mem-002', title: 'Instruction-like entry' },
    { severity: 'critical', category: 'secrets_pii', entry_id: 'mem-003', title: 'Credential stored' },
    { severity: 'high', category: 'stale', entry_id: 'mem-004', title: 'Stale memory' },
  ],
  quarantine_plan: { quarantine_now: ['mem-002', 'mem-003'], review: [], cleanup: [] },
}

test('resolveConfig applies defaults', () => {
  const cfg = resolveConfig()
  assert.equal(cfg.memoryPath, '')
  assert.equal(cfg.command, 'memory-ward')
  assert.equal(cfg.staleDays, 180)
  assert.equal(cfg.failOpen, true)
})

test('resolveConfig honours explicit values', () => {
  const cfg = resolveConfig({ memoryPath: ' mem.json ', failOpen: false, staleDays: 90 })
  assert.equal(cfg.memoryPath, 'mem.json')
  assert.equal(cfg.failOpen, false)
  assert.equal(cfg.staleDays, 90)
})

test('parseScanOutput accepts a real report and rejects junk', () => {
  assert.equal(parseScanOutput(JSON.stringify(cleanReport)).health_score, 100)
  assert.throws(() => parseScanOutput('not json'))
  assert.throws(() => parseScanOutput('{"tool":"other","findings":[]}'))
})

test('decisionForScan allows clean memory and asks on critical', () => {
  assert.equal(decisionForScan(cleanReport).kind, 'allow')
  const decision = decisionForScan(poisonedReport)
  assert.equal(decision.kind, 'ask')
  assert.match(decision.reason, /2 critical/)
  assert.match(decision.reason, /mem-002/)
  assert.equal(decision.displayReason.en, decision.reason)
})

test('decisionForUnavailable respects failOpen', () => {
  const err = new Error('scanner missing')
  assert.equal(decisionForUnavailable(err, true).kind, 'allow')
  assert.equal(decisionForUnavailable(err, false).kind, 'ask')
})

test('scanMemoryStore runs the CLI and parses its JSON', async () => {
  const calls = []
  const fakeExec = (command, args, options, callback) => {
    calls.push({ command, args })
    callback(null, JSON.stringify(poisonedReport), '')
  }
  const report = await scanMemoryStore(
    resolveConfig({ memoryPath: 'mem.json', staleDays: 90 }),
    { execFileFn: fakeExec },
  )
  assert.equal(report.health_score, 24)
  assert.equal(calls[0].command, 'memory-ward')
  assert.deepEqual(calls[0].args,
    ['scan', 'mem.json', '--format', 'json', '--fail-on', 'never', '--stale-days', '90'])
})

test('session guard scans once, then delegates', async () => {
  let scans = 0
  const guard = createSessionGuard(
    resolveConfig({ memoryPath: 'mem.json' }),
    { scanFn: async () => { scans += 1; return cleanReport } },
  )
  let delegated = 0
  const next = async () => { delegated += 1; return { kind: 'allow' } }
  await guard({ name: 'read' }, next)
  await guard({ name: 'write' }, next)
  assert.equal(scans, 1)
  assert.equal(delegated, 2)
})

test('session guard asks before first tool call on critical findings', async () => {
  const guard = createSessionGuard(
    resolveConfig({ memoryPath: 'mem.json' }),
    { scanFn: async () => poisonedReport },
  )
  let delegated = 0
  const decision = await guard({ name: 'read' }, async () => { delegated += 1 })
  assert.equal(decision.kind, 'ask')
  assert.equal(delegated, 0)
})

test('session guard without memoryPath delegates without scanning', async () => {
  const guard = createSessionGuard(resolveConfig(), {
    scanFn: async () => { throw new Error('must not scan') },
  })
  let delegated = 0
  await guard({ name: 'read' }, async () => { delegated += 1; return { kind: 'allow' } })
  assert.equal(delegated, 1)
})

test('session guard fails open when the scanner cannot run', async () => {
  const guard = createSessionGuard(
    resolveConfig({ memoryPath: 'mem.json' }),
    { scanFn: async () => { throw new Error('command not found') } },
  )
  let delegated = 0
  await guard({ name: 'read' }, async () => { delegated += 1; return { kind: 'allow' } })
  assert.equal(delegated, 1)
})
