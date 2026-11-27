import {reactive, watch} from 'vue'
import {auth} from './api.js'
import {NAVIGATION_CACHE_TTL_MS, tabStorage} from './navigationCache.js'

const prefix = 'ent205_quick_session:'
const sessions = new Map()

const defaults = () => ({
  form: {activity_date: '', start_time: '', return_time: '', adults: 2, interest: 'either'},
  hotel: null, run: null, choice: null, screen: 'form',
  hotelId: '', venueId: '', checkIn: '', checkOut: '',
})

export function createQuickTripSession({account, storage = tabStorage(), now = Date.now} = {}) {
  const key = prefix + account
  let saved
  try {
    const value = JSON.parse(storage?.getItem(key) || 'null')
    if (value?.account === account && value.expiresAt > now() && typeof value.state?.form?.activity_date === 'string') {
      saved = value
    } else {
      storage?.removeItem(key)
    }
  } catch { /* Storage may be unavailable. */ }

  const state = reactive({...defaults(), ...saved?.state, busy: false, error: ''})
  let expiresAt = saved?.expiresAt ?? (now() + NAVIGATION_CACHE_TTL_MS)
  let disposed = false
  function persist() {
    if (disposed || !account || !state.hotel) return
    expiresAt = now() + NAVIGATION_CACHE_TTL_MS
    const {form, hotel, run, choice, screen, hotelId, venueId, checkIn, checkOut} = state
    try {
      storage?.setItem(key, JSON.stringify({
        account, expiresAt, state: {form, hotel, run, choice, screen, hotelId, venueId, checkIn, checkOut}
      }))
    } catch { /* The in-memory cache still works. */ }
  }
  function dispose() {
    disposed = true
    try { storage?.removeItem(key) } catch { /* Storage is optional. */ }
  }
  return {state, persist, dispose, get expired() { return now() >= expiresAt }}
}

export function getQuickTripSession({hotelId, venueId, checkIn, checkOut} = {}) {
  const identity = auth.user?.id || auth.user?.username
  const account = auth.token ? (identity ? 'user:' + identity : '') : 'guest'
  if (!account) return createQuickTripSession({account})
  let session = sessions.get(account)
  const reset = () => {
    session?.dispose()
    session = createQuickTripSession({account})
    sessions.set(account, session)
  }
  if (!session) {
    session = createQuickTripSession({account})
    sessions.set(account, session)
  }
  const state = session.state
  const bookingChanged = (checkIn && checkIn !== state.checkIn) || (checkOut && checkOut !== state.checkOut)
  if (session.expired || (state.hotelId && hotelId &&
      (state.hotelId !== hotelId || state.venueId !== venueId || bookingChanged))) reset()
  return session
}

watch(() => auth.token, (value, old) => {
  if (!old || old === value) return
  for (const [account, session] of sessions) {
    if (account === 'guest') continue
    session.dispose()
    sessions.delete(account)
  }
  const storage = tabStorage()
  try {
    for (let i = (storage?.length || 0) - 1; i >= 0; i--) {
      const key = storage.key(i)
      if (key?.startsWith(prefix + 'user:')) storage.removeItem(key)
    }
  } catch { /* Storage is optional. */ }
}, {flush: 'sync'})
