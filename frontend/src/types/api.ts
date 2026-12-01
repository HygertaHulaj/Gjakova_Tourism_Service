/** Types mirroring the backend's response schemas (backend/app/schemas). Keep in sync with docs/API.md. */

export interface Page<T> {
  items: T[]
  total: number
  page: number
  size: number
  pages: number
}

export interface ApiErrorBody {
  error?: { code?: string; message?: string; details?: unknown; request_id?: string }
}

// --- public ---------------------------------------------------------------------------------------------------

export type WheelchairAccess = 'yes' | 'limited' | 'no' | 'unknown'
export type OpeningHoursMode = 'regular' | 'always_open' | 'open_access' | 'by_appointment' | 'unknown'

export interface CategoryRef {
  slug: string
  name: string
}

export interface Category extends CategoryRef {
  icon: string | null
  place_count: number
}

export type LocationKind = 'attraction' | 'business'

export interface PlaceSummary {
  kind?: LocationKind
  slug: string
  locale: string
  name: string
  short_description: string
  category: CategoryRef
  latitude: number
  longitude: number
  visit_duration_minutes: number
  is_free: boolean
  admission_fee: string | null // decimal string
  currency: string
  wheelchair_access: WheelchairAccess
  is_demo: boolean
  image: ImageOut | null
  has_model_3d: boolean
}

export interface Model3DOut {
  url: string
  size_bytes: number
  alt: string
  caption: string | null
  credit: string | null
  is_placeholder: boolean
}

export interface ImageOut {
  urls: { sm: string; md: string; lg: string }
  width: number | null
  height: number | null
  alt: string
  caption: string | null
  credit: string | null
}

export interface WeeklyHours {
  weekday: number // 0 = Monday
  opens_at: string // HH:MM:SS
  closes_at: string
}

export interface HoursException {
  date: string // YYYY-MM-DD
  is_closed: boolean
  opens_at: string | null
  closes_at: string | null
  note: string | null
}

export interface MapMarker {
  kind?: LocationKind
  slug: string
  name: string
  short_description: string
  category: CategoryRef
  category_icon: string | null
  latitude: number
  longitude: number
  visit_duration_minutes: number
  is_free: boolean
  wheelchair_access: WheelchairAccess
  is_demo: boolean
  thumbnail: string | null
  thumbnail_alt: string
  has_model_3d?: boolean
  /** Approved heritage storytelling sections exist (museum / landmark story page). */
  has_heritage?: boolean
}

export interface NearbyPlace {
  kind?: LocationKind
  slug: string
  name: string
  category: CategoryRef
  distance_meters: number
  image: ImageOut | null
}

export interface PlaceDetail extends PlaceSummary {
  services?: string | null
  description: string | null
  history: string | null
  address: string | null
  price_notes: string | null
  accessibility_notes: string | null
  phone: string | null
  email: string | null
  website: string | null
  opening_hours: {
    mode: OpeningHoursMode
    timezone: string
    weekly: WeeklyHours[]
    exceptions: HoursException[]
    notes: string | null
  }
  images: ImageOut[]
  model_3d: Model3DOut | null
  nearby: NearbyPlace[]
  has_heritage?: boolean
  verified_at: string | null
  updated_at: string
}

// --- admin: places (Phase 6) ------------------------------------------------------------------------------------

export type ContentStatus = 'draft' | 'in_review' | 'published' | 'archived'
export type WorkflowAction = 'submit' | 'approve' | 'reject' | 'unpublish' | 'archive' | 'restore'
export type ContentLocale = 'sq' | 'en'

export interface CategoryOption {
  id: string
  slug: string
  name_sq: string
  name_en: string
}

export interface PlaceTranslation {
  name: string
  short_description: string
  description: string | null
  history: string | null
  address: string | null
  price_notes: string | null
  accessibility_notes: string | null
  opening_notes: string | null
}

