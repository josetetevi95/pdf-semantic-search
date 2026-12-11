import { defaultLanguage, isLanguage, type Language } from '@/lang/catalogs'

const storageKey = 'datapolitics.language'
const listeners = new Set<() => void>()

function readLanguage(): Language {
  if (typeof window === 'undefined') return defaultLanguage

  try {
    const stored = window.localStorage.getItem(storageKey)
    if (isLanguage(stored)) return stored
  } catch {
    // Browser language preferences still apply when storage is unavailable.
  }

  const { language, languages } = window.navigator
  const preferences = languages?.length ? languages : [language]
  for (const locale of preferences) {
    const [code] = locale.toLowerCase().split('-')
    if (isLanguage(code)) return code
  }
  return defaultLanguage
}

let language = readLanguage()

function updateLanguage(next: Language) {
  if (next === language) return
  language = next
  listeners.forEach(notify => notify())
}

function syncLanguage(event: StorageEvent) {
  if (event.key === storageKey || event.key === null) updateLanguage(readLanguage())
}

export function getLanguage() {
  return language
}

export function setLanguage(next: Language) {
  try {
    window.localStorage.setItem(storageKey, next)
  } catch {
    // The preference remains available for the current page.
  }
  updateLanguage(next)
}

export function subscribeToLanguage(notify: () => void) {
  listeners.add(notify)
  if (listeners.size === 1) window.addEventListener('storage', syncLanguage)

  return () => {
    listeners.delete(notify)
    if (listeners.size === 0) window.removeEventListener('storage', syncLanguage)
  }
}
