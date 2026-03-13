'use client'

import { useEffect, useState } from 'react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/common/Card'
import { Button } from '@/components/common/Button'
import { Sidebar } from '@/components/layout/Sidebar'
import { api } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import { Stethoscope, Plus, X, ChevronRight } from 'lucide-react'
import { cn } from '@/lib/utils'

const PROCEDURE_TYPES = ['surgery', 'dialysis', 'chemotherapy', 'cath_lab', 'clinic', 'endoscopy']

const STATUS_COLORS: Record<string, string> = {
  scheduled: 'bg-blue-100 text-blue-700',
  in_progress: 'bg-yellow-100 text-yellow-700',
  completed: 'bg-green-100 text-green-700',
  cancelled: 'bg-red-100 text-red-700',
}

interface Procedure {
  id: number
  type: string
  name: string
  department_id: number
  scheduled_time: string
  duration_minutes: number
  status: string
  required_staff: any[]
  notes?: string
}

interface CascadeEvent {
  department_type: string
  start_time: string
  end_time: string
  intensity_multiplier: number
  procedure_name: string
}

export default function ProceduresPage() {
  const { isAuthenticated } = useAuthStore()
  const [procedures, setProcedures] = useState<Procedure[]>([])
  const [departments, setDepartments] = useState<any[]>([])
  const [loading, setLoading] = useState(true)
  const [showModal, setShowModal] = useState(false)
  const [cascadePreview, setCascadePreview] = useState<CascadeEvent[] | null>(null)
  const [selectedProcedure, setSelectedProcedure] = useState<Procedure | null>(null)
  const [form, setForm] = useState({
    type: 'surgery',
    name: '',
    department_id: '',
    scheduled_time: '',
    duration_minutes: 60,
    notes: '',
  })
  const [filterDept, setFilterDept] = useState<number | null>(null)
  const [filterType, setFilterType] = useState<string>('')

  useEffect(() => {
    if (!isAuthenticated) { window.location.href = '/'; return }
    loadData()
  }, [isAuthenticated])

  const loadData = async () => {
    try {
      const [procsResp, deptsResp] = await Promise.all([
        api.listProcedures(),
        api.getDepartments(),
      ])
      setProcedures(procsResp.items)
      setDepartments(deptsResp.items)
    } catch (e) {
      console.error('Failed to load procedures:', e)
    } finally {
      setLoading(false)
    }
  }

  const handleCreate = async () => {
    try {
      await api.createProcedure({
        ...form,
        department_id: parseInt(form.department_id),
        duration_minutes: form.duration_minutes,
      })
      setShowModal(false)
      setForm({ type: 'surgery', name: '', department_id: '', scheduled_time: '', duration_minutes: 60, notes: '' })
      loadData()
    } catch (e) {
      console.error('Failed to create procedure:', e)
    }
  }

  const handleCancel = async (id: number) => {
    await api.updateProcedure(id, { status: 'cancelled' })
    loadData()
  }

  const handleViewCascade = async (proc: Procedure) => {
    try {
      const data = await api.getProcedureCascade(proc.id)
      setCascadePreview(data.cascade_events)
      setSelectedProcedure(proc)
    } catch (e) {
      console.error('Failed to get cascade:', e)
    }
  }

  const filtered = procedures.filter(p => {
    if (filterDept && p.department_id !== filterDept) return false
    if (filterType && p.type !== filterType) return false
    return true
  })

  const getDeptName = (id: number) => departments.find(d => d.id === id)?.abbreviation || `Dept ${id}`

  return (
    <div className="flex min-h-screen">
      <Sidebar />
      <main className="flex-1 ml-64">
        <div className="p-8">
          <div className="flex items-center justify-between mb-8">
            <div>
              <h1 className="text-3xl font-bold flex items-center gap-2">
                <Stethoscope className="h-8 w-8" /> Medical Procedures
              </h1>
              <p className="text-muted-foreground">Scheduled procedures and downstream staffing impact</p>
            </div>
            <Button onClick={() => setShowModal(true)}>
              <Plus className="h-4 w-4 mr-2" /> Add Procedure
            </Button>
          </div>

          {/* Filters */}
          <div className="flex items-center gap-4 mb-6">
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
            <select
              className="px-3 py-2 border rounded-lg bg-background text-sm"
              value={filterType}
              onChange={e => setFilterType(e.target.value)}
            >
              <option value="">All Types</option>
              {PROCEDURE_TYPES.map(t => <option key={t} value={t}>{t}</option>)}
            </select>
          </div>

          {/* Table */}
          <Card>
            <CardContent className="p-0">
              <div className="overflow-x-auto">
                <table className="w-full">
                  <thead>
                    <tr className="border-b bg-muted/50">
                      <th className="text-left py-3 px-4 font-medium text-sm">Name</th>
                      <th className="text-left py-3 px-4 font-medium text-sm">Type</th>
                      <th className="text-left py-3 px-4 font-medium text-sm">Department</th>
                      <th className="text-left py-3 px-4 font-medium text-sm">Scheduled</th>
                      <th className="text-left py-3 px-4 font-medium text-sm">Duration</th>
                      <th className="text-left py-3 px-4 font-medium text-sm">Status</th>
                      <th className="text-left py-3 px-4 font-medium text-sm">Actions</th>
                    </tr>
                  </thead>
                  <tbody>
                    {loading ? (
                      <tr><td colSpan={7} className="text-center py-8 text-muted-foreground">Loading...</td></tr>
                    ) : filtered.length === 0 ? (
                      <tr><td colSpan={7} className="text-center py-8 text-muted-foreground">No procedures scheduled</td></tr>
                    ) : filtered.map(proc => (
                      <tr key={proc.id} className="border-b hover:bg-muted/30 transition-colors">
                        <td className="py-3 px-4 font-medium">{proc.name}</td>
                        <td className="py-3 px-4">
                          <span className="capitalize text-sm">{proc.type.replace('_', ' ')}</span>
                        </td>
                        <td className="py-3 px-4">{getDeptName(proc.department_id)}</td>
                        <td className="py-3 px-4 text-sm">
                          {new Date(proc.scheduled_time).toLocaleString('en-IN', { dateStyle: 'short', timeStyle: 'short' })}
                        </td>
                        <td className="py-3 px-4 text-sm">{proc.duration_minutes}m</td>
                        <td className="py-3 px-4">
                          <span className={cn('px-2 py-0.5 rounded text-xs font-medium', STATUS_COLORS[proc.status] || 'bg-gray-100')}>
                            {proc.status.replace('_', ' ')}
                          </span>
                        </td>
                        <td className="py-3 px-4">
                          <div className="flex gap-2">
                            <button
                              onClick={() => handleViewCascade(proc)}
                              className="text-xs text-blue-600 hover:underline flex items-center gap-1"
                            >
                              Cascade <ChevronRight className="h-3 w-3" />
                            </button>
                            {proc.status === 'scheduled' && (
                              <button
                                onClick={() => handleCancel(proc.id)}
                                className="text-xs text-red-600 hover:underline"
                              >
                                Cancel
                              </button>
                            )}
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </CardContent>
          </Card>

          {/* Cascade Preview Panel */}
          {cascadePreview !== null && selectedProcedure && (
            <Card className="mt-6 border-blue-200">
              <CardHeader>
                <div className="flex items-center justify-between">
                  <CardTitle className="text-base">
                    Cascade Demand — {selectedProcedure.name}
                  </CardTitle>
                  <button onClick={() => setCascadePreview(null)}>
                    <X className="h-4 w-4 text-muted-foreground" />
                  </button>
                </div>
              </CardHeader>
              <CardContent>
                {cascadePreview.length === 0 ? (
                  <p className="text-sm text-muted-foreground">No downstream cascade for this procedure type.</p>
                ) : cascadePreview.map((ev, i) => (
                  <div key={i} className="p-3 rounded-lg bg-blue-50 border border-blue-100">
                    <p className="text-sm font-medium capitalize">
                      Downstream: <span className="text-blue-700">{ev.department_type.replace('_', ' ')}</span>
                    </p>
                    <p className="text-xs text-muted-foreground mt-1">
                      Window: {new Date(ev.start_time).toLocaleTimeString('en-IN')} — {new Date(ev.end_time).toLocaleTimeString('en-IN')}
                    </p>
                    <p className="text-xs font-medium text-orange-600 mt-1">
                      Staffing multiplier: {ev.intensity_multiplier}×
                    </p>
                  </div>
                ))}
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
              <h2 className="text-lg font-semibold">Add Medical Procedure</h2>
              <button onClick={() => setShowModal(false)}><X className="h-5 w-5" /></button>
            </div>
            <div className="p-6 space-y-4">
              <div>
                <label className="text-sm font-medium block mb-1">Procedure Type</label>
                <select
                  className="w-full px-3 py-2 border rounded-lg bg-background"
                  value={form.type}
                  onChange={e => setForm(p => ({ ...p, type: e.target.value }))}
                >
                  {PROCEDURE_TYPES.map(t => <option key={t} value={t}>{t.replace('_', ' ')}</option>)}
                </select>
              </div>
              <div>
                <label className="text-sm font-medium block mb-1">Procedure Name</label>
                <input
                  className="w-full px-3 py-2 border rounded-lg bg-background"
                  value={form.name}
                  onChange={e => setForm(p => ({ ...p, name: e.target.value }))}
                  placeholder="e.g. Appendectomy"
                />
              </div>
              <div>
                <label className="text-sm font-medium block mb-1">Department</label>
                <select
                  className="w-full px-3 py-2 border rounded-lg bg-background"
                  value={form.department_id}
                  onChange={e => setForm(p => ({ ...p, department_id: e.target.value }))}
                >
                  <option value="">Select department</option>
                  {departments.map(d => (
                    <option key={d.id} value={d.id}>{d.abbreviation} — {d.name}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="text-sm font-medium block mb-1">Scheduled Time</label>
                <input
                  type="datetime-local"
                  className="w-full px-3 py-2 border rounded-lg bg-background"
                  value={form.scheduled_time}
                  onChange={e => setForm(p => ({ ...p, scheduled_time: e.target.value }))}
                />
              </div>
              <div>
                <label className="text-sm font-medium block mb-1">Duration (minutes)</label>
                <input
                  type="number"
                  className="w-full px-3 py-2 border rounded-lg bg-background"
                  value={form.duration_minutes}
                  min={15}
                  onChange={e => setForm(p => ({ ...p, duration_minutes: parseInt(e.target.value) || 60 }))}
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
              <Button onClick={handleCreate} className="flex-1" disabled={!form.name || !form.department_id || !form.scheduled_time}>
                Create Procedure
              </Button>
              <Button variant="outline" onClick={() => setShowModal(false)}>Cancel</Button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
