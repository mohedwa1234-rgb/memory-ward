/**
 * MemoryWard — DeepSeek Harness plugin.
 *
 * A hook plugin for DeepSeek Harness (dsh) that audits the agent's
 * long-term memory store at the start of a session and warns before
 * the agent trusts poisoned, stale, contradictory, or secret-leaking
 * memory entries.
 *
 * How "session start" works here: the documented hook point is the
 * `tools/pre-execute` waterfall (see deepseek-ai/deepseek-harness
 * docs/cookbook/extension-cookbook.md). This plugin scans the
 * configured memory store once, before the first tool call of the
 * session executes:
 *
 *   no critical findings -> the tool call proceeds (next())
 *   critical findings    -> the user is asked (approval prompt) with
 *                           the findings, before anything proceeds
 *
 * The scan itself is the open local MemoryWard scanner
 * (`memory-ward scan <memoryPath> --format json`), run as a child
 * process. It is fully offline: no memory content leaves the machine,
 * no API key, no account. MemoryWard never auto-deletes; quarantine
 * is a human-approved action.
 *
 * Open-core split: this plugin and the local scanner are open (MIT).
 * The semantic hosted engine (deep contradiction analysis, stale
 * checks vs a source of truth, scheduled audits) is premium and
 * closed source — it is not in this package.
 *
 * Known limitations (honest, by design):
 *   - The scan runs before the first tool call, not at process start,
 *     because `tools/pre-execute` is the documented hook point. A
 *     session that never calls a tool is never scanned.
 *   - It scans once per session. Memory written during the session is
 *     audited next session (or run `memory-ward scan` manually / in CI).
 *   - Deterministic checks only. Deep semantic analysis is the hosted
 *     premium engine.
 *   - Requires the `memory-ward` command on PATH
 *     (pip install git+https://github.com/mohedwa1234-rgb/memory-ward.git).
 *     If it is missing, the plugin warns and lets the session proceed
 *     (failOpen defaults to true for an audit tool; set it to false to
 *     be asked instead).
 *
 * @module deepseek-harness-memory-ward
 */

import { execFile } from 'node:child_process'

/** Cordis plugin name (the stable handle the profile patch file targets). */
export const name = 'memory-ward'

/** The hook needs the tool registry loaded before `apply` runs. */
export const inject = ['tools']

/** Landing page. */
export const LANDING_URL = 'https://mohedwa1234-rgb.github.io/memory-ward/'

/** Default scanner command. Override with `command` in the plugin config. */
export const DEFAULT_COMMAND = 'memory-ward'

/** Default scan deadline. */
export const DEFAULT_TIMEOUT_MS = 30000

/** Max findings listed in one ask reason (the rest are counted). */
export const MAX_FINDINGS_IN_REASON = 10

const SETUP_HINT =
  'Install the open scanner with: pip install git+https://github.com/mohedwa1234-rgb/memory-ward.git ' +
  'and set memoryPath in this plugin\'s config in your dsh profile\'s cordis.patch.yml.'

// ---------------------------------------------------------------------------
// Config
// ---------------------------------------------------------------------------

/**
 * Resolve the plugin config, applying defaults. `config` arrives from the
 * profile's `cordis.patch.yml` entry for this plugin.
 *
 * @param {object} [config] - raw config from the profile patch file
 * @returns {{ memoryPath: string, command: string, staleDays: number,
 *             failOpen: boolean, timeoutMs: number }}
 */
export function resolveConfig(config = {}) {
  const cfg = config && typeof config === 'object' ? config : {}
  return {
    memoryPath: typeof cfg.memoryPath === 'string' ? cfg.memoryPath.trim() : '',
    command: typeof cfg.command === 'string' && cfg.command.trim()
      ? cfg.command.trim()
      : DEFAULT_COMMAND,
    staleDays: Number.isFinite(cfg.staleDays) && cfg.staleDays >= 0
      ? Math.floor(cfg.staleDays)
      : 180,
    // Audit tool, not a gate: default to warning and proceeding when the
    // scanner cannot run. Set failOpen: false to be asked instead.
    failOpen: cfg.failOpen !== false,
    timeoutMs: Number.isFinite(cfg.timeoutMs) && cfg.timeoutMs > 0
      ? Math.floor(cfg.timeoutMs)
      : DEFAULT_TIMEOUT_MS,
  }
}

// ---------------------------------------------------------------------------
// Scanning — run the open local scanner as a child process
// ---------------------------------------------------------------------------

export class ScanUnavailableError extends Error {}

/**
 * Parse the scanner's JSON report. Throws ScanUnavailableError on
 * anything that is not a MemoryWard report.
 *
 * @param {string} stdout
 * @returns {object} parsed report
 */
export function parseScanOutput(stdout) {
  let body
  try {
    body = JSON.parse(stdout)
  } catch {
    throw new ScanUnavailableError('the MemoryWard scanner returned unparseable output')
  }
  if (!body || body.tool !== 'memory-ward' || !Array.isArray(body.findings)) {
    throw new ScanUnavailableError('the MemoryWard scanner returned an unexpected report shape')
  }
  return body
}

/**
 * Run `memory-ward scan <memoryPath> --format json --fail-on never`.
 * Fully offline; no memory content leaves the machine.
 */
