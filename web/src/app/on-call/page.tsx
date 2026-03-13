'use client'

import { useEffect, useState } from 'react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/common/Card'
import { Button } from '@/components/common/Button'
import { Sidebar } from '@/components/layout/Sidebar'
import { api } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import { PhoneCall, Plus, X, PhoneIncoming, PhoneOff } from 'lucide-react'
import { cn } from '@/lib/utils'

const STATUS_COLORS: Record<string, string> = {
  scheduled: 'bg-blue-100 text-blue-700',
  called_in: 'bg-green-100 text-green-700',
  released: 'bg-gray-100 text-gray-600',
  cancelled: 'bg-red-100 text-red-600',
}

interface OnCallSlot {
  id: number
  staff_id: number
  staff_name: string
  department_id: number
  start_time: string
  end_time: string
  status: string
  response_window_minutes: number
  notes?: string
}

export default function OnCallPage() {
  const { isAuthenticated } = useAuthStore()
  const [slots, setSlots] = useState<OnCallSlot[]>([])
  const [departments, setDepartments] = useState<any[]>([])
  const [staff, setStaff] = useState<any[]>([])
  const [loading, setLoading] = useState(true)
  const [showModal, setShowModal] = useState(false)
  const [filterDept, setFilterDept] = useState<number | null>(null)
  const [coverage, setCoverage] = useState<any>(null)
  const [form, setForm] = useState({
    staff_id: '',
    department_id: '',
    start_time: '',
    end_time: '',
    response_window_minutes: 30,
    notes: '',
  })

  useEffect(() => {
    if (!isAuthenticated) { window.location.href = '/'; return }
    loadData()
  }, [isAuthenticated])

  useEffect(() => {
    if (filterDept) loadCoverage(filterDept)
  }, [filterDept])

  const loadData = async () => {
    try {
      const [slotsResp, deptsResp, staffResp] = await Promise.all([
        api.listOnCall(),
        api.getDepartments(),
        api.getStaff(),
      ])
      setSlots(slotsResp.items)
      setDepartments(deptsResp.items)
      setStaff(staffResp.items)
      if (deptsResp.items.length > 0 && !filterDept) {
        setFilterDept(deptsResp.items[0].id)
      }
    } catch (e) {
      console.error('Failed to load on-call data:', e)
    } finally {
      setLoading(false)
    }
  }

  const loadCoverage = async (deptId: number) => {
    try {
      const now = new Date()
      const end = new Date(now.getTime() + 24 * 60 * 60 * 1000)
      const cov = await api.getOnCallCoverage(deptId, now.toISOString(), end.toISOString())
      setCoverage(cov)
    } catch (e) {
      console.error('Failed to load coverage:', e)
    }
  }

  const handleCreate = async () => {
    try {
      await api.createOnCallSlot({
        ...form,
        staff_id: parseInt(form.staff_id),
        department_id: parseInt(form.department_id),
        response_window_minutes: form.response_window_minutes,
      })
      setShowModal(false)
      setForm({ staff_id: '', department_id: '', start_time: '', end_time: '', response_window_minutes: 30, notes: '' })
      loadData()
    } catch (e) {
      console.error('Failed to create on-call slot:', e)
    }
  }

  const handleCallIn = async (id: number) => {
    await api.callInOnCall(id)
    loadData()
    if (filterDept) loadCoverage(filterDept)
  }

  const handleRelease = async (id: number) => {
    await api.releaseOnCall(id)
    loadData()
    if (filterDept) loadCoverage(filterDept)
  }

  const handleCancel = async (id: number) => {
    await api.cancelOnCallSlot(id)
    loadData()
  }

  const getDeptName = (id: number) => departments.find(d => d.id === id)?.abbreviation || `Dept ${id}`

  const filteredSlots = filterDept
    ? slots.filter(s => s.department_id === filterDept)
    : slots

  const onSite = filteredSlots.filter(s => s.status === 'called_in')
  const onCallScheduled = filteredSlots.filter(s => s.status === 'scheduled')

  return (
    <div className="flex min-h-screen">
      <Sidebar />
      <main className="flex-1 ml-64">
        <div className="p-8">
          <div className="flex items-center justify-between mb-8">
            <div>
              <h1 className="text-3xl font-bold flex items-center gap-2">
                <PhoneCall className="h-8 w-8" /> On-Call Roster
              </h1>
              <p className="text-muted-foreground">Manage on-call coverage and response windows</p>
            </div>
            <Button onClick={() => setShowModal(true)}>
              <Plus className="h-4 w-4 mr-2" /> Add On-Call Slot
            </Button>
          </div>

          {/* Department Filter + Coverage Summary */}
          <div className="flex items-start gap-6 mb-6">
            <div>
              <label className="text-sm font-medium block mb-2">Department</label>
              <select
                className="px-3 py-2 border rounded-lg bg-background text-sm"
                value={filterDept || ''}
                onChange={e => setFilterDept(e.target.value ? parseInt(e.target.value) : null)}
              >
                <option value="">All Departments</option>
                {departments.map(d => (
                  <option key={d.id} value={d.id}>{d.abbreviation} — {d.name}</option>
                ))}
              </select>
            </div>

            {coverage && filterDept && (
              <div className="flex gap-4">
                <div className="rounded-lg border p-3 bg-green-50 text-center">
                  <p className="text-2xl font-bold text-green-700">{coverage.on_site_count}</p>
                  <p className="text-xs text-muted-foreground">On-Site (Called In)</p>
                </div>
                <div className="rounded-lg border p-3 bg-blue-50 text-center">
                  <p className="text-2xl font-bold text-blue-700">{coverage.on_call_count}</p>
                  <p className="text-xs text-muted-foreground">On-Call (Available)</p>
                </div>
                <div className="rounded-lg border p-3 bg-muted/50 text-center">
                  <p className="text-2xl font-bold">{coverage.response_window_minutes}m</p>
                  <p className="text-xs text-muted-foreground">Response Window</p>
                </div>
              </div>
            )}
          </div>

          {/* Dual Panel */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* On-Site Panel */}
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-base">
                  <PhoneIncoming className="h-4 w-4 text-green-600" />
                  Called In ({onSite.length})
                </CardTitle>
              </CardHeader>
              <CardContent>
                {onSite.length === 0 ? (
                  <p className="text-sm text-muted-foreground text-center py-4">No staff currently called in</p>
                ) : onSite.map(slot => (
                  <div key={slot.id} className="flex items-center justify-between p-3 border rounded-lg mb-2">
                    <div>
                      <p className="font-medium text-sm">{slot.staff_name || `Staff #${slot.staff_id}`}</p>
                      <p className="text-xs text-muted-foreground">
                        {new Date(slot.start_time).toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' })} — {new Date(slot.end_time).toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' })}
                      </p>
                    </div>
                    <Button variant="outline" onClick={() => handleRelease(slot.id)} className="text-xs h-7">
                      <PhoneOff className="h-3 w-3 mr-1" /> Release
                    </Button>
                  </div>
                ))}
              </CardContent>
            </Card>

            {/* On-Call Buffer Panel */}
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-base">
                  <PhoneCall className="h-4 w-4 text-blue-600" />
                  On-Call Buffer ({onCallScheduled.length})
                </CardTitle>
              </CardHeader>
              <CardContent>
                {loading ? (
                  <p className="text-sm text-muted-foreground text-center py-4">Loading...</p>
                ) : onCallScheduled.length === 0 ? (
                  <p className="text-sm text-muted-foreground text-center py-4">No on-call slots scheduled</p>
                ) : onCallScheduled.map(slot => (
                  <div key={slot.id} className="flex items-center justify-between p-3 border rounded-lg mb-2">
                    <div>
                      <p className="font-medium text-sm">{slot.staff_name || `Staff #${slot.staff_id}`}</p>
                      <p className="text-xs text-muted-foreground">
                        {new Date(slot.start_time).toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' })} — {new Date(slot.end_time).toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' })}
                        <span className="ml-2 text-blue-600 font-medium">{slot.response_window_minutes}m response</span>
                      </p>
                    </div>
                    <div className="flex gap-2">
                      <Button onClick={() => handleCallIn(slot.id)} className="text-xs h-7">
                        Call In
                      </Button>
                      <Button variant="outline" onClick={() => handleCancel(slot.id)} className="text-xs h-7">
                        <X className="h-3 w-3" />
                      </Button>
                    </div>
                  </div>
                ))}
              </CardContent>
            </Card>
          </div>

          {/* All slots table */}
          {!filterDept && (
            <Card className="mt-6">
              <CardHeader>
                <CardTitle>All On-Call Slots</CardTitle>
              </CardHeader>
              <CardContent className="p-0">
                <table className="w-full">
                  <thead>
                    <tr className="border-b bg-muted/50">
                      <th className="text-left py-3 px-4 text-sm font-medium">Staff</th>
                      <th className="text-left py-3 px-4 text-sm font-medium">Department</th>
                      <th className="text-left py-3 px-4 text-sm font-medium">Window</th>
                      <th className="text-left py-3 px-4 text-sm font-medium">Response</th>
                      <th className="text-left py-3 px-4 text-sm font-medium">Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {slots.map(slot => (
                      <tr key={slot.id} className="border-b hover:bg-muted/30">
                        <td className="py-3 px-4 font-medium text-sm">{slot.staff_name || `#${slot.staff_id}`}</td>
                        <td className="py-3 px-4 text-sm">{getDeptName(slot.department_id)}</td>
                        <td className="py-3 px-4 text-sm text-muted-foreground">
                          {new Date(slot.start_time).toLocaleString('en-IN', { dateStyle: 'short', timeStyle: 'short' })}
                        </td>
                        <td className="py-3 px-4 text-sm">{slot.response_window_minutes}m</td>
                        <td className="py-3 px-4">
                          <span className={cn('px-2 py-0.5 rounded text-xs font-medium', STATUS_COLORS[slot.status])}>
                            {slot.status.replace('_', ' ')}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </CardContent>
            </Card>
          )}
        </div>
      </main>

      {/* Create Modal */}
      {showModal && (
        <div className="fixed inset-0 bg-black/50 z-50 flex items-center justify-center p-4">
          <div className="bg-background rounded-xl w-full max-w-lg shadow-2xl">
            <div className="flex items-center justify-between p-6 border-b">
              <h2 className="text-lg font-semibold">Add On-Call Slot</h2>
              <button onClick={() => setShowModal(false)}><X className="h-5 w-5" /></button>
            </div>
            <div className="p-6 space-y-4">
              <div>
                <label className="text-sm font-medium block mb-1">Staff Member</label>
                <select
                  className="w-full px-3 py-2 border rounded-lg bg-background"
                  value={form.staff_id}
                  onChange={e => setForm(p => ({ ...p, staff_id: e.target.value }))}
                >
                  <option value="">Select staff</option>
                  {staff.map((s: any) => (
                    <option key={s.id} value={s.id}>{s.name} ({s.role})</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="text-sm font-medium block mb-1">Department</label>
                <select
                  className="w-full px-3 py-2 border rounded-lg bg-background"
                  value={form.department_id}
                  onChange={e => setForm(p => ({ ...p, department_id: e.target.value }))}
                >
                  <option value="">Select department</option>
                  {departments.map(d => <option key={d.id} value={d.id}>{d.abbreviation} — {d.name}</option>)}
                </select>
              </div>
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="text-sm font-medium block mb-1">Start Time</label>
                  <input
                    type="datetime-local"
                    className="w-full px-3 py-2 border rounded-lg bg-background text-sm"
                    value={form.start_time}
                    onChange={e => setForm(p => ({ ...p, start_time: e.target.value }))}
                  />
                </div>
                <div>
                  <label className="text-sm font-medium block mb-1">End Time</label>
                  <input
                    type="datetime-local"
                    className="w-full px-3 py-2 border rounded-lg bg-background text-sm"
                    value={form.end_time}
                    onChange={e => setForm(p => ({ ...p, end_time: e.target.value }))}
                  />
                </div>
              </div>
              <div>
                <label className="text-sm font-medium block mb-1">Response Window (minutes)</label>
                <input
                  type="number"
                  min={5}
                  max={120}
                  className="w-full px-3 py-2 border rounded-lg bg-background"
                  value={form.response_window_minutes}
                  onChange={e => setForm(p => ({ ...p, response_window_minutes: parseInt(e.target.value) || 30 }))}
                />
              </div>
              <div>
                <label className="text-sm font-medium block mb-1">Notes</label>
                <textarea
                  className="w-full px-3 py-2 border rounded-lg bg-background text-sm"
                  rows={2}
                  value={form.notes}
                  onChange={e => setForm(p => ({ ...p, notes: e.target.value }))}
                />
              </div>
            </div>
            <div className="flex gap-3 p-6 border-t">
              <Button
                onClick={handleCreate}
                className="flex-1"
                disabled={!form.staff_id || !form.department_id || !form.start_time || !form.end_time}
              >
                Add On-Call Slot
              </Button>
              <Button variant="outline" onClick={() => setShowModal(false)}>Cancel</Button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
