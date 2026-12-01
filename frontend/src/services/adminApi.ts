import type { Page, StaffSession } from '@/types/api'
import { http } from './http'

export const staffRoles = ['admin', 'editor', 'approver'] as const
type StaffRole = (typeof staffRoles)[number]
export interface StaffAccount {
  id: string
  email: string
  full_name: string
  roles: StaffRole[]
  is_active: boolean
  must_change_password: boolean
}
interface StaffEdit {
  full_name: string
  roles: StaffRole[]
  is_active: boolean
}
interface StaffActivity {
  id: string
  created_at: string
  action: string
  entity_type: string
  user_email: string | null
}

export const adminApi = {
  users: async () => (await http.get<StaffAccount[]>('/admin/users')).data,
  createUser: async (body: Omit<StaffEdit, 'is_active'> & { email: string; temporary_password: string }) =>
    (await http.post<StaffAccount>('/admin/users', body)).data,
  updateUser: async (id: string, body: StaffEdit) =>
    (await http.patch<StaffAccount>('/admin/users/' + id, body)).data,
  resetUserPassword: (id: string, temporary_password: string) =>
    http.post('/admin/users/' + id + '/password-reset', { temporary_password }),
  audit: async (page: number, entity_type?: string) =>
    (await http.get<Page<StaffActivity>>('/admin/audit-logs', { params: { page, entity_type, size: 25 } }))
      .data,
  assistantStatus: async () =>
    (await http.get<{ enabled: boolean; usage_today: { requests: number } }>('/admin/ai')).data,
  checkAssistant: async () => (await http.post<{ ok: boolean }>('/admin/ai/check')).data.ok,
  async login(email: string, password: string): Promise<StaffSession> {
    const { data } = await http.post<StaffSession>('/admin/auth/login', { email, password })
    return data
  },

  async me(): Promise<StaffSession> {
    const { data } = await http.get<StaffSession>('/admin/auth/me')
    return data
  },

  async logout(): Promise<void> {
    await http.post('/admin/auth/logout')
  },

  async changePassword(currentPassword: string, newPassword: string): Promise<void> {
    await http.post('/admin/auth/password', { current_password: currentPassword, new_password: newPassword })
  },
}
