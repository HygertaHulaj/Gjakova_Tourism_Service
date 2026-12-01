import { describe, expect, it } from 'vitest'
import type { PlaceAdminDetail } from '@/types/api'
import { distanceParts, formatDate, groupByWeekday, hhmm, weekdayIn } from './format'
import { detailToForm, emptyForm, formToBody, hoursBody } from './placeForm'

describe('format', () => {
  it('shortens times', () => {
    expect(hhmm('09:30:00')).toBe('09:30')
    expect(hhmm(null)).toBe('')
  })

  it.each([
    [140, 'place.distance', '140'],
    [994, 'place.distance', '990'],
    [1000, 'place.distanceKm', '1.0'],
    [2450, 'place.distanceKm', '2.5'],
  ])('distance %i m', (m, key, n) => {
    expect(distanceParts(m)).toEqual({ key, n })
  })

  it('formats calendar dates without shifting the day', () => {
    expect(formatDate('2026-12-25', 'en')).toBe('25 December 2026')
    expect(formatDate('2026-01-01', 'sq')).toMatch(/2026/)
  })

  it('computes the weekday in the municipality time zone', () => {
    // 23:30 UTC on Sunday is already Monday in Gjakova (UTC+1).
    const sundayLateUtc = new Date('2026-11-15T23:30:00Z')
    expect(weekdayIn('UTC', sundayLateUtc)).toBe(6)
    expect(weekdayIn('Europe/Belgrade', sundayLateUtc)).toBe(0)
  })

  it('groups slots per weekday, sorted, keeping closed days', () => {
    const days = groupByWeekday([
      { weekday: 2, opens_at: '14:00:00' },
      { weekday: 2, opens_at: '09:00:00' },
      { weekday: 0, opens_at: '10:00:00' },
    ])
    expect(days).toHaveLength(7)
    expect(days[2]!.map((s) => s.opens_at)).toEqual(['09:00:00', '14:00:00'])
    expect(days[1]).toEqual([])
  })
})

const detail = {
  slug: 'kulla',
  category_id: 'c1',
  latitude: '42.380300',
  longitude: '20.430800',
  visit_duration_minutes: 45,
  phone: null,
  email: 'info@example.org',
  website: null,
  is_free: false,
  admission_fee: '2.00',
  wheelchair_access: 'limited',
  verification_source: 'Office',
  translations: {
    sq: {
      name: 'Kulla',
      short_description: 'Kullë',
      description: null,
      history: 'Histori',
      address: null,
      price_notes: null,
      accessibility_notes: null,
      opening_notes: null,
    },
  },
} as unknown as PlaceAdminDetail

describe('place form mapping', () => {
  it('round-trips a place and turns blanks into nulls', () => {
    const form = detailToForm(detail)
    expect(form.translations.en.name).toBe('')
    const body = formToBody(form)
    expect(body.email).toBe('info@example.org')
    expect(body.phone).toBeNull()
    expect(body.translations.sq).toMatchObject({ name: 'Kulla', description: null, history: 'Histori' })
    expect(body.translations.en).toBeNull() // update: an empty language is removed
    expect(body.visit_duration_minutes).toBe(45)
  })

  it('omits empty languages when creating', () => {
    const form = emptyForm()
    form.translations.sq.name = '  Ura  '
    form.translations.sq.short_description = 'Urë'
    const body = formToBody(form, { forCreate: true })
    expect(Object.keys(body.translations)).toEqual(['sq'])
    expect(body.translations.sq!.name).toBe('Ura')
    expect(body.slug).toBeNull()
  })

  it('accepts decimal commas and drops the fee for free places', () => {
    const form = detailToForm(detail)
    form.latitude = '42,3803'
    form.admission_fee = '1,50'
    expect(formToBody(form)).toMatchObject({ latitude: '42.3803', admission_fee: '1.50' })
    form.is_free = true
    expect(formToBody(form).admission_fee).toBeNull()
  })

  it('normalises opening hours', () => {
    const body = hoursBody({
      mode: 'regular',
      weekly: [{ weekday: 1, opens_at: '09:00:00', closes_at: '17:00:00', valid_from: '', valid_to: null }],
      exceptions: [{ date: '2026-12-25', is_closed: true, opens_at: '10:00', closes_at: '12:00', note: ' ' }],
    } as never)
    expect(body.weekly[0]).toEqual({
      weekday: 1,
      opens_at: '09:00',
      closes_at: '17:00',
      valid_from: null,
      valid_to: null,
    })
    expect(body.exceptions[0]).toEqual({
      date: '2026-12-25',
      is_closed: true,
      opens_at: null,
      closes_at: null,
      note: null,
    })
    expect(hoursBody({ mode: 'always_open', weekly: body.weekly, exceptions: [] }).weekly).toEqual([])
  })
})
