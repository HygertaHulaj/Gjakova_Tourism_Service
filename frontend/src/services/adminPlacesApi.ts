import type {
  CategoryOption,
  ContentLocale,
  ContentStatus,
  OpeningHoursAdmin,
  Page,
  PlaceAdminDetail,
  PlaceAdminSummary,
  PlaceWriteBody,
  WorkflowAction,
} from '@/types/api'
import { http } from './http'

export interface MediaUpload {
  file: File
  rightsConfirmed: boolean
  alt: Partial<Record<ContentLocale, string>>
  credit?: string
  license?: string
}

export interface ModelUpload {
  file: File
  rightsConfirmed: boolean
  alt: Partial<Record<ContentLocale, string>>
  caption: Partial<Record<ContentLocale, string>>
  credit?: string
  license?: string
}

export interface MediaPatch {
  alt_text?: Partial<Record<ContentLocale, string>>
  caption?: Partial<Record<ContentLocale, string>>
  credit?: string | null
  license?: string | null
  rights_confirmed?: boolean
  is_primary?: boolean
  sort_order?: number
}

export const adminPlacesApi = {
  async categories(): Promise<CategoryOption[]> {
    return (await http.get<CategoryOption[]>('/admin/categories')).data
  },

  async list(params: { status?: ContentStatus; q?: string; page?: number; size?: number }) {
    return (await http.get<Page<PlaceAdminSummary>>('/admin/places', { params })).data
  },

  async get(id: string): Promise<PlaceAdminDetail> {
    return (await http.get<PlaceAdminDetail>(`/admin/places/${id}`)).data
  },

  async create(body: PlaceWriteBody): Promise<PlaceAdminDetail> {
    return (await http.post<PlaceAdminDetail>('/admin/places', body)).data
  },

  async update(id: string, body: PlaceWriteBody): Promise<PlaceAdminDetail> {
    return (await http.put<PlaceAdminDetail>(`/admin/places/${id}`, body)).data
  },

  async setHours(id: string, hours: OpeningHoursAdmin): Promise<PlaceAdminDetail> {
    return (await http.put<PlaceAdminDetail>(`/admin/places/${id}/hours`, hours)).data
  },

  async transition(id: string, action: WorkflowAction, note?: string): Promise<PlaceAdminDetail> {
    const body = note ? { note } : undefined
    return (await http.post<PlaceAdminDetail>(`/admin/places/${id}/${action}`, body)).data
  },

  async upload(id: string, upload: MediaUpload): Promise<PlaceAdminDetail> {
    const form = new FormData()
    form.append('file', upload.file)
    form.append('rights_confirmed', String(upload.rightsConfirmed))
    if (upload.alt.sq) form.append('alt_sq', upload.alt.sq)
    if (upload.alt.en) form.append('alt_en', upload.alt.en)
    if (upload.credit) form.append('credit', upload.credit)
    if (upload.license) form.append('license', upload.license)
    return (await http.post<PlaceAdminDetail>(`/admin/places/${id}/media`, form, { timeout: 60_000 })).data
  },

  async uploadModel(id: string, upload: ModelUpload): Promise<PlaceAdminDetail> {
    const form = new FormData()
    form.append('file', upload.file)
    form.append('rights_confirmed', String(upload.rightsConfirmed))
    for (const [key, value] of Object.entries({
      alt_sq: upload.alt.sq,
      alt_en: upload.alt.en,
      caption_sq: upload.caption.sq,
      caption_en: upload.caption.en,
      credit: upload.credit,
      license: upload.license,
    })) {
      if (value) form.append(key, value)
    }
    return (await http.post<PlaceAdminDetail>(`/admin/places/${id}/model`, form, { timeout: 120_000 })).data
  },

  async updateMedia(mediaId: string, patch: MediaPatch): Promise<PlaceAdminDetail> {
    return (await http.patch<PlaceAdminDetail>(`/admin/media/${mediaId}`, patch)).data
  },

  async deleteMedia(mediaId: string): Promise<PlaceAdminDetail> {
    return (await http.delete<PlaceAdminDetail>(`/admin/media/${mediaId}`)).data
  },
}
