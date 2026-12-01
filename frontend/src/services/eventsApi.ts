import { http } from './http'

export const eventCategories = [
  'festival',
  'exhibition',
  'museum',
  'tradition',
  'concert',
  'community',
  'workshop',
  'market',
  'seasonal',
] as const
export type EventCategory = (typeof eventCategories)[number]
export interface EventText {
  title: string
  summary: string
  description: string
  accessibility_notes: string | null
}
export interface EventInput {
  category: EventCategory
  start_at: string
  end_at: string
  timezone: string
  venue: string
  parent_event_id: string | null
  place_id: string | null
  latitude: number | null
  longitude: number | null
  organizer: string
  contact: string | null
  accessibility: 'unknown' | 'yes' | 'no' | 'limited'
  free: boolean
  price: string | number | null
  verification_source: string
  attendance: 'fixed' | 'flexible'
  visit_minutes: number | null
  windows: { start_at: string; end_at: string }[]
  translations: Partial<Record<'en' | 'sq', EventText>>
  is_demo: boolean
  /** Festival series slug (e.g. ditet-e-nentorit); links the event to its festival page. */
  series?: string | null
}
export interface EventPhoto {
  id: string
  credit: string
  rights_confirmed: boolean
}
export interface AdminEvent {
  id: string
  slug: string
  status: string
  revision: number
  published_version: number | null
  data: EventInput
  images: EventPhoto[]
  versions: {
    number: number
    titles: Partial<Record<'en' | 'sq', string>>
    approved_at: string | null
    created_at: string
  }[]
  history: {
    id: string
    action: string
    status: string
    note: string | null
    created_at: string
    officer_id: string
  }[]
}
export interface EventSummary {
  id: string
  slug: string
  status: string
  start_at: string
  timezone: string
  titles: Partial<Record<'en' | 'sq', string>>
}
export interface VisitorEvent
  extends
    Pick<
      EventInput,
      | 'category'
      | 'start_at'
      | 'end_at'
      | 'timezone'
      | 'venue'
      | 'organizer'
      | 'contact'
      | 'accessibility'
      | 'free'
      | 'price'
      | 'is_demo'
      | 'attendance'
      | 'visit_minutes'
      | 'windows'
    >,
    EventText {
  slug: string
  place_slug: string | null
  parent_slug: string | null
  latitude: number
  longitude: number
  images: EventPhoto[]
  series?: string | null
}
const admin = '/admin/events'
const visitor = '/public/events'
const base = (import.meta.env.VITE_API_BASE_URL ?? '/api') + '/v1'

export const eventsApi = {
  queue: async (page: number, params: { status?: string; category?: string; q?: string } = {}) =>
    (await http.get<EventSummary[]>(admin, { params: { page, ...params } })).data,
  adminDetail: async (id: string) => (await http.get<AdminEvent>(admin + '/' + id)).data,
  save: async (id: string | undefined, revision: number, data: EventInput) =>
    (
      await (id
        ? http.put<AdminEvent>(admin + '/' + id, { ...data, revision })
        : http.post<AdminEvent>(admin, { ...data, revision }))
    ).data,
  action: async (id: string, revision: number, action: string, note: string) =>
    (await http.post<AdminEvent>(admin + '/' + id + '/actions/' + action, { revision, note: note || null }))
      .data,
  upload: async (event: AdminEvent, file: File, credit: string, rights_confirmed: boolean) =>
    (
      await http.post<AdminEvent>(admin + '/' + event.id + '/assets', file, {
        params: { revision: event.revision, credit, rights_confirmed },
        headers: { 'Content-Type': 'application/octet-stream' },
        timeout: 60_000,
      })
    ).data,
  remove: async (event: AdminEvent, id: string) =>
    (
      await http.delete<AdminEvent>(admin + '/' + event.id + '/assets/' + id, {
        params: { revision: event.revision },
      })
    ).data,
  preview: (event: string, image: string) => base + admin + '/' + event + '/assets/' + image,
  list: async (lang: string, category: string, from: string, to: string, page: number) =>
    (
      await http.get<VisitorEvent[]>(visitor, {
        params: { lang, category: category || undefined, from: from || undefined, to: to || undefined, page },
      })
    ).data,
  detail: async (slug: string, lang: string) =>
    (await http.get<VisitorEvent>(visitor + '/' + encodeURIComponent(slug), { params: { lang } })).data,
  image: (id: string) => base + visitor + '/assets/' + id,
}

export function eventDate(value: string, locale: string, timezone: string): string {
  return new Intl.DateTimeFormat(locale === 'sq' ? 'sq-AL' : 'en-GB', {
    dateStyle: 'medium',
    timeStyle: 'short',
    timeZone: timezone,
  }).format(new Date(value))
}
