import { create } from 'zustand'

interface Schedule {
  id: number
  department_id: number
  start_date: string
  end_date: string
  status: 'draft' | 'published' | 'archived'
  created_by: number
  published_at: string | null
}

interface ShiftAssignment {
  id: number
  schedule_id: number
  staff_id: number
  staff_name?: string
  staff_role?: string
  shift_date: string
  shift_type: string
  start_time: string
  end_time: string
  department_id: number
  is_overtime: boolean
  preference_satisfied: boolean
}

interface ScheduleState {
  schedules: Schedule[]
  currentSchedule: Schedule | null
  assignments: ShiftAssignment[]
  viewMode: 'calendar' | 'gantt'
  selectedDate: string | null
  isLoading: boolean
  error: string | null

  setSchedules: (schedules: Schedule[]) => void
  setCurrentSchedule: (schedule: Schedule | null) => void
  setAssignments: (assignments: ShiftAssignment[]) => void
  setViewMode: (mode: 'calendar' | 'gantt') => void
  setSelectedDate: (date: string | null) => void
  setLoading: (loading: boolean) => void
  setError: (error: string | null) => void
}

export const useScheduleStore = create<ScheduleState>((set) => ({
  schedules: [],
  currentSchedule: null,
  assignments: [],
  viewMode: 'calendar',
  selectedDate: null,
  isLoading: false,
  error: null,

  setSchedules: (schedules) => set({ schedules }),
  setCurrentSchedule: (schedule) => set({ currentSchedule: schedule }),
  setAssignments: (assignments) => set({ assignments }),
  setViewMode: (mode) => set({ viewMode: mode }),
  setSelectedDate: (date) => set({ selectedDate: date }),
  setLoading: (loading) => set({ isLoading: loading }),
  setError: (error) => set({ error }),
}))