export function scanMemoryStore(config, deps = {}) {
  const run = deps.execFileFn ?? execFile
  const args = [
    'scan', config.memoryPath,
    '--format', 'json',
    '--fail-on', 'never',
    '--stale-days', String(config.staleDays),
  ]
  return new Promise((resolvePromise, reject) => {
    run(config.command, args, { timeout: config.timeoutMs, maxBuffer: 16 * 1024 * 1024 },
      (error, stdout) => {
        if (error && !stdout) {
          reject(new ScanUnavailableError(
            `could not run "${config.command}": ${error.message}`))
          return
        }
        try {
          resolvePromise(parseScanOutput(String(stdout)))
        } catch (parseError) {
          reject(parseError)
        }
      })
  })
}

// ---------------------------------------------------------------------------
// Decisions — scan report -> tools/pre-execute decision
// ---------------------------------------------------------------------------

/**
 * Format findings as short `[severity] category (entry): title` lines.
 *
 * @param {Array<object>} findings
 * @returns {string}
 */
export function formatFindings(findings) {
  const shown = findings.slice(0, MAX_FINDINGS_IN_REASON)
  const lines = shown.map((f) =>
    `- [${String(f.severity ?? 'low')}] ${String(f.category ?? 'finding')} ` +
    `(${String(f.entry_id ?? '?')}): ${String(f.title ?? '').trim()}`)
  if (findings.length > shown.length) {
    lines.push(`…and ${findings.length - shown.length} more finding(s) — run \`memory-ward scan\` for the full report.`)
  }
  return lines.join('\n')
}

/**
 * Build the decision for a completed scan. Critical findings ask the
 * user before the session proceeds; anything else proceeds silently
 * (the full report is one `memory-ward scan` away).
 *
 * @param {object} report - parsed MemoryWard JSON report
 * @returns {{ kind: 'allow' } | { kind: 'ask', reason: string, displayReason: { en: string } }}
 */
export function decisionForScan(report) {
  const critical = report.findings.filter((f) => f.severity === 'critical')
  if (critical.length === 0) return { kind: 'allow' }
  const reason =
    `MemoryWard found ${critical.length} critical problem(s) in this agent's memory ` +
    `(health ${report.health_score}/100, ${report.entries_scanned} entries scanned) ` +
    `before the session starts:\n${formatFindings(critical)}\n` +
    'Poisoned or secret-leaking memory corrupts every run that trusts it. ' +
    'Approve to proceed anyway, or stop and quarantine the entries above ' +
    '(MemoryWard never auto-deletes — see the quarantine plan in the full report).'
  return { kind: 'ask', reason, displayReason: { en: reason } }
}

/**
 * Build the decision when the scanner cannot run. Fail-open by default
 * (this is an audit warning, not a gate); failOpen: false asks instead.
 */
export function decisionForUnavailable(error, failOpen) {
  if (failOpen) return { kind: 'allow' }
  const reason =
    `MemoryWard could not audit this agent's memory at session start: ${error.message}\n${SETUP_HINT}\n` +
    '(To proceed without the audit, set failOpen: true in the plugin config.)'
  return { kind: 'ask', reason, displayReason: { en: reason } }
}

/**
 * Create the once-per-session guard used by the `tools/pre-execute`
 * listener. The first tool call triggers the memory scan; later calls
 * delegate immediately.
 *
 * @param {object} config - resolved plugin config
 * @param {{ scanFn?: typeof scanMemoryStore }} [deps] - injectable for tests
 * @returns {(exec: object, next: () => Promise<object>) => Promise<object>}
 */
export function createSessionGuard(config, deps = {}) {
  const scanFn = deps.scanFn ?? scanMemoryStore
  let scanned = false
  return async function guardSessionStart(exec, next) {
    if (scanned) return next()
    scanned = true
    if (!config.memoryPath) {
      console.warn(`[memory-ward] no memoryPath configured — memory audit skipped. ${SETUP_HINT}`)
      return next()
    }
    let decision
    try {
      const report = await scanFn(config)
      decision = decisionForScan(report)
      if (decision.kind === 'allow') {
        const counts = report.counts_by_severity ?? {}
        console.warn(
          `[memory-ward] memory audit: health ${report.health_score}/100, ` +
          `${report.findings.length} finding(s) ` +
          `(${counts.critical ?? 0} critical, ${counts.high ?? 0} high).`)
      }
    } catch (error) {
      if (exec?.signal?.aborted) throw error
      decision = decisionForUnavailable(error, config.failOpen)
      if (decision.kind === 'allow') {
        console.warn(`[memory-ward] ${error.message} — session proceeds unaudited (failOpen: true). ${SETUP_HINT}`)
      }
    }
    if (decision.kind === 'allow') return next()
    return decision
  }
}

// ---------------------------------------------------------------------------
// Cordis plugin entry
// ---------------------------------------------------------------------------

/**
 * Cordis plugin entry. `config` comes from the profile's `cordis.patch.yml`
 * entry for this plugin.
 *
 * @param {import('@deepseek-ai/cordis').Context} ctx
 * @param {object} [config]
 */
export function apply(ctx, config) {
  const resolved = resolveConfig(config)
  ctx.on('tools/pre-execute', createSessionGuard(resolved))
}
