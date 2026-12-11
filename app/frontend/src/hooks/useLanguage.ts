import { useSyncExternalStore } from 'react'
import { catalogs } from '@/lang/catalogs'
import { getLanguage, setLanguage, subscribeToLanguage } from '@/store/languageStore'

export function useLanguage() {
  const language = useSyncExternalStore(subscribeToLanguage, getLanguage)
  return { language, messages: catalogs[language], setLanguage }
}
