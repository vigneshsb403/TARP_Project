const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'

interface RequestConfig {
  method?: 'GET' | 'POST' | 'PUT' | 'DELETE'
  body?: any
  headers?: Record<string, string>
}

class ApiService {
  private baseUrl: string
  private token: string | null = null

  constructor(baseUrl: string) {
    this.baseUrl = baseUrl
  }

  setToken(token: string | null) {
    this.token = token
  }

  private async request<T>(endpoint: string, config: RequestConfig = {}): Promise<T> {
    const { method = 'GET', body, headers = {} } = config

    const requestHeaders: Record<string, string> = {
      'Content-Type': 'application/json',
      ...headers,
    }

    if (this.token) {
      requestHeaders['Authorization'] = `Bearer ${this.token}`
    }

    const response = await fetch(`${this.baseUrl}/api/v1${endpoint}`, {
      method,
      headers: requestHeaders,
      body: body ? JSON.stringify(body) : undefined,
      credentials: 'include',
    })

    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: 'Unknown error' }))
      throw new Error(error.detail || `HTTP ${response.status}`)
    }

    if (response.status === 204) {
      return undefined as T
    }
    return response.json()
  }

  // Auth
  async login(email: string, password: string) {
    return this.request<{ token: string; user: any }>('/auth/login', {
      method: 'POST',
      body: { email, password },
    })
  }

  async logout() {
    return this.request('/auth/logout', { method: 'POST' })
  }

  async getCurrentUser() {
    return this.request<any>('/auth/me')
  }

  // Departments
  async getDepartments() {
    return this.request<{ items: any[]; total: number }>('/departments')
  }

  async getDepartment(id: number) {
    return this.request<any>(`/departments/${id}`)
  }

  async getDepartmentStats(id: number) {
    return this.request<any>(`/departments/${id}/stats`)
  }

  // Staff
  async getStaff(params?: { department_id?: number; role?: string }) {
    const query = new URLSearchParams()
    if (params?.department_id) query.set('department_id', String(params.department_id))
    if (params?.role) query.set('role', params.role)
    query.set('limit', '500')
    return this.request<{ items: any[]; total: number }>(`/staff?${query}`)
  }

  async getStaffMember(id: number) {
    return this.request<any>(`/staff/${id}`)
  }

  async createStaff(data: { employee_id: string; name: string; role: string; department_id: number; skills?: string[]; certifications?: string[]; max_hours_weekly?: number }) {
    return this.request<any>('/staff', { method: 'POST', body: data })
  }

  async updateStaff(id: number, data: { name?: string; role?: string; department_id?: number; skills?: string[]; certifications?: string[]; max_hours_weekly?: number }) {
    return this.request<any>(`/staff/${id}`, { method: 'PUT', body: data })
  }

  async deleteStaff(id: number) {
    return this.request<void>(`/staff/${id}`, { method: 'DELETE' })
  }

  // Schedules
  async getSchedules(params?: { department_id?: number; status?: string }) {
    const query = new URLSearchParams()
    if (params?.department_id) query.set('department_id', String(params.department_id))
    if (params?.status) query.set('status', params.status)
    return this.request<{ items: any[]; total: number }>(`/schedules?${query}`)
  }

  async getSchedule(id: number) {
    return this.request<any>(`/schedules/${id}`)
  }

  async createSchedule(data: { department_id: number; start_date: string; end_date: string }) {
    return this.request<any>('/schedules', { method: 'POST', body: data })
  }

  async generateSchedule(data: { department_id: number; start_date: string; end_date: string; use_predictions?: boolean }) {
    return this.request<any>('/schedules/generate', { method: 'POST', body: data })
  }

  async publishSchedule(id: number) {
    return this.request<any>(`/schedules/${id}/publish`, { method: 'POST' })
  }

  // Predictions
  async getDemandForecasts(departmentId: number) {
    return this.request<any[]>(`/predictions/demand?department_id=${departmentId}`)
  }

  async generatePredictions(data: { department_ids?: number[]; horizon_hours?: number }) {
    return this.request<any>('/predictions/generate', { method: 'POST', body: data })
  }

  // Patients
  async getPatients(params?: { department_id?: number; active_only?: boolean }) {
    const query = new URLSearchParams()
    if (params?.department_id) query.set('department_id', String(params.department_id))
    if (params?.active_only !== undefined) query.set('active_only', String(params.active_only))
    query.set('limit', '500')
    return this.request<{ items: any[]; total: number }>(`/patients?${query}`)
  }

  async createPatient(data: { mrn: string; name: string; department_id: number; diagnosis_codes?: string[] }) {
    return this.request<any>('/patients', { method: 'POST', body: data })
  }

  async dischargePatient(id: number) {
    return this.request<any>(`/patients/${id}/discharge`, { method: 'POST' })
  }

  async getPatientVitals(patientId: number) {
    return this.request<any[]>(`/patients/${patientId}/vitals`)
  }

  async getPatientAcuity(patientId: number) {
    return this.request<any[]>(`/patients/${patientId}/acuity`)
  }

  // Scenarios
  async generateScenario(config: any) {
    return this.request<any>('/scenarios/generate', { method: 'POST', body: config })
  }

  async startPlayback(data: { scenario_id: string; speed: number }) {
    return this.request<any>('/scenarios/playback', { method: 'POST', body: data })
  }

  async pausePlayback() {
    return this.request<any>('/scenarios/pause', { method: 'POST' })
  }

  async getScenarioState() {
    return this.request<any>('/scenarios/current-state')
  }

  // Procedures
  async listProcedures(params?: { department_id?: number; date_from?: string; date_to?: string }) {
    const query = new URLSearchParams()
    if (params?.department_id) query.set('department_id', String(params.department_id))
    if (params?.date_from) query.set('date_from', params.date_from)
    if (params?.date_to) query.set('date_to', params.date_to)
    const qs = query.toString()
    return this.request<{ items: any[]; total: number }>(`/procedures/${qs ? '?' + qs : ''}`)
  }

  async createProcedure(data: any) {
    return this.request<any>('/procedures/', { method: 'POST', body: data })
  }

  async updateProcedure(id: number, data: any) {
    return this.request<any>(`/procedures/${id}`, { method: 'PUT', body: data })
  }

  async deleteProcedure(id: number) {
    return this.request<void>(`/procedures/${id}`, { method: 'DELETE' })
  }

  async getProcedureCascade(id: number) {
    return this.request<any>(`/procedures/${id}/cascade`)
  }

  // Outbreaks
  async listOutbreaks(params?: { department_id?: number; status?: string }) {
    const query = new URLSearchParams()
    if (params?.department_id) query.set('department_id', String(params.department_id))
    if (params?.status) query.set('status', params.status)
    const qs = query.toString()
    return this.request<{ items: any[]; total: number }>(`/outbreaks/${qs ? '?' + qs : ''}`)
  }

  async getActiveOutbreaks(department_id?: number) {
    const query = department_id ? `?department_id=${department_id}` : ''
    return this.request<{ items: any[]; total: number }>(`/outbreaks/active${query}`)
  }

  async createOutbreak(data: any) {
    return this.request<any>('/outbreaks/', { method: 'POST', body: data })
  }

  async updateOutbreak(id: number, data: any) {
    return this.request<any>(`/outbreaks/${id}`, { method: 'PUT', body: data })
  }

  async resolveOutbreak(id: number) {
    return this.request<any>(`/outbreaks/${id}/resolve`, { method: 'POST' })
  }

  // On-Call
  async listOnCall(params?: { department_id?: number; date_from?: string; date_to?: string }) {
    const query = new URLSearchParams()
    if (params?.department_id) query.set('department_id', String(params.department_id))
    if (params?.date_from) query.set('date_from', params.date_from)
    if (params?.date_to) query.set('date_to', params.date_to)
    const qs = query.toString()
    return this.request<{ items: any[]; total: number }>(`/on-call/${qs ? '?' + qs : ''}`)
  }

  async createOnCallSlot(data: any) {
    return this.request<any>('/on-call/', { method: 'POST', body: data })
  }

  async updateOnCallSlot(id: number, data: any) {
    return this.request<any>(`/on-call/${id}`, { method: 'PUT', body: data })
  }

  async cancelOnCallSlot(id: number) {
    return this.request<void>(`/on-call/${id}`, { method: 'DELETE' })
  }

  async callInOnCall(id: number) {
    return this.request<any>(`/on-call/${id}/call-in`, { method: 'POST' })
  }

  async releaseOnCall(id: number) {
    return this.request<any>(`/on-call/${id}/release`, { method: 'POST' })
  }

  async getOnCallCoverage(departmentId: number, start: string, end: string) {
    return this.request<any>(`/on-call/coverage/${departmentId}?start=${encodeURIComponent(start)}&end=${encodeURIComponent(end)}`)
  }

  // Beds
  async listBeds(params?: { department_id?: number }) {
    const query = new URLSearchParams()
    if (params?.department_id) query.set('department_id', String(params.department_id))
    const qs = query.toString()
    return this.request<{ items: any[]; total: number }>(`/beds/${qs ? '?' + qs : ''}`)
  }

  async createBed(data: { department_id: number; label: string }) {
    return this.request<any>('/beds/', { method: 'POST', body: data })
  }

  async updateBed(id: number, data: { label?: string; staff_id?: number | null; patient_id?: number | null }) {
    return this.request<any>(`/beds/${id}`, { method: 'PUT', body: data })
  }

  async deleteBed(id: number) {
    return this.request<void>(`/beds/${id}`, { method: 'DELETE' })
  }

  async dischargeBed(id: number) {
    return this.request<any>(`/beds/${id}/discharge`, { method: 'POST' })
  }

  // Notifications
  async getNotifications(unreadOnly = false) {
    const query = unreadOnly ? '?unread_only=true' : ''
    return this.request<{ items: any[]; unread_count: number }>(`/notifications${query}`)
  }

  async markNotificationRead(id: number) {
    return this.request<any>(`/notifications/${id}/read`, { method: 'POST' })
  }

  async markAllNotificationsRead() {
    return this.request<any>('/notifications/read-all', { method: 'POST' })
  }

  async acceptNotification(id: number) {
    return this.request<any>(`/notifications/${id}/accept`, { method: 'POST' })
  }

  async rejectNotification(id: number) {
    return this.request<any>(`/notifications/${id}/reject`, { method: 'POST' })
  }

  async getNotificationResponses(pendingOnly = false) {
    const query = pendingOnly ? '?pending_only=true' : ''
    return this.request<any[]>(`/notifications/responses${query}`)
  }

  // EWS Config
  async getEWSConfig() {
    return this.request<{ items: any[] }>('/ews/config')
  }

  async updateEWSParameter(parameter: string, data: any) {
    return this.request<any>(`/ews/config/${parameter}`, { method: 'PUT', body: data })
  }

  async resetEWSConfig() {
    return this.request<any>('/ews/config/reset', { method: 'POST' })
  }
}

export const api = new ApiService(API_BASE_URL)

// Initialize token from storage if available
if (typeof window !== 'undefined') {
  const stored = localStorage.getItem('auth-storage')
  if (stored) {
    try {
      const { state } = JSON.parse(stored)
      if (state?.token) {
        api.setToken(state.token)
      }
    } catch (e) {
      // Ignore parse errors
    }
  }
}
