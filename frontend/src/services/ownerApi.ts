import type { Page } from '@/types/api'
import type {
  BusinessDetail,
  BusinessDraft,
  BusinessOptions,
  BusinessSummary,
  OwnerProfile,
  OwnerSession,
  Submission,
} from '@/types/owner'
import { createHttpClient } from './http'

let csrf: string | null = null
let onExpired: (() => void) | undefined
const base = import.meta.env.VITE_API_BASE_URL ?? '/api'
const http = createHttpClient(base, { csrf: () => csrf, unauthorized: () => onExpired?.() })
const owner = '/owner'
const auth = owner + '/auth'
const submissions = owner + '/submissions/'
const businesses = owner + '/businesses'

export function configureOwnerSession(token: string | null, expired?: () => void) {
  csrf = token
  if (expired) onExpired = expired
}

export const ownerApi = {
  register: (email: string, full_name: string, password: string) =>
    http.post(auth + '/register', { email, full_name, password }),
  resend: (email: string) => http.post(auth + '/verification/resend', { email }),
  verify: (token: string) => http.post(auth + '/verification/confirm', { token }),
  forgot: (email: string) => http.post(auth + '/password/forgot', { email }),
  reset: (token: string, password: string) => http.post(auth + '/password/reset', { token, password }),
  login: async (email: string, password: string) =>
    (await http.post<OwnerSession>(auth + '/login', { email, password })).data,
  me: async () => (await http.get<OwnerSession>(auth + '/me')).data,
  logout: () => http.post(auth + '/logout'),
  profile: async (full_name: string, phone: string | null) =>
    (await http.patch<OwnerProfile>(owner + '/profile', { full_name, phone })).data,
  options: async () => (await http.get<BusinessOptions>(owner + '/business-options')).data,
  list: async (page: number) =>
    (await http.get<Page<BusinessSummary>>(businesses, { params: { page } })).data,
  business: async (id: string) => (await http.get<BusinessDetail>(businesses + '/' + id)).data,
  create: async () => (await http.post<Submission>(businesses)).data,
  propose: async (id: string) => (await http.post<Submission>(businesses + '/' + id + '/submissions')).data,
  submission: async (id: string) => (await http.get<Submission>(submissions + id)).data,
  save: async (id: string, revision: number, draft: BusinessDraft) =>
    (await http.put<Submission>(submissions + id, { revision, draft })).data,
  submit: async (id: string, revision: number) =>
    (await http.post<Submission>(submissions + id + '/submit', { revision })).data,
  upload: async (id: string, revision: number, file: File) =>
    (
      await http.post<Submission>(submissions + id + '/assets', file, {
        params: { revision },
        headers: { 'Content-Type': 'application/octet-stream' },
        timeout: 60_000,
      })
    ).data,
  unlink: async (id: string, revision: number, photo: string) =>
    (await http.delete<Submission>(submissions + id + '/assets/' + photo, { params: { revision } })).data,
  image: (id: string, photo: string) => base + '/v1' + submissions + id + '/assets/' + photo,
}
