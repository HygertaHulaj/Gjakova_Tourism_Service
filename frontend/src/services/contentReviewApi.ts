import { http } from './http'

/** Staff-only register of received municipal material and the review items it raised. */
export interface ContentSourceRow {
  id: string
  kind: 'document' | 'photo' | 'link'
  title: string
  filename: string | null
  sha256: string | null
  provider: string
  received_on: string | null
  rights_status: 'unreviewed' | 'permitted' | 'restricted'
  notes: string | null
}

export interface ReviewItem {
  id: string
  kind: 'discrepancy' | 'proposal' | 'missing' | 'duplicate' | 'translation'
  field: string | null
  message: string
  current_value: string | null
  proposed_value: string | null
  status: 'open' | 'resolved' | 'dismissed'
  place_id: string | null
  place_slug: string | null
  place_name: string | null
  source_title: string | null
  resolution_note: string | null
  resolved_at: string | null
  created_at: string
}

export const contentReviewApi = {
  async overview(status?: ReviewItem['status']) {
    return (
      await http.get<{ sources: ContentSourceRow[]; items: ReviewItem[] }>('/admin/content-review', {
        params: { status },
      })
    ).data
  },
  async act(id: string, action: 'resolve' | 'dismiss' | 'reopen', note: string | null) {
    return (await http.post<ReviewItem>(`/admin/content-review/${id}`, { action, note })).data
  },
}
