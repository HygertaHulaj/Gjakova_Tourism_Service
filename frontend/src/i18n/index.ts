/**
 * Interface translations (vue-i18n, Composition API mode).
 *
 * Keys are semantic (`home.title`), never English sentences, so rewording English does not break Albanian.
 * Albanian is the default; English is the fallback. Tourism *content* (place names, descriptions) is not
 * translated here: it comes from the API in the requested language.
 *
 * Public pages take the language from the URL (/sq/..., /en/...; ADR-6). The admin area has no language prefix
 * and uses the visitor's saved preference. Either way, `setLocale` keeps i18n, <html lang> and the saved
 * preference in sync.
 */
import { createI18n } from 'vue-i18n'
import en from './locales/en.json'
import sq from './locales/sq.json'

export const SUPPORTED_LOCALES = ['sq', 'en'] as const
export type AppLocale = (typeof SUPPORTED_LOCALES)[number]
export const DEFAULT_LOCALE: AppLocale = 'sq'
const STORAGE_KEY = 'stacknova.locale'

export type MessageSchema = typeof sq

export function isSupportedLocale(value: unknown): value is AppLocale {
  return typeof value === 'string' && (SUPPORTED_LOCALES as readonly string[]).includes(value)
}

function readStored(): string | null {
  try {
    return localStorage.getItem(STORAGE_KEY)
  } catch {
    return null // storage can be blocked (private mode, strict settings)
  }
}

/** Saved choice, then the browser's languages, then Albanian. */
export function preferredLocale(
  languages: readonly string[] = globalThis.navigator?.languages ?? [],
): AppLocale {
  const stored = readStored()
  if (isSupportedLocale(stored)) return stored
  for (const language of languages) {
    const primary = language.toLowerCase().split('-')[0]
    if (isSupportedLocale(primary)) return primary
  }
  return DEFAULT_LOCALE
}

export function createAppI18n(locale: AppLocale = DEFAULT_LOCALE) {
  const messages: Record<AppLocale, MessageSchema> = { sq, en }
  return createI18n({ legacy: false, locale, fallbackLocale: 'en', messages })
}

/** The application's single i18n instance (also used outside components: router, API error messages). */
export const i18n = createAppI18n(preferredLocale())

export function currentLocale(): AppLocale {
  return i18n.global.locale.value as AppLocale
}

export function setLocale(locale: AppLocale): void {
  i18n.global.locale.value = locale
  if (typeof document !== 'undefined') document.documentElement.lang = locale
  try {
    localStorage.setItem(STORAGE_KEY, locale)
  } catch {
    /* preference simply isn't remembered */
  }
}
