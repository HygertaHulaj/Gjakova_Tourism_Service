/** Maps API error codes to translated messages. Unknown codes fall back to a generic message, never raw text. */
import type { ApiError } from '@/services/http'
import { i18n } from '.'

export function errorMessage(error: Pick<ApiError, 'code'>): string {
  const key = `errors.code.${error.code}`
  return i18n.global.te(key) ? i18n.global.t(key) : i18n.global.t('errors.code.unknown')
}

export function passwordProblems(error: Pick<ApiError, 'code' | 'details'>): string[] {
  if (error.code !== 'weak_password' || !Array.isArray(error.details)) return []
  const rules = new Map([
    ['Do not start or end with spaces.', 'spaces'],
    ['Do not include your email address.', 'email'],
    ['Use more varied characters.', 'variety'],
  ])
  return error.details.flatMap((problem: unknown) => {
    if (typeof problem !== 'string') return []
    const minimum = /^Use at least (\d+) characters\.$/.exec(problem)
    if (minimum) return [i18n.global.t('ux.passwordMinimum', { length: minimum[1] })]
    const rule = /^Use at most \d+ bytes\.$/.test(problem) ? 'shorter' : rules.get(problem)
    return rule ? [i18n.global.t('ux.passwordRule.' + rule)] : []
  })
}
