import type { CategoryOption, OpeningHoursAdmin, WheelchairAccess } from './api'

export interface OwnerProfile {
  id: string
  email: string
  full_name: string
  phone: string | null
  email_verified_at: string | null
}

export interface OwnerSession {
  user: OwnerProfile
  csrf_token: string
  expires_at: string
}

export interface BusinessText {
  short_description: string
  description: string
  accessibility: string
  services: string
  price_notes: string
}

export interface BusinessPhoto {
  id: string
  credit: string
  rights_confirmed: boolean
}

export interface BusinessDraft {
  name: string
  category_id: string | null
  sq: BusinessText
  en: BusinessText
  address: string
  latitude: number | null
  longitude: number | null
  phone: string
  public_email: string | null
  website: string
  hours: OpeningHoursAdmin
  wheelchair_access: WheelchairAccess
  registration_identifier: string
  owner_declaration: boolean
  photos: BusinessPhoto[]
  primary_photo_id: string | null
}

export type SubmissionStatus = 'draft' | 'submitted' | 'under_review' | 'returned' | 'approved' | 'rejected'

export interface SubmissionSummary {
  id: string
  business_id: string
  status: SubmissionStatus
  revision: number
  submitted_at: string | null
  owner_feedback: string | null
  updated_at: string
}

export interface SubmissionVersion {
  id: string
  revision: number
  created_at: string
  draft: BusinessDraft
}

export interface Submission extends SubmissionSummary {
  draft: BusinessDraft
  history: SubmissionVersion[]
}

export interface BusinessSummary {
  id: string
  name: string
  latest: SubmissionSummary | null
  has_approved_listing?: boolean
}

export interface BusinessDetail extends BusinessSummary {
  submissions: SubmissionSummary[]
  approved: SubmissionVersion | null
}

export interface BusinessOptions {
  categories: CategoryOption[]
  registration_number_required: boolean
  max_image_bytes: number
  max_photos: number
}
