import { beforeEach, describe, expect, it } from 'vitest'
import { errorMessage } from './errors'
import en from './locales/en.json'
import sq from './locales/sq.json'
import { createAppI18n, currentLocale, isSupportedLocale, preferredLocale, setLocale } from '.'

function keys(obj: object, prefix = ''): string[] {
  return Object.entries(obj).flatMap(([k, v]) =>
    typeof v === 'object' && v !== null ? keys(v, `${prefix}${k}.`) : [`${prefix}${k}`],
  )
}

beforeEach(() => localStorage.clear())

describe('translations', () => {
  it('have the same keys in Albanian and English', () => {
    expect(keys(en).sort()).toEqual(keys(sq).sort())
  })

  it('have no empty strings', () => {
    const values = (obj: object): unknown[] =>
      Object.values(obj).flatMap((v) => (typeof v === 'object' && v !== null ? values(v) : [v]))
    for (const messages of [en, sq]) {
      expect(values(messages).filter((v) => typeof v !== 'string' || !v.trim())).toEqual([])
    }
  })

  it('use no dots inside keys (vue-i18n would read them as nesting)', () => {
    const rawKeys = (obj: object): string[] =>
      Object.entries(obj).flatMap(([k, v]) => [k, ...(typeof v === 'object' && v !== null ? rawKeys(v) : [])])
    expect(rawKeys(en).filter((k) => k.includes('.'))).toEqual([])
  })

  it('default to Albanian', () => {
    const i18n = createAppI18n()
    expect(i18n.global.locale.value).toBe('sq')
    expect(i18n.global.t('app.name')).toBe('Vizito Gjakovën')
  })
})

describe('locale preference', () => {
  it('only accepts supported locales', () => {
    expect(isSupportedLocale('en')).toBe(true)
    expect(isSupportedLocale('de')).toBe(false)
    expect(isSupportedLocale(undefined)).toBe(false)
  })

  it('uses the browser languages when nothing is saved', () => {
    expect(preferredLocale(['de-DE', 'en-GB'])).toBe('en')
    expect(preferredLocale(['sq-AL'])).toBe('sq')
    expect(preferredLocale(['fr'])).toBe('sq')
  })

  it('prefers the saved choice', () => {
    setLocale('en')
    expect(preferredLocale(['sq'])).toBe('en')
    expect(currentLocale()).toBe('en')
    expect(document.documentElement.lang).toBe('en')
    setLocale('sq')
  })
})

describe('error messages', () => {
  it('translate known codes and never show raw unknown codes', () => {
    setLocale('en')
    expect(errorMessage({ code: 'invalid_credentials' })).toBe('Email or password is incorrect.')
    expect(errorMessage({ code: 'something_new' })).toBe('Something unexpected happened. Try again.')
    setLocale('sq')
    expect(errorMessage({ code: 'invalid_credentials' })).toBe('Email-i ose fjalëkalimi është i pasaktë.')
  })
})
