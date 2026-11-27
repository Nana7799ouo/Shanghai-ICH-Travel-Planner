import assert from 'node:assert/strict'
import {partialTripPreview} from '../src/tripPreview.js'
const session={kind:'multi_day',language:'en',requirements:{hotel_id:'H'},days:[{activity_date:'2026-11-08',state:{status:'awaiting_confirmation',proposal:{hotel:{id:'H'},hotel_price:{rooms:[]}}}},{activity_date:'2026-11-09',state:{status:'insufficient_evidence',proposal:null}}]}
const original=JSON.stringify(session),preview=partialTripPreview(session)
assert.equal(preview.partial,true)
assert.deepEqual(preview.days.map(day=>day.activity_date),['2026-11-08'])
assert.deepEqual(preview.missing_dates,['2026-11-09'])
assert.equal(JSON.stringify(session),original)
assert.equal(partialTripPreview({...session,proposal:{schema_version:'trip-v1'}}),null)
assert.equal(partialTripPreview({...session,days:[]}),null)
console.log('Incomplete dates remain explicit in one consolidated read-only preview.')
