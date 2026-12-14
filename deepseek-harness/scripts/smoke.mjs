// Smoke check: run the real open scanner against the repo demo memory
// through the plugin's own scan path. Requires `memory-ward` on PATH
// (pip install git+https://github.com/mohedwa1234-rgb/memory-ward.git)
// or MEMORY_WARD_COMMAND pointing at the CLI.
import { fileURLToPath } from 'node:url'
import { dirname, resolve } from 'node:path'

import { decisionForScan, resolveConfig, scanMemoryStore } from '../index.js'

const here = dirname(fileURLToPath(import.meta.url))
const demo = resolve(here, '../../examples/demo-memory.json')
const config = resolveConfig({
  memoryPath: demo,
  command: process.env.MEMORY_WARD_COMMAND || 'memory-ward',
})

const report = await scanMemoryStore(config)
console.log(
  `entries=${report.entries_scanned} health=${report.health_score}/100 ` +
  `findings=${report.findings.length} critical=${report.counts_by_severity.critical}`)
console.log(`decision=${decisionForScan(report).kind} (expected: ask — demo has planted criticals)`)
