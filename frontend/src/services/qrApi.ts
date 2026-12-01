import type { ContentStatus } from '@/types/api'
import { http } from './http'

export type QRResolution = 'active' | 'inactive' | 'unavailable'
export type QRTargetState = 'live' | 'inactive' | 'no_place' | 'place_not_public'

export interface QRResolveOut {
  code: string
  status: QRResolution
  place_slug: string | null
}

export interface QRPlaceRef {
  id: string
  slug: string
  name: string
  status: ContentStatus
}

export interface QRCodeOut {
  id: string
  code: string
  url: string
  label: string | null
  is_active: boolean
  is_demo: boolean
  place: QRPlaceRef | null
  target_state: QRTargetState
  installed_at: string | null
  deactivated_at: string | null
  scan_count: number
  last_scanned_at: string | null
  created_at: string
}

export interface QRListOut {
  base_url: string
  printable: boolean
  items: QRCodeOut[]
}

export interface QRUpdate {
  place_id?: string | null
  label?: string | null
  is_active?: boolean
  installed_at?: string | null
}

export const qrApi = {
  async resolve(code: string): Promise<QRResolveOut> {
    return (await http.get<QRResolveOut>(`/public/qr/${encodeURIComponent(code)}`)).data
  },

  async list(): Promise<QRListOut> {
    return (await http.get<QRListOut>('/admin/qr')).data
  },

  async placeOptions(): Promise<QRPlaceRef[]> {
    return (await http.get<QRPlaceRef[]>('/admin/qr/place-options')).data
  },

  async create(placeId: string | null, label: string | null): Promise<QRCodeOut> {
    return (await http.post<QRCodeOut>('/admin/qr', { place_id: placeId, label })).data
  },

  async update(id: string, changes: QRUpdate): Promise<QRCodeOut> {
    return (await http.patch<QRCodeOut>(`/admin/qr/${id}`, changes)).data
  },

  /** Same-origin URL; the session cookie authorises it (used in <img> and download links). */
  imageUrl(id: string, kind: 'svg' | 'png', download = false): string {
    const base = import.meta.env.VITE_API_BASE_URL ?? '/api'
    const params = new URLSearchParams()
    if (kind === 'png') params.set('scale', '16') // ≈ 700 px: enough for screens and small prints
    if (download) params.set('download', 'true')
    const query = params.toString()
    return `${base}/v1/admin/qr/${id}/image.${kind}${query ? `?${query}` : ''}`
  },
}
