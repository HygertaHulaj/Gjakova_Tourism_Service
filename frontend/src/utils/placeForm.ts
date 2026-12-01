/**
 * Form model for the place editor and its mapping to/from the API.
 * Form fields are plain strings (inputs); the API wants nulls for empty values and numbers where numeric.
 */
import type {
  ContentLocale,
  OpeningHoursAdmin,
  PlaceAdminDetail,
  PlaceTranslation,
  PlaceWriteBody,
  WheelchairAccess,
} from '@/types/api'

export const CONTENT_LOCALES: ContentLocale[] = ['sq', 'en']

export interface TranslationForm {
  name: string
  short_description: string
  description: string
  history: string
  address: string
  price_notes: string
  accessibility_notes: string
  opening_notes: string
}

export interface PlaceForm {
  slug: string
  category_id: string
  latitude: string
  longitude: string
  visit_duration_minutes: string
  phone: string
  email: string
  website: string
  is_free: boolean
  admission_fee: string
  wheelchair_access: WheelchairAccess
  verification_source: string
  translations: Record<ContentLocale, TranslationForm>
}

const TEXT_FIELDS: (keyof TranslationForm)[] = [
  'name',
  'short_description',
  'description',
  'history',
  'address',
  'price_notes',
  'accessibility_notes',
  'opening_notes',
]

export function emptyTranslation(): TranslationForm {
  return Object.fromEntries(TEXT_FIELDS.map((f) => [f, ''])) as unknown as TranslationForm
}

export function emptyForm(): PlaceForm {
  return {
    slug: '',
    category_id: '',
    latitude: '',
    longitude: '',
    visit_duration_minutes: '45',
    phone: '',
    email: '',
    website: '',
    is_free: false,
    admission_fee: '',
    wheelchair_access: 'unknown',
    verification_source: '',
    translations: { sq: emptyTranslation(), en: emptyTranslation() },
  }
}

export function detailToForm(detail: PlaceAdminDetail): PlaceForm {
  const translations = { sq: emptyTranslation(), en: emptyTranslation() }
  for (const locale of CONTENT_LOCALES) {
    const source = detail.translations[locale]
    if (source) for (const f of TEXT_FIELDS) translations[locale][f] = source[f] ?? ''
  }
  return {
    slug: detail.slug,
    category_id: detail.category_id,
    latitude: String(detail.latitude),
    longitude: String(detail.longitude),
    visit_duration_minutes: String(detail.visit_duration_minutes),
    phone: detail.phone ?? '',
    email: detail.email ?? '',
    website: detail.website ?? '',
    is_free: detail.is_free,
    admission_fee: detail.admission_fee ?? '',
    wheelchair_access: detail.wheelchair_access,
    verification_source: detail.verification_source ?? '',
    translations,
  }
}

const orNull = (value: string): string | null => (value.trim() ? value.trim() : null)

/** A language is sent only if its name was filled in; otherwise it is left out (create) or removed (update). */
function translationBody(text: TranslationForm): PlaceTranslation | null {
  if (!text.name.trim()) return null
  return {
    name: text.name.trim(),
    short_description: text.short_description.trim(),
    description: orNull(text.description),
    history: orNull(text.history),
    address: orNull(text.address),
    price_notes: orNull(text.price_notes),
    accessibility_notes: orNull(text.accessibility_notes),
    opening_notes: orNull(text.opening_notes),
  }
}

export function formToBody(form: PlaceForm, { forCreate = false } = {}): PlaceWriteBody {
  const translations: PlaceWriteBody['translations'] = {}
  for (const locale of CONTENT_LOCALES) {
    const body = translationBody(form.translations[locale])
    if (body || !forCreate) translations[locale] = body
  }
  return {
    slug: orNull(form.slug),
    category_id: form.category_id,
    latitude: form.latitude.trim().replace(',', '.'),
    longitude: form.longitude.trim().replace(',', '.'),
    visit_duration_minutes: Number(form.visit_duration_minutes),
    phone: orNull(form.phone),
    email: orNull(form.email),
    website: orNull(form.website),
    is_free: form.is_free,
    admission_fee: form.is_free ? null : orNull(form.admission_fee.replace(',', '.')),
    wheelchair_access: form.wheelchair_access,
    verification_source: orNull(form.verification_source),
    translations,
  }
}

/** Opening hours as edited (HH:MM) → API body (the API accepts HH:MM). Exceptions keep times only when open. */
export function hoursBody(hours: OpeningHoursAdmin): OpeningHoursAdmin {
  return {
    mode: hours.mode,
    weekly:
      hours.mode === 'regular'
        ? hours.weekly.map((s) => ({
            weekday: Number(s.weekday),
            opens_at: s.opens_at.slice(0, 5),
            closes_at: s.closes_at.slice(0, 5),
            valid_from: s.valid_from || null,
            valid_to: s.valid_to || null,
          }))
        : [],
    exceptions: hours.exceptions.map((e) => ({
      date: e.date,
      is_closed: e.is_closed,
      opens_at: e.is_closed ? null : (e.opens_at?.slice(0, 5) ?? null),
      closes_at: e.is_closed ? null : (e.closes_at?.slice(0, 5) ?? null),
      note: e.note?.trim() || null,
    })),
  }
}
