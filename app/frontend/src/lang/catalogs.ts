import { en } from '@/lang/en'
import { fr } from '@/lang/fr'

export const catalogs = { fr, en }
export type Language = keyof typeof catalogs

export const defaultLanguage: Language = 'fr'

export function isLanguage(value: unknown): value is Language {
  return value === 'fr' || value === 'en'
}
