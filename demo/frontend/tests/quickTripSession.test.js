import assert from 'node:assert/strict'
import {auth, logout} from '../src/api.js'
import {NAVIGATION_CACHE_TTL_MS} from '../src/navigationCache.js'
import {createQuickTripSession, getQuickTripSession} from '../src/quickTripSession.js'

const values = new Map()
const storage = {
  getItem: key => values.get(key) ?? null,
  setItem: (key, value) => values.set(key, value),
  removeItem: key => values.delete(key),
  get length() { return values.size },
  key: index => [...values.keys()][index],
}
globalThis.sessionStorage = storage
let time = 10_000
const options = {account: 'user:17', storage, now: () => time}
const original = createQuickTripSession(options)
Object.assign(original.state, {
  hotel: {id: 'H1'}, hotelId: 'H1', form: {activity_date: '2026-11-18', adults: 3},
  run: {cards: [{venue: {id: 'V1'}}, {venue: {id: 'V2'}}]}, choice: 1, busy: true,
})
original.persist()
time += NAVIGATION_CACHE_TTL_MS - 1
const restored = createQuickTripSession(options)
assert.equal(restored.state.run.cards[restored.state.choice].venue.id, 'V2')
assert.equal(restored.state.form.adults, 3)
assert.equal(restored.state.busy, false)
assert.equal(createQuickTripSession({...options, account: 'user:18'}).state.run, null)
time += 1
assert.equal(createQuickTripSession(options).state.run, null)

auth.token = 'test-account-17'
auth.user = {id: 17}
const first = getQuickTripSession({hotelId:'H1', venueId:''})
Object.assign(first.state, {hotel: {id:'H1'}, hotelId:'H1', run:{cards:[{}]}})
first.persist()
assert.equal(getQuickTripSession().state.run.cards.length, 1)
assert.equal(getQuickTripSession({hotelId:'H2', venueId:''}).state.run, null)
first.persist() // A response from a retired view must not restore its former cache.
assert.equal(getQuickTripSession().state.run, null)
logout()
assert.equal(getQuickTripSession().state.run, null)
assert.equal(storage.length, 0)
console.log('Quick trip cache: scoped restoration, expiry, reload during a request, and logout passed.')
