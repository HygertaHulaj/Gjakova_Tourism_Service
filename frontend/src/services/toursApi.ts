import type { AppLocale } from '@/i18n'
import { http } from './http'

export interface PublicStopPlace {
  slug: string
  name: string
  short_description: string
  latitude: number
  longitude: number
  thumbnail: string | null
  has_heritage: boolean
  is_demo: boolean
}

export interface PublicStop {
  position: number
  name: string
  location: string | null
  highlights: string | null
  start_minute: number | null
  planned_minutes: number | null
  gap_before_minutes: number
  outside_city: boolean
  place: PublicStopPlace | null
  pending_information: boolean
}

export interface PublicTourSummary {
  slug: string
  title: string
  summary: string
  min_minutes: number | null
  max_minutes: number | null
  stops: number
  available_stops: number
}

export interface PublicTour extends PublicTourSummary {
  locale: AppLocale
  description: string | null
  stop_list: PublicStop[]
  published_at: string | null
}

export interface TourText {
  title: string
  summary: string
  description: string | null
}

export interface TourStopIn {
  place_id: string | null
  name_sq: string
  name_en: string
  location_sq: string | null
  location_en: string | null
  highlights_sq: string | null
  highlights_en: string | null
  start_minute: number | null
  planned_minutes: number | null
  outside_city: boolean
  missing_info: string | null
}

export interface AdminTourStop extends TourStopIn {
  id: string
  position: number
  place_slug: string | null
  place_status: string | null
}

export interface AdminTour {
  id: string
  slug: string
  status: 'draft' | 'in_review' | 'published' | 'archived'
  revision: number
  published_revision: number | null
  has_unpublished_changes: boolean
  min_minutes: number | null
  max_minutes: number | null
  translations: Partial<Record<'sq' | 'en', TourText>>
  stops: AdminTourStop[]
  issues: { code: string; severity: 'blocking' | 'warning'; stop: number | null }[]
  review_note: string | null
  allowed_actions: string[]
  updated_at: string
  published_at: string | null
}

export interface AdminTourSummary {
  id: string
  slug: string
  status: AdminTour['status']
  title: string
  stops: number
  stops_missing_place: number
  has_unpublished_changes: boolean
  updated_at: string
}

export const toursApi = {
  async list(lang: AppLocale): Promise<PublicTourSummary[]> {
    return (await http.get<PublicTourSummary[]>('/public/tours', { params: { lang } })).data
  },
  async get(lang: AppLocale, slug: string): Promise<PublicTour> {
    return (await http.get<PublicTour>(`/public/tours/${encodeURIComponent(slug)}`, { params: { lang } }))
      .data
  },
  async adminList(): Promise<AdminTourSummary[]> {
    return (await http.get<AdminTourSummary[]>('/admin/tours')).data
  },
  async adminGet(id: string): Promise<AdminTour> {
    return (await http.get<AdminTour>(`/admin/tours/${id}`)).data
  },
  async save(
    id: string,
    body: {
      revision: number
      min_minutes: number | null
      max_minutes: number | null
      translations: AdminTour['translations']
      stops: TourStopIn[]
    },
  ): Promise<AdminTour> {
    return (await http.put<AdminTour>(`/admin/tours/${id}`, body)).data
  },
  async act(id: string, action: string, revision: number, note: string | null): Promise<AdminTour> {
    return (await http.post<AdminTour>(`/admin/tours/${id}/${action}`, { revision, note })).data
  },
}

/** "0:15" style offset from the tour start, as in the official schedule. */
export function clockOffset(minutes: number): string {
  return `${Math.floor(minutes / 60)}:${String(minutes % 60).padStart(2, '0')}`
}
