'use client'

import { useMemo } from 'react'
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

interface ScheduleGanttProps {
  assignments: ShiftAssignment[]
  startDate: string
  endDate: string
  onAssignmentClick?: (assignment: ShiftAssignment) => void
}

const SHIFT_COLORS: Record<string, string> = {
  morning: 'bg-yellow-400',
  day: 'bg-blue-400',
  DAY: 'bg-blue-400',
  DAY_12: 'bg-blue-400',
  evening: 'bg-purple-400',
  EVENING: 'bg-purple-400',
  night: 'bg-slate-600',
  NIGHT: 'bg-slate-600',
  NIGHT_12: 'bg-slate-600',
}

export function ScheduleGantt({
  assignments,
  startDate,
  endDate,
  onAssignmentClick,
}: ScheduleGanttProps) {
  const { dates, staffRows } = useMemo(() => {
    // Generate date range
    const dates: string[] = []
    const current = new Date(startDate)
    const end = new Date(endDate)
    while (current <= end) {
      dates.push(current.toISOString().split('T')[0])
      current.setDate(current.getDate() + 1)
    }

    // Group assignments by staff (staff-centric Gantt)
    const staffMap: Record<
      number,
      { name: string; assignments: Record<string, ShiftAssignment[]> }
    > = {}

    assignments.forEach((a) => {
      if (!staffMap[a.staff_id]) {
        staffMap[a.staff_id] = {
          name: a.staff_name || `Staff ${a.staff_id}`,
          assignments: {},
        }
      }
      const dateKey = a.shift_date.split('T')[0]
      if (!staffMap[a.staff_id].assignments[dateKey]) {
        staffMap[a.staff_id].assignments[dateKey] = []
      }
      staffMap[a.staff_id].assignments[dateKey].push(a)
    })

    const staffRows = Object.entries(staffMap)
      .map(([id, data]) => ({
        id: parseInt(id),
        ...data,
      }))
      .sort((a, b) => a.name.localeCompare(b.name))

    return { dates, staffRows }
  }, [assignments, startDate, endDate])

  const formatDate = (dateStr: string) => {
    const date = new Date(dateStr)
    return {
      day: date.getDate(),
      weekday: date.toLocaleDateString('en-IN', { weekday: 'short' }),
    }
  }

  return (
    <div className="overflow-x-auto">
      <div
        className="min-w-fit"
        style={{ minWidth: `${200 + dates.length * 80}px` }}
      >
        {/* Header */}
        <div className="flex border-b sticky top-0 bg-background z-10">
          <div className="w-48 flex-shrink-0 px-3 py-2 font-medium border-r">
            Staff Member
          </div>
          {dates.map((date) => {
            const { day, weekday } = formatDate(date)
            const isWeekend = ['Sat', 'Sun'].includes(weekday)
            return (
              <div
                key={date}
                className={cn(
                  'w-20 flex-shrink-0 text-center py-2 border-r text-sm',
                  isWeekend && 'bg-muted/50'
                )}
              >
                <div className="font-medium">{day}</div>
                <div className="text-muted-foreground text-xs">{weekday}</div>
              </div>
            )
          })}
        </div>

        {/* Staff Rows */}
        {staffRows.map((staff) => (
          <div key={staff.id} className="flex border-b hover:bg-muted/30">
            <div className="w-48 flex-shrink-0 px-3 py-2 border-r truncate">
              {staff.name}
            </div>
            {dates.map((date) => {
              const dayAssignments = staff.assignments[date] || []
              const { weekday } = formatDate(date)
              const isWeekend = ['Sat', 'Sun'].includes(weekday)

              return (
                <div
                  key={date}
                  className={cn(
                    'w-20 flex-shrink-0 p-1 border-r',
                    isWeekend && 'bg-muted/30'
                  )}
                >
                  {dayAssignments.map((a) => (
                    <div
                      key={a.id}
                      onClick={() => onAssignmentClick?.(a)}
                      className={cn(
                        'text-xs px-1 py-0.5 rounded text-white cursor-pointer mb-0.5 truncate',
                        SHIFT_COLORS[a.shift_type] || 'bg-gray-400',
                        a.is_overtime && 'ring-2 ring-red-500',
                        !a.preference_satisfied && 'opacity-70'
                      )}
                      title={`${a.shift_type} (${a.start_time} - ${a.end_time})${
                        a.is_overtime ? ' [OT]' : ''
                      }`}
                    >
                      {a.shift_type.charAt(0).toUpperCase()}
                    </div>
                  ))}
                </div>
              )
            })}
          </div>
        ))}

        {staffRows.length === 0 && (
          <div className="text-center py-8 text-muted-foreground">
            No assignments to display
          </div>
        )}

        {/* Legend */}
        <div className="flex items-center gap-4 mt-4 text-sm px-3">
          <span className="text-muted-foreground">Shifts:</span>
          {Object.entries(SHIFT_COLORS).map(([type, color]) => (
            <div key={type} className="flex items-center gap-1">
              <div className={cn('w-3 h-3 rounded', color)} />
              <span className="capitalize">{type}</span>
            </div>
          ))}
          <span className="text-muted-foreground ml-4">|</span>
          <div className="flex items-center gap-1">
            <div className="w-3 h-3 rounded bg-blue-400 ring-2 ring-red-500" />
            <span>Overtime</span>
          </div>
        </div>
      </div>
    </div>
  )
}
