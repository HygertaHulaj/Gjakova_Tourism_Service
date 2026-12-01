import type { AppLocale } from '@/i18n'
import type {
  AssistantOut,
  Category,
  Features,
  LocationKind,
  MapMarker,
  Page,
  PlaceDetail,
  PlaceSummary,
  PlanNarrativeOut,
  PlanOut,
  PlanRequest,
} from '@/types/api'
import { http } from './http'

export interface PlaceQuery {
  kind?: LocationKind
  category?: string
  q?: string
  page?: number
  size?: number
}

export const publicApi = {
  async categories(lang: AppLocale, kind?: LocationKind): Promise<Category[]> {
    const { data } = await http.get<Category[]>('/public/categories', { params: { lang, kind } })
    return data
  },

  async places(lang: AppLocale, query: PlaceQuery = {}): Promise<Page<PlaceSummary>> {
    const { data } = await http.get<Page<PlaceSummary>>('/public/places', { params: { lang, ...query } })
    return data
  },

  async map(lang: AppLocale, category?: string, kind?: LocationKind): Promise<MapMarker[]> {
    const { data } = await http.get<MapMarker[]>('/public/map', {
      params: { lang, category, kind },
    })
    return data
  },

  async plan(lang: AppLocale, request: PlanRequest): Promise<PlanOut> {
    const { data } = await http.post<PlanOut>('/public/plan', request, { params: { lang } })
    return data
  },

  async features(): Promise<Features> {
    return (await http.get<Features>('/public/features')).data
  },

  async planNarrative(lang: AppLocale, request: PlanRequest): Promise<PlanNarrativeOut> {
    const { data } = await http.post<PlanNarrativeOut>('/public/plan/narrative', request, {
      params: { lang },
      timeout: 90_000, // the AI may take a while; the plan itself is already on screen
    })
    return data
  },

  async ask(lang: AppLocale, question: string): Promise<AssistantOut> {
    const { data } = await http.post<AssistantOut>('/public/assistant', { question }, { params: { lang } })
    return data
  },

  async place(lang: AppLocale, slug: string): Promise<PlaceDetail> {
    const { data } = await http.get<PlaceDetail>(`/public/places/${encodeURIComponent(slug)}`, {
      params: { lang },
    })
    return data
  },
}
