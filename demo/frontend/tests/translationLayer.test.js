import assert from 'node:assert/strict'
import { reactive } from 'vue'

const storage = new Map()
globalThis.localStorage = { getItem: key => storage.get(key) ?? null, setItem: (key, value) => storage.set(key, value), removeItem: key => storage.delete(key) }
const { locale, setLocale, t } = await import('../src/i18n.js')
const { translateTexts, translateDisplayData, translateLegacyText } = await import('../src/translationLayer.js')
const { api } = await import('../src/api.js')

setLocale('zh')
assert.equal(locale.value, 'zh')
assert.equal(t('退出'), '退出')
setLocale('en')
assert.equal(storage.get('ent205_locale'), 'en')
assert.equal(t('退出'), 'Log out')
assert.equal(t('未收录的词'), '未收录的词')
assert.equal(t('沪上非遗'), 'Shanghai Heritage')
assert.equal(t('文化探索与旅行策划'), 'Cultural discovery and trip planning')

const calls = []
globalThis.fetch = async (url, options = {}) => {
  const body = options.body ? JSON.parse(options.body) : undefined
  calls.push({ url, body })
  if (String(url).includes('/i18n/translate')) {
    const translations = body.target === 'zh'
      ? body.texts.map(text => ({ 'Shanghai opera': '沪剧', 'family activities': '亲子活动', 'Shanghai hotel': '上海酒店' }[text] || text))
      : body.texts.map(text => `EN:${text}`)
    return { ok: true, status: 200, json: async () => ({ code: 200, data: { texts: translations, target: body.target } }) }
  }
  return { ok: true, status: 200, json: async () => ({ data: { list: [], total: 0 } }) }
}

const canonical = {
  title: 'Trip plan',
  sections: {
    summary: { theme: 'Shanghai opera', fit_reason: 'A cultural route', conditions: ['Keep this canonical'] },
    trip_conditions: { check_in: '2026-11-04', adults: 3, hotel_id: 'HTL-001', budget_cny: 320 },
    stop_cards: [{ venue_id: 'VEN-01', name: '上海剧场', address: '上海市', cultural_intro: 'A short intro', activities: [{ description: 'Read a source' }], claim_ids: ['CLAIM-1'] }],
  },
  evidence: [{ id: 'SRC-1', url: 'https://example.test/source' }],
}
const display = await translateDisplayData(reactive(canonical))
assert.equal(display.sections.summary.theme, 'EN:Shanghai opera')
assert.equal(display.sections.summary.conditions[0], 'Keep this canonical')
assert.equal(display.sections.trip_conditions.check_in, '2026-11-04')
assert.equal(display.sections.trip_conditions.adults, 3)
assert.equal(display.sections.trip_conditions.hotel_id, 'HTL-001')
assert.equal(display.sections.stop_cards[0].name, '上海剧场')
assert.equal(display.evidence[0].url, canonical.evidence[0].url)
assert.equal(canonical.sections.summary.theme, 'Shanghai opera')

calls.length = 0
await api('/hotels?keywords=Shanghai%20hotel&district=SHA-01&page=1')
assert.equal(calls.length, 1)
assert.match(calls[0].url, /keywords=Shanghai\+hotel/)
assert.match(calls[0].url, /language=en/)
assert.match(calls[0].url, /district=SHA-01/)

calls.length = 0
const plannerBody = { message: 'family activities', requirements: { interests: ['Shanghai opera'], check_in: '2026-11-04', adults: 3, hotel_id: 'HTL-001', budget_cny: 320 } }
await api('/planner/sessions', 'POST', plannerBody)
assert.equal(calls.length, 1)
assert.deepEqual(calls[0].body, {...plannerBody, language:'en'})
assert.deepEqual(plannerBody.requirements.interests, ['Shanghai opera'])

calls.length = 0
const [translatedCitationText] = await translateTexts(['See [DOC-1] for details'], 'en', 'output')
assert.deepEqual(calls[0].body.texts, ['See [DOC-1] for details'])
assert.match(translatedCitationText, /\[DOC-1\]/)
const legacyText = '一份旧策划书'
assert.equal(await translateLegacyText(legacyText), `EN:${legacyText}`)
assert.equal(legacyText, '一份旧策划书')
await assert.rejects(() => translateLegacyText('x'.repeat(4001)), /too long/)

calls.length = 0
await api('/planner/sessions/session-1/confirm', 'POST', { confirm: true, version: 4 })
assert.equal(calls.length, 1)
assert.equal(calls[0].url, '/api/planner/sessions/session-1/confirm')
assert.deepEqual(calls[0].body, { confirm: true, version: 4 })

calls.length=0
const longIntro='A documented cultural story. '.repeat(220)
const detailed={requirements:{interests:['Tea']},sections:{stop_cards:[{cultural_intro:longIntro}]}}
const longDisplay=await translateDisplayData(detailed)
assert.ok(longDisplay.sections.stop_cards[0].cultural_intro.length>4000)
assert.equal(detailed.sections.stop_cards[0].cultural_intro,longIntro)
assert.equal(longDisplay.requirements.interests[0],'EN:Tea')
assert.ok(calls.every(call=>call.body.texts.every(text=>text.length<=4000)&&call.body.texts.join('').length<=12000))
setLocale('zh')
assert.equal(storage.get('ent205_locale'), 'zh')
console.log('translation layer checks passed')
