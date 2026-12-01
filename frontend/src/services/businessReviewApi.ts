import type { Page } from '@/types/api'
import type { BusinessDraft, SubmissionStatus } from '@/types/owner'
import { http } from './http'

export type ReviewAction = 'begin-review' | 'approve' | 'return' | 'reject'
export type PublicationAction = 'suspend' | 'unpublish' | 'restore'
export type PublicationStatus = 'published' | 'unpublished' | 'suspended'
export interface ReviewItem {
  id: string
  business_id: string
  name: string
  category_id: string | null
  status: SubmissionStatus
  revision: number
  submitted_at: string | null
}
export interface Decision {
  id: string
  action: ReviewAction | PublicationAction
  reviewer_id: string
  submission_id: string
  version_id: string
  created_at: string
  publication_status: PublicationStatus
  note: string | null
  verification_reference: string | null
}
export interface Listing {
  id: string
  name: string
  slug: string
  publication_status: PublicationStatus
  revision: number
}
export interface ListingDetail extends Listing {
  approved: BusinessDraft
  requests: ReviewItem[]
  decisions: Decision[]
  allowed_actions: PublicationAction[]
}
export interface ReviewDetail extends ReviewItem {
  proposed: BusinessDraft
  approved: BusinessDraft | null
  changed_fields: string[]
  current_version_id: string
  owner_contact: Record<string, string | null>
  versions: {
    id: string
    revision: number
    submitted_at: string
    draft: BusinessDraft
    owner_contact: Record<string, string | null>
  }[]
  decisions: Decision[]
  duplicates: { name: string; slug: string | null; request_id: string | null; signals: string[] }[]
  listing: Listing | null
  allowed_actions: ReviewAction[]
}
export interface ReviewWrite {
  revision: number
  note: string | null
  conflict_attested: boolean
  verification_reference?: string | null
  visit_duration_minutes?: number | null
}

const requests = '/admin/business-requests'
const listings = '/admin/businesses'
export const businessReviewApi = {
  queue: async (params: { status?: string; category?: string; q?: string; page: number }) =>
    (await http.get<Page<ReviewItem>>(requests, { params })).data,
  counts: async () => (await http.get<Record<string, number>>(requests + '/counts')).data,
  detail: async (id: string) => (await http.get<ReviewDetail>(requests + '/' + id)).data,
  review: async (id: string, action: ReviewAction, body: ReviewWrite) =>
    (await http.post<ReviewDetail>(requests + '/' + id + '/actions/' + action, body)).data,
  image: (id: string, asset: string) =>
    (import.meta.env.VITE_API_BASE_URL ?? '/api') + '/v1' + requests + '/' + id + '/assets/' + asset,
  listings: async (page: number) => (await http.get<Page<Listing>>(listings, { params: { page } })).data,
  listing: async (id: string) => (await http.get<ListingDetail>(listings + '/' + id)).data,
  publication: async (id: string, action: PublicationAction, body: ReviewWrite) =>
    (await http.post<ListingDetail>(listings + '/' + id + '/actions/' + action, body)).data,
}
