import {auth} from './api.js'
import {locale} from './i18n.js'

const VISITOR_KEY = 'ent205_analytics_visitor'
const VISIT_KEY = 'ent205_analytics_visit'
const VISIT_TIMEOUT = 30 * 60 * 1000
const ENDPOINT = '/api/analytics/events'
const pages = new Map([
  ['/', 'landing'], ['/login', 'login'], ['/planner', 'planner'], ['/guide', 'guide'],
  ['/hotels', 'hotels'], ['/venues', 'venues'], ['/plans', 'plans'], ['/profile', 'profile'],
  ['/admin/hotels', 'admin_hotels'], ['/admin/venues', 'admin_venues'],
  ['/admin/plans', 'admin_plans'], ['/admin/users', 'admin_users'],
])
const queue = []
let visitorId
let visit
let timer
let sending = false

function uuid() {
  if (globalThis.crypto?.randomUUID) return globalThis.crypto.randomUUID()
  const bytes = globalThis.crypto.getRandomValues(new Uint8Array(16))
  bytes[6] = (bytes[6] & 15) | 64
  bytes[8] = (bytes[8] & 63) | 128
  const hex = Array.from(bytes, byte => byte.toString(16).padStart(2, '0')).join('')
  return [hex.slice(0, 8), hex.slice(8, 12), hex.slice(12, 16), hex.slice(16, 20), hex.slice(20)].join('-')
}

function readStorage(area, key) {
  try { return globalThis[area]?.getItem(key) } catch { return null }
}

function writeStorage(area, key, value) {
  try { globalThis[area]?.setItem(key, value) } catch { /* Use in-memory IDs. */ }
}

const validId = id => typeof id === 'string' && /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(id)

function context() {
  if (!visitorId) {
    const saved = readStorage('localStorage', VISITOR_KEY)
    visitorId = validId(saved) ? saved : uuid()
    writeStorage('localStorage', VISITOR_KEY, visitorId)
  }
  if (!visit) {
    try { visit = JSON.parse(readStorage('sessionStorage', VISIT_KEY)) } catch { visit = null }
  }
  const now = Date.now()
  if (!validId(visit?.id) || !Number.isFinite(visit?.last) || now < visit.last || now - visit.last >= VISIT_TIMEOUT) {
    visit = {id: uuid(), last: now}
  }
  visit.last = now
  writeStorage('sessionStorage', VISIT_KEY, JSON.stringify(visit))
  return {
    visitor_id: visitorId,
    visit_id: visit.id,
    device: globalThis.matchMedia?.('(max-width:900px)').matches ? 'mobile' : 'desktop',
    language: locale.value === 'en' ? 'en' : 'zh',
  }
}

export function resetAnalyticsVisit() {
  visit = null
  writeStorage('sessionStorage', VISIT_KEY, '')
}

export function pageFor(path) {
  return typeof path === 'string' ? pages.get(path.split(/[?#]/, 1)[0].replace(/\/$/, '') || '/') : undefined
}

function schedule(delay = 350) {
  if (timer === undefined) timer = setTimeout(() => { timer = undefined; void flush() }, delay)
}

function requestBatch(items) {
  return fetch(ENDPOINT, {
    method: 'POST',
    headers: {'Content-Type': 'application/json', ...(items[0].token ? {Authorization: 'Bearer ' + items[0].token} : {})},
    body: JSON.stringify({events: items.map(item => item.event)}),
    keepalive: true,
  })
}

function takeBatch() {
  const token = queue[0].token
  const firstDifferent = queue.findIndex(item => item.token !== token)
  return queue.splice(0, firstDifferent === -1 ? 20 : Math.min(firstDifferent, 20))
}

async function flush() {
  if (sending || !queue.length) return
  sending = true
  const batch = takeBatch()
  let retry = false
  try {
    const response = await requestBatch(batch)
    retry = response.status >= 500 || response.status === 429
  } catch {
    retry = true
  } finally {
    sending = false
    if (retry && batch[0].attempts < 2) {
      for (const item of batch) item.attempts += 1
      queue.unshift(...batch)
      queue.length = Math.min(queue.length, 100)
    }
    if (queue.length) schedule(retry ? 2000 : 0)
  }
}

export function startAnalytics() {
  const flushPending = () => {
    // keepalive lets pending batches finish during a navigation or page close.
    while (queue.length) void requestBatch(takeBatch()).catch(() => {})
  }
  window.addEventListener('pagehide', flushPending)
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'hidden') flushPending()
  })
}

export function track(name, page, fields = {}, operation) {
  if (typeof window === 'undefined' || !page) return
  try {
    const event = {
      ...(operation?.context ?? context()),
      event_id: uuid(),
      operation_id: operation?.id,
      occurred_ms: Date.now(),
      name,
      page,
      outcome: fields.outcome,
      target: fields.target,
      duration_ms: fields.duration_ms,
    }
    if (queue.length === 100) queue.shift()
    queue.push({event, token: operation?.token ?? auth.token, attempts: 0})
    schedule()
  } catch { /* Analytics must never interrupt the product. */ }
}

export function beginOperation(name, page, fields) {
  let operation
  try {
    operation = {id: uuid(), context: context(), token: auth.token, started: performance.now()}
  } catch { return undefined }
  track(name, page, fields, operation)
  return operation
}

export function operationHeaders(operation) {
  if (!operation) return undefined
  const {visitor_id, visit_id, device, language} = operation.context
  return {
    'X-Analytics-Operation': operation.id,
    'X-Analytics-Request': uuid(),
    'X-Analytics-Visitor': visitor_id,
    'X-Analytics-Visit': visit_id,
    'X-Analytics-Device': device,
    'X-Analytics-Language': language,
  }
}

export function elapsed(operation) {
  return operation ? Math.min(3_600_000, Math.round(performance.now() - operation.started)) : undefined
}

export function errorOutcome(error) {
  if (error?.status >= 400 && error.status < 500) return 'rejected'
  if (error?.kind === 'timeout' || error?.kind === 'network') return error.kind
  return 'error'
}
