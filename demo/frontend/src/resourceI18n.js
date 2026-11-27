import resourceRecords from './resourceRecords.v1.json' with {type: 'json'}
import staticTexts from './resourceTranslations.v1.json' with {type: 'json'}
import {computed, reactive, unref, watch} from 'vue'
import {locale} from './i18n.js'
import {translateTexts} from './translationLayer.js'

const MAX_CACHE_ENTRIES = 1500
const CACHE_STORAGE_KEY = 'ent205_resource_i18n_v1'
const MAX_BATCH_ITEMS = 50
const MAX_BATCH_CHARS = 12000
const MAX_RESOURCE_CHARS = 4000
const cache = reactive(new Map())
const inFlight = new Map()
const recency = new Map()

function hasChinese(value) { return /[\u3400-\u9fff]/.test(value) }
function trimCache(protect = null) {
  if ([...cache.values()].some(entry => entry.status === 'pending')) return
  while (cache.size > MAX_CACHE_ENTRIES) {
    const candidateKey = [...recency.keys()].find(text => text !== protect && cache.get(text)?.status !== 'pending')
    const candidate = candidateKey == null ? null : [candidateKey, cache.get(candidateKey)]
    if (!candidate) return
    cache.delete(candidate[0])
    recency.delete(candidate[0])
  }
}
function save(text, entry) {
  cache.delete(text)
  cache.set(text, entry)
  recency.delete(text)
  recency.set(text, true)
  trimCache(text)
}
function touch(text) { recency.delete(text); recency.set(text, true) }
function persistReadyCache() {
  try {
    if (typeof localStorage === 'undefined') return
    const entries = [...cache.entries()].filter(([, entry]) => entry.status === 'ready').map(([text, entry]) => [text, entry.translation])
    localStorage.setItem(CACHE_STORAGE_KEY, JSON.stringify(entries.slice(-MAX_CACHE_ENTRIES)))
  } catch { /* persistence is optional when browser storage is unavailable */ }
}
function restoreReadyCache() {
  try {
    if (typeof localStorage === 'undefined') return
    const stored = JSON.parse(localStorage.getItem(CACHE_STORAGE_KEY) || '[]')
    if (!Array.isArray(stored)) return
    for (const pair of stored.slice(-MAX_CACHE_ENTRIES)) {
      if (!Array.isArray(pair) || pair.length !== 2) continue
      const [text, translation] = pair
      if (typeof text !== 'string' || typeof translation !== 'string' || !text || text.length > MAX_RESOURCE_CHARS || !hasChinese(text) || !translation.trim() || hasChinese(translation)) continue
      cache.set(text, {status: 'ready', translation})
      recency.set(text, true)
    }
  } catch { /* malformed or unavailable local storage is ignored */ }
}
restoreReadyCache()

const reverseStaticTexts = new Map()
for (const [source, translated] of Object.entries(staticTexts)) {
  if (!reverseStaticTexts.has(translated)) reverseStaticTexts.set(translated, source)
  else if (reverseStaticTexts.get(translated) !== source) reverseStaticTexts.set(translated, null)
}
export function resourceRecordText(record, key) {
  const value = record?.[key]
  const known = resourceRecords[record?.id || record?.venue_id || record?.hotel_id]
  if (known && (value === known[key] || value === known[key + '_en'])) return known[locale.value === 'en' ? key + '_en' : key] || value
  return resourceText(value)
}
export function resourceText(value) {
  const text = String(value ?? '')
  if (locale.value !== 'en') return reverseStaticTexts.get(text) || text
  if (!text) return text
  if (Object.hasOwn(staticTexts, text)) return staticTexts[text]
  const entry = cache.get(text)
  if (!entry) return text
  touch(text)
  return entry.status === 'ready' ? entry.translation : text
}

export function resourceStatus(value) {
  const text = String(value ?? '')
  if (!text || Object.hasOwn(staticTexts, text)) return 'ready'
  const status = cache.get(text)?.status || 'idle'
  if (status !== 'idle') touch(text)
  return status
}

export async function ensureResourceTexts(values) {
  if (locale.value !== 'en') return {requested: 0, failed: []}
  const unique = [...new Set((values || []).map(value => String(value ?? '')).filter(Boolean))]
  const failed = new Set(unique.filter(text => text.length > MAX_RESOURCE_CHARS))
  for (const text of failed) save(text, {status: 'failed'})

  const missing = unique.filter(text => text.length <= MAX_RESOURCE_CHARS && hasChinese(text) && !Object.hasOwn(staticTexts, text))
  const pending = []
  const fresh = []
  for (const text of missing) {
    const entry = cache.get(text)
    if (entry?.status === 'ready') continue
    if (inFlight.has(text)) pending.push(inFlight.get(text))
    else fresh.push(text)
  }

  const batches = []
  let batch = [], chars = 0
  for (const text of fresh) {
    if (batch.length && (batch.length >= MAX_BATCH_ITEMS || chars + text.length > MAX_BATCH_CHARS)) {
      batches.push(batch); batch = []; chars = 0
    }
    batch.push(text); chars += text.length
  }
  if (batch.length) batches.push(batch)

  for (const group of batches) {
    for (const text of group) save(text, {status: 'pending'})
    const task = (async () => {
      try {
        const translations = await translateTexts(group, 'en', 'output')
        group.forEach((text, index) => {
          const translation = translations[index]
          if (typeof translation === 'string' && translation.trim() && !hasChinese(translation)) save(text, {status: 'ready', translation})
          else { failed.add(text); save(text, {status: 'failed'}) }
        })
      } catch {
        group.forEach(text => { failed.add(text); save(text, {status: 'failed'}) })
      } finally {
        group.forEach(text => inFlight.delete(text))
        persistReadyCache()
      }
    })()
    group.forEach(text => inFlight.set(text, task))
    pending.push(task)
  }
  await Promise.all(pending)
  for (const text of missing) if (cache.get(text)?.status === 'failed') failed.add(text)
  return {requested: missing.length, failed: [...failed]}
}

/**
 * Reactive helper for a computed/ref containing the current page's public resource strings.
 * It only sends values explicitly supplied by the caller; pass names and addresses, never IDs
 * or whole records. On a locale change the displayed text switches back to its canonical value.
 */
export function useResourceTexts(source) {
  const values = computed(() => {
    const raw = unref(typeof source === 'function' ? source() : source)
    return [...new Set((Array.isArray(raw) ? raw : [raw]).map(value => String(value ?? '')).filter(Boolean))]
  })
  const pending = computed(() => locale.value === 'en' && values.value.some(value => ['idle', 'pending'].includes(resourceStatus(value)) && hasChinese(value)))
  const failed = computed(() => locale.value === 'en' && values.value.some(value => resourceStatus(value) === 'failed'))
  const ensure = () => ensureResourceTexts(values.value)
  watch([locale, values], ([language]) => { if (language === 'en') ensure() }, {immediate: true, deep: true})
  return {values, pending, failed, text: resourceText, status: resourceStatus, ensure}
}
