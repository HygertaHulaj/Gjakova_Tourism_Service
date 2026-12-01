import type { AppLocale } from '@/i18n'
import type { VisitorEvent } from './eventsApi'
import { http } from './http'

/** One highlighted object or fact (a catalogued instrument, a venue, a date), with its catalogue page. */
export interface Highlight {
  title: string
  detail: string | null
  pages: string | null
}

export type HeritageSectionKey =
  'history' | 'architecture' | 'exhibitions' | 'crafts' | 'artifacts' | 'textiles' | 'household'

export interface StorySection {
  section: HeritageSectionKey
  /** Language of this section; differs from the page language when only the other version is approved. */
  locale: AppLocale
  title: string
  body: string
  highlights: Highlight[]
  source_label: string
  source_url: string | null
  source_pages: string | null
  approved_at: string | null
}

export interface PlaceHeritage {
  place_slug: string
  sections: StorySection[]
}

export type Timing = 'upcoming' | 'ongoing' | 'past'

export interface FestivalEvent extends VisitorEvent {
  series: string | null
  timing: Timing
}

export interface Festival {
  series: string
  overview: {
    locale: AppLocale
    title: string
    body: string
    highlights: Highlight[]
    source_label: string
    source_url: string | null
    approved_at: string | null
  } | null
  events: FestivalEvent[]
}

export interface FestivalSummary {
  series: string
  title: string
  summary: string
  upcoming_events: number
}

export interface HeritageImportReport {
  place_slug: string | null
  place_ambiguous: boolean
  created: string[]
  linked: string[]
  unchanged: string[]
  kept_changed: string[]
  places_created: string[]
  places_existing: string[]
  places_skipped: string[]
  dry_run: boolean
}

export const heritageApi = {
  async place(lang: AppLocale, slug: string): Promise<PlaceHeritage> {
    return (
      await http.get<PlaceHeritage>(`/public/places/${encodeURIComponent(slug)}/heritage`, {
        params: { lang },
      })
    ).data
  },
  async festivals(lang: AppLocale): Promise<FestivalSummary[]> {
    return (await http.get<FestivalSummary[]>('/public/festivals', { params: { lang } })).data
  },
  async festival(lang: AppLocale, series: string): Promise<Festival> {
    return (await http.get<Festival>(`/public/festivals/${encodeURIComponent(series)}`, { params: { lang } }))
      .data
  },
  async importDrafts(body: {
    scopes: ('places' | 'museum' | 'festival')[]
    place_slug: string | null
    dry_run: boolean
  }): Promise<HeritageImportReport> {
    return (await http.post<HeritageImportReport>('/admin/knowledge/heritage-import', body)).data
  },
}

/** Order of the museum storytelling sections on the visitor page. */
export const COLLECTION_SECTIONS: HeritageSectionKey[] = ['crafts', 'artifacts', 'textiles', 'household']
