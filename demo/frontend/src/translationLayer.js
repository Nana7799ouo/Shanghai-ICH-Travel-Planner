const MAX_ITEMS = 50
const MAX_TOTAL = 12000
const MAX_ITEM = 4000

export async function translateTexts(texts, target = 'en', purpose = 'output') {
  const input = texts.map(value => String(value ?? ''))
  if (!input.length) return []
  if (input.length > MAX_ITEMS || input.some(text => text.length > MAX_ITEM) || input.reduce((n, s) => n + s.length, 0) > MAX_TOTAL) {
    throw new Error('Translation request exceeds the supported text limit.')
  }
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), 90000)
  let response
  try {
    response = await fetch('/api/i18n/translate', {
      method: 'POST', signal: controller.signal,
      headers: { 'Content-Type': 'application/json', ...authHeaders() },
      body: JSON.stringify({ texts: input, target, purpose }),
    })
  } catch {
    throw new Error('Translation is temporarily unavailable.')
  } finally { clearTimeout(timer) }
  const result = await response.json().catch(() => ({}))
  const translated = result?.data?.texts ?? result?.texts
  if (!response.ok || !Array.isArray(translated) || translated.length !== input.length) {
    throw new Error('Translation is temporarily unavailable.')
  }
  return translated.map((value, index) => typeof value === 'string' ? value : input[index])
}

export async function translateLegacyText(value, language = 'en') {
  const text = String(value ?? '')
  if (text.length > MAX_ITEM) throw new Error('This text is too long to translate.')
  const [translated] = await translateTexts([text], language, 'output')
  return translated
}

function authHeaders() {
  try { const token = localStorage.getItem('ent205_token'); return token ? { Authorization: `Bearer ${token}` } : {} }
  catch { return {} }
}

export function containsEnglish(text) { return /[A-Za-z]/.test(String(text ?? '')) }

const MAX_DISPLAY_TEXTS = 40
const cache = new Map()
const MAX_CACHE_ENTRIES = 256
function cacheSet(key, value) {
  cache.set(key, value)
  while (cache.size > MAX_CACHE_ENTRIES) cache.delete(cache.keys().next().value)
}

function allowedDisplayField(key, paths, depth) {
  const stringPaths = paths.filter(part => typeof part === 'string')
  const parentKey = stringPaths.at(-1)
  if (key === 'title' && depth === 1) return true
  if (key === 'narrative' && depth === 1) return true
  if (parentKey === 'guide_introduction' && key === 'answer') return true
  if (parentKey === 'summary' && ['theme', 'fit_reason'].includes(key)) return true
  if (parentKey === 'dining' && ['name','address','cuisine','description','booking_note'].includes(key)) return true
  if (stringPaths.includes('dining') && parentKey === 'prices' && key === 'label') return true
  if (stringPaths.some(part => ['stop_cards', 'venues'].includes(part)) && ['cultural_intro', 'recommendation_reason', 'learning_takeaway', 'reason', 'description'].includes(key)) return true
  if (stringPaths.includes('activities') && key === 'description') return true
  return false
}
function collectLeaves(value, paths = [], leaves = []) {
  if (!value || typeof value !== 'object') return leaves
  if (Array.isArray(value)) { value.forEach((child, i) => {if(['interests','signature_dishes'].includes(paths.at(-1))&&typeof child==='string')leaves.push({path:[...paths,i],value:child});else collectLeaves(child,[...paths,i],leaves)});return leaves }
  for (const [key, child] of Object.entries(value)) {
    if (allowedDisplayField(key, paths, paths.length + 1) && typeof child === 'string' && child.trim()) leaves.push({ path: [...paths, key], value: child })
    else if (child && typeof child === 'object') collectLeaves(child, [...paths, key], leaves)
  }
  return leaves
}
function setAtPath(root, path, value) { let node = root; for (const key of path.slice(0, -1)) node = node[key]; node[path.at(-1)] = value }

export async function translateDisplayData(canonical, { purpose = 'output', language = 'en' } = {}) {
  if (typeof canonical === 'string' || !canonical || typeof canonical !== 'object') return canonical
  // Translate daily envelopes independently, preserving bounded text requests,
  // numerical values and source ownership even for long trips.
  if (canonical.schema_version === 'trip-v1') {
    const copy = structuredCloneSafe(canonical)
    const header = await translateDisplayData({title:canonical.title}, {purpose, language})
    copy.title = header.title
    for (let i = 0; i < (canonical.days || []).length; i++) {
      if (canonical.days[i]?.proposal) copy.days[i].proposal = await translateDisplayData(canonical.days[i].proposal, {purpose, language})
    }
    const {buildTripDocument} = await import('./tripDocumentPresentation.js')
    copy.document = buildTripDocument(copy)
    return copy
  }
  const leaves = collectLeaves(canonical)
  if (!leaves.length) return structuredCloneSafe(canonical)
  if (leaves.length > MAX_DISPLAY_TEXTS) throw new Error('This plan contains too much text to translate at once.')
  const copy = structuredCloneSafe(canonical)
  const missing = new Map(), cacheKeys = []
  for (const leaf of leaves) {
    const key = `${language}\0${purpose}\0${leaf.value}`
    cacheKeys.push(key)
    if (!cache.has(key) && !missing.has(key)) missing.set(key, { key, value: leaf.value })
  }
  for(const item of missing.values()){
    if(item.value.length<=MAX_ITEM)continue
    const parts=[];let start=0
    while(start<item.value.length){let end=Math.min(start+2500,item.value.length);if(end<item.value.length){const boundary=Math.max(item.value.lastIndexOf('\n',end),item.value.lastIndexOf('。',end),item.value.lastIndexOf('. ',end));if(boundary>start+1000)end=boundary+1}parts.push(item.value.slice(start,end));start=end}
    const translated=[]
    for(const part of parts){const [text]=await translateTexts([part],language,purpose);translated.push(text)}
    cacheSet(item.key,translated.join(''))
  }
  const pending = [...missing.values()].filter(item=>!cache.has(item.key))
  for (let i = 0; i < pending.length;) {
    const group = []; let size=0
    while(i<pending.length&&group.length<MAX_ITEMS&&size+pending[i].value.length<=MAX_TOTAL){size+=pending[i].value.length;group.push(pending[i++])}
    if(!group.length)throw new Error('This field is too long to translate.')
    const translated = await translateTexts(group.map(item => item.value), language, purpose)
    group.forEach((item, j) => cacheSet(item.key, translated[j]))
  }
  leaves.forEach((leaf, i) => setAtPath(copy, leaf.path, cache.get(cacheKeys[i])))
  return copy
}

function structuredCloneSafe(value) {
  if (typeof structuredClone === 'function') {
    try { return structuredClone(value) } catch { /* Vue proxies and other non-cloneable values use JSON serialization below */ }
  }
  return JSON.parse(JSON.stringify(value))
}
