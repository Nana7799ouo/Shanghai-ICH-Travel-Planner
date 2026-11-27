export const NAVIGATION_CACHE_TTL_MS = 30 * 60 * 1000

export function tabStorage() {
  try {
    return typeof sessionStorage === 'undefined' ? null : sessionStorage
  } catch {
    return null
  }
}
