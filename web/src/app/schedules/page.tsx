'use client'

import { useEffect, useState } from 'react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/common/Card'
import { Button } from '@/components/common/Button'
import { Sidebar } from '@/components/layout/Sidebar'
import { ScheduleCalendar } from '@/components/schedules/ScheduleCalendar'
import { ScheduleGantt } from '@/components/schedules/ScheduleGantt'
import { api } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import { useScheduleStore } from '@/stores/schedule'
import { Calendar, LayoutList, Plus, Send, RefreshCw } from 'lucide-react'
import { cn } from '@/lib/utils'

export default function SchedulesPage() {
  const { isAuthenticated, user } = useAuthStore()
  const isAdmin = user?.role === 'admin'
  const {
    schedules,
    currentSchedule,
    assignments,
    viewMode,
    selectedDate,
    isLoading,
    setSchedules,
    setCurrentSchedule,
    setAssignments,
    setViewMode,
    setSelectedDate,
    setLoading,
  } = useScheduleStore()

  const [departments, setDepartments] = useState<any[]>([])
  const [selectedDepartment, setSelectedDepartment] = useState<number | null>(null)
  const [generating, setGenerating] = useState(false)
  const [publishing, setPublishing] = useState(false)

  useEffect(() => {
    if (!isAuthenticated) {
      window.location.href = '/'
      return
    }

    loadDepartments()
  }, [isAuthenticated])

  useEffect(() => {
    if (selectedDepartment) {
      loadSchedules()
    }
  }, [selectedDepartment])

  useEffect(() => {
    if (currentSchedule) {
      loadAssignments()
    }
  }, [currentSchedule])

  const loadDepartments = async () => {
    try {
      const response = await api.getDepartments()
      setDepartments(response.items)
      if (response.items.length > 0) {
        setSelectedDepartment(response.items[0].id)
      }
    } catch (error) {
      console.error('Failed to load departments:', error)
    }
  }

  const loadSchedules = async () => {
    if (!selectedDepartment) return
    setLoading(true)
    try {
      const response = await api.getSchedules({ department_id: selectedDepartment })
      setSchedules(response.items)
      if (response.items.length > 0) {
        setCurrentSchedule(response.items[0])
      } else {
        setCurrentSchedule(null)
        setAssignments([])
      }
    } catch (error) {
      console.error('Failed to load schedules:', error)
    } finally {
      setLoading(false)
    }
  }

  const loadAssignments = async () => {
    if (!currentSchedule) return
    try {
      const response = await api.getSchedule(currentSchedule.id)
      setAssignments(response.assignments || [])
    } catch (error) {
      console.error('Failed to load assignments:', error)
    }
  }

  const handleGenerate = async () => {
    if (!selectedDepartment) return
    setGenerating(true)
    try {
      const today = new Date()
      const nextWeek = new Date(today)
      nextWeek.setDate(nextWeek.getDate() + 7)

      await api.generateSchedule({
        department_id: selectedDepartment,
        start_date: today.toISOString().split('T')[0],
        end_date: nextWeek.toISOString().split('T')[0],
        use_predictions: true,
      })

      await loadSchedules()
    } catch (error) {
      console.error('Failed to generate schedule:', error)
    } finally {
      setGenerating(false)
    }
  }

  const handlePublish = async () => {
    if (!currentSchedule) return
    setPublishing(true)
    try {
      await api.publishSchedule(currentSchedule.id)
      await loadSchedules()
    } catch (error) {
      console.error('Failed to publish schedule:', error)
    } finally {
      setPublishing(false)
    }
  }

  const selectedDept = departments.find((d) => d.id === selectedDepartment)

  return (
    <div className="flex min-h-screen">
      <Sidebar />
      <main className="flex-1 ml-64">
        <div className="p-8">
          {/* Header */}
          <div className="flex items-center justify-between mb-8">
            <div>
              <h1 className="text-3xl font-bold">Schedules</h1>
              <p className="text-muted-foreground">
                Manage staff schedules and shift assignments
              </p>
            </div>
            {isAdmin && (
              <div className="flex items-center gap-2">
                <Button
                  variant="outline"
                  onClick={handleGenerate}
                  disabled={generating || !selectedDepartment}
                >
                  {generating ? (
                    <>
                      <RefreshCw className="h-4 w-4 mr-2 animate-spin" />
                      Generating...
                    </>
                  ) : (
                    <>
                      <Plus className="h-4 w-4 mr-2" />
                      Generate Schedule
                    </>
                  )}
                </Button>
                {currentSchedule?.status === 'draft' && (
                  <Button onClick={handlePublish} disabled={publishing}>
                    {publishing ? (
                      <>
                        <RefreshCw className="h-4 w-4 mr-2 animate-spin" />
                        Publishing...
                      </>
                    ) : (
                      <>
                        <Send className="h-4 w-4 mr-2" />
                        Publish
                      </>
                    )}
                  </Button>
                )}
              </div>
            )}
          </div>

          {/* Filters */}
          <div className="flex items-center gap-4 mb-6">
            <div className="flex items-center gap-2">
              <label className="text-sm font-medium">Department:</label>
              <select
                value={selectedDepartment || ''}
                onChange={(e) => setSelectedDepartment(Number(e.target.value))}
                className="px-3 py-2 border rounded-lg bg-background"
              >
                {departments.map((dept) => (
                  <option key={dept.id} value={dept.id}>
                    {dept.abbreviation} - {dept.name}
                  </option>
                ))}
              </select>
            </div>

            <div className="flex items-center gap-2">
              <label className="text-sm font-medium">Schedule:</label>
              <select
                value={currentSchedule?.id || ''}
                onChange={(e) => {
                  const schedule = schedules.find((s) => s.id === Number(e.target.value))
                  setCurrentSchedule(schedule || null)
                }}
                className="px-3 py-2 border rounded-lg bg-background"
              >
                <option value="">Select a schedule</option>
                {schedules.map((schedule) => (
                  <option key={schedule.id} value={schedule.id}>
                    {schedule.start_date} to {schedule.end_date} ({schedule.status})
                  </option>
                ))}
              </select>
            </div>

            {/* View Toggle */}
            <div className="ml-auto flex items-center bg-muted rounded-lg p-1">
              <button
                onClick={() => setViewMode('calendar')}
                className={cn(
                  'flex items-center gap-2 px-3 py-1.5 rounded-md text-sm transition-colors',
                  viewMode === 'calendar'
                    ? 'bg-background shadow text-foreground'
                    : 'text-muted-foreground hover:text-foreground'
                )}
              >
                <Calendar className="h-4 w-4" />
                Calendar
              </button>
              <button
                onClick={() => setViewMode('gantt')}
                className={cn(
                  'flex items-center gap-2 px-3 py-1.5 rounded-md text-sm transition-colors',
                  viewMode === 'gantt'
                    ? 'bg-background shadow text-foreground'
                    : 'text-muted-foreground hover:text-foreground'
                )}
              >
                <LayoutList className="h-4 w-4" />
                Gantt
              </button>
            </div>
          </div>

          {/* Schedule Status */}
          {currentSchedule && (
            <div className="mb-6 flex items-center gap-4">
              <span
                className={cn(
                  'inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium',
                  currentSchedule.status === 'draft'
                    ? 'bg-yellow-100 text-yellow-800'
                    : currentSchedule.status === 'published'
                    ? 'bg-green-100 text-green-800'
                    : 'bg-gray-100 text-gray-800'
                )}
              >
                {currentSchedule.status.toUpperCase()}
              </span>
              <span className="text-sm text-muted-foreground">
                {currentSchedule.start_date} to {currentSchedule.end_date}
              </span>
              <span className="text-sm text-muted-foreground">
                {assignments.length} assignments
              </span>
            </div>
          )}

          {/* Schedule View */}
          <Card>
            <CardHeader>
              <CardTitle>
                {selectedDept?.name || 'Select Department'} -{' '}
                {viewMode === 'calendar' ? 'Calendar View' : 'Staff Gantt View'}
              </CardTitle>
            </CardHeader>
            <CardContent>
              {isLoading ? (
                <div className="h-96 flex items-center justify-center">
                  <div className="animate-pulse text-muted-foreground">Loading...</div>
                </div>
              ) : !currentSchedule ? (
                <div className="h-96 flex flex-col items-center justify-center text-muted-foreground">
                  <Calendar className="h-12 w-12 mb-4" />
                  <p>No schedule selected</p>
                  <p className="text-sm">Generate a new schedule or select an existing one</p>
                </div>
              ) : viewMode === 'calendar' ? (
                <ScheduleCalendar
                  assignments={assignments}
                  startDate={currentSchedule.start_date}
                  endDate={currentSchedule.end_date}
                  selectedDate={selectedDate}
                  onDateClick={setSelectedDate}
                />
              ) : (
                <ScheduleGantt
                  assignments={assignments}
                  startDate={currentSchedule.start_date}
                  endDate={currentSchedule.end_date}
                />
              )}
            </CardContent>
          </Card>

          {/* Selected Date Details */}
          {selectedDate && viewMode === 'calendar' && (
            <Card className="mt-6">
              <CardHeader>
                <CardTitle>
                  Shifts for{' '}
                  {new Date(selectedDate).toLocaleDateString('en-IN', {
                    weekday: 'long',
                    year: 'numeric',
                    month: 'long',
                    day: 'numeric',
                  })}
                </CardTitle>
              </CardHeader>
              <CardContent>
                <div className="space-y-2">
                  {assignments
                    .filter((a) => a.shift_date.startsWith(selectedDate))
                    .map((a) => (
                      <div
                        key={a.id}
                        className="flex items-center justify-between p-3 rounded-lg border"
                      >
                        <div className="flex items-center gap-2">
                          <span className="font-medium">{a.staff_name || `Staff #${a.staff_id}`}</span>
                          {a.staff_role && (
                            <span className={cn(
                              'px-2 py-0.5 rounded text-xs font-medium',
                              a.staff_role === 'doctor' ? 'bg-blue-100 text-blue-700' : 'bg-green-100 text-green-700'
                            )}>
                              {a.staff_role === 'doctor' ? 'Doctor' : 'Nurse'}
                            </span>
                          )}
                          <span className="text-muted-foreground capitalize">
                            {a.shift_type.replace('_', ' ').toLowerCase()} shift
                          </span>
                        </div>
                        <div className="flex items-center gap-2 text-sm">
                          <span>
                            {a.start_time} - {a.end_time}
                          </span>
                          {a.is_overtime && (
                            <span className="px-2 py-0.5 bg-red-100 text-red-700 rounded text-xs">
                              Overtime
                            </span>
                          )}
                          {!a.preference_satisfied && (
                            <span className="px-2 py-0.5 bg-yellow-100 text-yellow-700 rounded text-xs">
                              Preference not met
                            </span>
                          )}
                        </div>
                      </div>
                    ))}
                  {assignments.filter((a) => a.shift_date.startsWith(selectedDate)).length ===
                    0 && (
                    <p className="text-muted-foreground text-center py-4">
                      No shifts scheduled for this date
                    </p>
                  )}
                </div>
              </CardContent>
            </Card>
          )}
        </div>
      </main>
    </div>
  )
}