export interface Issue {
  code: string
  severity: 'blocking' | 'warning'
  locale: string | null
}

export interface MediaAdmin {
  id: string
  kind: string
  urls: { sm?: string; md?: string; lg?: string; model?: string }
  size_bytes: number
  width: number | null
  height: number | null
  is_primary: boolean
  sort_order: number
  alt_text: Partial<Record<ContentLocale, string>>
  caption: Partial<Record<ContentLocale, string>>
  credit: string | null
  license: string | null
  rights_confirmed: boolean
  original_filename: string | null
  is_demo: boolean
}

export interface WeeklyHoursAdmin extends WeeklyHours {
  valid_from: string | null
  valid_to: string | null
}

export interface OpeningHoursAdmin {
  mode: OpeningHoursMode
  weekly: WeeklyHoursAdmin[]
  exceptions: HoursException[]
}

export interface PersonRef {
  id: string
  full_name: string
}

export interface PlaceAdminSummary {
  id: string
  slug: string
  name: string
  category: string
  status: ContentStatus
  is_demo: boolean
  has_photo: boolean
  updated_at: string
  submitted_at: string | null
  published_at: string | null
}

export interface PlaceCoreFields {
  category_id: string
  latitude: string
  longitude: string
  visit_duration_minutes: number
  phone: string | null
  email: string | null
  website: string | null
  is_free: boolean
  admission_fee: string | null
  wheelchair_access: WheelchairAccess
  verification_source: string | null
}

export interface PlaceAdminDetail extends PlaceCoreFields {
  id: string
  slug: string
  slug_locked: boolean
  currency: string
  verified_at: string | null
  status: ContentStatus
  is_demo: boolean
  review_note: string | null
  submitted_at: string | null
  submitted_by: PersonRef | null
  approved_at: string | null
  approved_by: PersonRef | null
  published_at: string | null
  created_at: string
  updated_at: string
  translations: Partial<Record<ContentLocale, PlaceTranslation>>
  opening_hours: OpeningHoursAdmin
  media: MediaAdmin[]
  issues: Issue[]
  editable: boolean
  media_editable: boolean
  allowed_actions: WorkflowAction[]
}

export interface PlaceWriteBody extends PlaceCoreFields {
  slug: string | null
  translations: Partial<Record<ContentLocale, PlaceTranslation | null>>
}

// --- admin ----------------------------------------------------------------------------------------------------

export type RoleCode = 'admin' | 'editor' | 'approver'

export interface StaffUser {
  id: string
  email: string
  full_name: string
  roles: RoleCode[]
  permissions: string[]
  must_change_password: boolean
}

export interface StaffSession {
  user: StaffUser
  csrf_token: string
  expires_at: string
}

// --- trip planner (Phase 10) -----------------------------------------------------------------------------------

export type Pace = 'relaxed' | 'normal' | 'quick'
export type PlanStart =
  | { type: 'centre' }
  | { type: 'location'; latitude: number; longitude: number }
  | { type: 'place'; slug: string }

export interface PlanRequest {
  minutes: number
  categories: string[]
  start: PlanStart
  start_at: string | null
  pace: Pace
  mode: 'walking'
  wheelchair: boolean
  include_events?: boolean
  event_categories?: string[]
  /** Stops saved with "Add to itinerary": tried first by the planner. */
  places?: string[]
  events?: string[]
}

interface ScheduledStop {
  order: number
  /** routed: measured along mapped walkable ways (OpenStreetMap); estimated: straight-line estimate. */
  travel: { minutes: number; meters: number; estimated: boolean; routed?: boolean }
  arrive_at: string
  wait_minutes: number
  visit_start_at: string
  depart_at: string
  visit_minutes: number
  closes_at: string
}

export interface PlacePlanStop extends ScheduledStop {
  type?: 'place'
  id?: string
  place: {
    slug: string
    name: string
    category: string
    latitude: number
    longitude: number
    thumbnail: string | null
    is_demo: boolean
  }
}

