'use client'

import { useMemo } from 'react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/common/Card'
import { cn } from '@/lib/utils'

interface ShiftAssignment {
  id: number
  staff_id: number
  staff_name?: string
  shift_date: string
  shift_type: string
  start_time: string
  end_time: string
  is_overtime: boolean
  preference_satisfied: boolean
}

interface ScheduleCalendarProps {
  assignments: ShiftAssignment[]
  startDate: string
  endDate: string
  onDateClick?: (date: string) => void
  selectedDate?: string | null
}

const SHIFT_COLORS: Record<string, string> = {
  morning: 'bg-yellow-100 text-yellow-800 border-yellow-200',
  day: 'bg-blue-100 text-blue-800 border-blue-200',
  DAY: 'bg-blue-100 text-blue-800 border-blue-200',
  DAY_12: 'bg-blue-100 text-blue-800 border-blue-200',
  evening: 'bg-purple-100 text-purple-800 border-purple-200',
  EVENING: 'bg-purple-100 text-purple-800 border-purple-200',
  night: 'bg-slate-700 text-slate-100 border-slate-600',
  NIGHT: 'bg-slate-700 text-slate-100 border-slate-600',
  NIGHT_12: 'bg-slate-700 text-slate-100 border-slate-600',
}

export function ScheduleCalendar({
  assignments,
  startDate,
  endDate,
  onDateClick,
  selectedDate,
}: ScheduleCalendarProps) {
  const weeks = useMemo(() => {
    const start = new Date(startDate)
    const end = new Date(endDate)
    const result: Date[][] = []
    let currentWeek: Date[] = []

    // Pad start of first week
    const startDay = start.getDay()
    for (let i = 0; i < startDay; i++) {
      const padDate = new Date(start)
      padDate.setDate(padDate.getDate() - (startDay - i))
      currentWeek.push(padDate)
    }

    // Fill in dates
    const current = new Date(start)
    while (current <= end) {
      if (currentWeek.length === 7) {
        result.push(currentWeek)
        currentWeek = []
      }
      currentWeek.push(new Date(current))
      current.setDate(current.getDate() + 1)
    }

    // Pad end of last week
    while (currentWeek.length < 7) {
      const padDate = new Date(current)
      currentWeek.push(padDate)
      current.setDate(current.getDate() + 1)
    }
    if (currentWeek.length > 0) {
      result.push(currentWeek)
    }

    return result
  }, [startDate, endDate])

  const assignmentsByDate = useMemo(() => {
    const map: Record<string, ShiftAssignment[]> = {}
    assignments.forEach((a) => {
      const dateKey = a.shift_date.split('T')[0]
      if (!map[dateKey]) map[dateKey] = []
      map[dateKey].push(a)
    })
    return map
  }, [assignments])

  const isInRange = (date: Date) => {
    const start = new Date(startDate)
    const end = new Date(endDate)
    return date >= start && date <= end
  }

  const formatDate = (date: Date) => {
    return date.toISOString().split('T')[0]
  }

  return (
    <div className="overflow-x-auto">
      <div className="min-w-[700px]">
        {/* Header */}
        <div className="grid grid-cols-7 gap-1 mb-2">
          {['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'].map((day) => (
            <div
              key={day}
              className="text-center text-sm font-medium text-muted-foreground py-2"
            >
              {day}
            </div>
          ))}
        </div>

        {/* Calendar Grid */}
        {weeks.map((week, weekIdx) => (
          <div key={weekIdx} className="grid grid-cols-7 gap-1 mb-1">
            {week.map((date, dayIdx) => {
              const dateStr = formatDate(date)
              const dayAssignments = assignmentsByDate[dateStr] || []
              const inRange = isInRange(date)
              const isSelected = selectedDate === dateStr
              const isToday = formatDate(new Date()) === dateStr

              return (
                <div
                  key={dayIdx}
                  onClick={() => inRange && onDateClick?.(dateStr)}
                  className={cn(
                    'min-h-24 p-1 border rounded-lg transition-colors',
                    inRange
                      ? 'bg-background cursor-pointer hover:bg-muted/50'
                      : 'bg-muted/30 text-muted-foreground',
                    isSelected && 'ring-2 ring-primary',
                    isToday && 'border-primary'
                  )}
                >
                  <div className="text-right text-sm mb-1">
                    <span
                      className={cn(
                        'inline-flex items-center justify-center w-6 h-6 rounded-full',
                        isToday && 'bg-primary text-primary-foreground'
                      )}
                    >
                      {date.getDate()}
                    </span>
                  </div>
                  <div className="space-y-0.5">
                    {dayAssignments.slice(0, 3).map((a) => (
                      <div
                        key={a.id}
                        className={cn(
                          'text-xs px-1 py-0.5 rounded border truncate',
                          SHIFT_COLORS[a.shift_type] || 'bg-gray-100'
                        )}
                        title={`${a.staff_name} - ${a.shift_type}`}
                      >
                        {a.staff_name?.split(' ')[0]}
                      </div>
                    ))}
                    {dayAssignments.length > 3 && (
                      <div className="text-xs text-muted-foreground px-1">
                        +{dayAssignments.length - 3} more
                      </div>
                    )}
                  </div>
                </div>
              )
            })}
          </div>
        ))}

        {/* Legend */}
        <div className="flex items-center gap-4 mt-4 text-sm">
          <span className="text-muted-foreground">Shifts:</span>
          {Object.entries(SHIFT_COLORS).map(([type, classes]) => (
            <div key={type} className="flex items-center gap-1">
              <div className={cn('w-3 h-3 rounded border', classes)} />
              <span className="capitalize">{type}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