export interface EventPlanStop extends ScheduledStop {
  type: 'event'
  id: string
  event: {
    slug: string
    title: string
    category: string
    venue: string
    latitude: number
    longitude: number
    start_at: string
    end_at: string
    timezone: string
    attendance: 'fixed' | 'flexible'
    detail_url: string
    is_demo: boolean
  }
}

export type PlanStop = PlacePlanStop | EventPlanStop

export type ExclusionReason =
  'accessibility' | 'hours_unknown' | 'by_appointment' | 'closed' | 'does_not_fit' | 'not_enough_time'

export type ExcludedStop =
  | { type?: 'place'; slug: string; name: string; reason: ExclusionReason }
  | {
      type: 'event'
      id: string
      slug: string
      name: string
      reason:
        | 'accessibility'
        | 'outside_visit'
        | 'late_arrival'
        | 'not_enough_time'
        | 'no_attendance_window'
        | 'candidate_limit'
        | 'does_not_fit'
    }

export interface PlanOut {
  include_events?: true
  locale: string
  start_at: string
  end_at: string
  budget_minutes: number
  used_minutes: number
  unused_minutes: number
  stops: PlanStop[]
  excluded: ExcludedStop[]
  warnings: ('estimated_travel' | 'demo_content' | 'no_stops' | 'start_point_approximate')[]
  assumptions: {
    timezone: string
    pace: Pace
    visit_time_factor: number
    walking_meters_per_minute: number
    detour_factor: number
    start_label: 'centre' | 'location' | 'place'
    start_latitude: number
    start_longitude: number
  }
}

// --- Visitor assistant and knowledge documents (Phase 12) ---

export interface AssistantSource {
  id: string
  type: 'place' | 'document'
  title: string
  place_slug: string | null
  place_name: string | null
  source_label: string | null
  source_url: string | null
  snippet: string
  locale: string
  is_demo: boolean
}

export type AssistantNotice = 'ai_off' | 'ai_unavailable' | 'not_in_sources' | 'unverified_answer'

export interface AssistantOut {
  mode: 'ai' | 'search' | 'none'
  answer: string | null
  sources: AssistantSource[]
  notice: AssistantNotice | null
}

export type DocumentStatus = 'draft' | 'approved' | 'archived'
export type DocumentAction = 'approve' | 'archive' | 'restore'

export type DocumentSection =
  'history' | 'architecture' | 'exhibitions' | 'crafts' | 'artifacts' | 'textiles' | 'household' | 'festival'

export interface KnowledgeDocumentIn {
  title: string
  locale: 'sq' | 'en'
  body: string
  source_label: string
  source_url: string | null
  place_id: string | null
  section?: DocumentSection | null
  series_slug?: string | null
  source_pages?: string | null
  rights_note?: string | null
  highlights?: { title: string; detail: string | null; pages: string | null }[]
  sort_order?: number
}

export interface KnowledgeDocument extends KnowledgeDocumentIn {
  id: string
  import_key?: string | null
  place_slug: string | null
  status: DocumentStatus
  is_demo: boolean
  indexed_chunks: number
  approved_at: string | null
  updated_at: string
  own: boolean
  allowed_actions: string[]
}

export interface ExtractedText {
  text: string
  pages: number | null
  warnings: string[]
}

export interface KnowledgeHit {
  title: string
  kind: string
  locale: string
  score: number
  place_id: string | null
  document_id: string | null
  content: string
}

// --- AI description of a plan (Phase 13) ---

export interface PlanNarrative {
  intro: string
  stops: { slug: string; text: string }[]
  closing: string
}

export interface PlanNarrativeOut {
  plan: PlanOut
  narrative: PlanNarrative | null
  notice: 'ai_off' | 'ai_unavailable' | 'unverified' | 'no_stops' | 'events_enabled' | null
}

export interface Features {
  ai: boolean
}
