'use client'

import { useEffect, useState } from 'react'
import { Sidebar } from '@/components/layout/Sidebar'
import { Button } from '@/components/common/Button'
import { api } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import { BedDouble, Plus, X, UserCog } from 'lucide-react'
import { cn } from '@/lib/utils'

type BedState = 'available' | 'occupied_with_staff' | 'occupied_no_staff'

interface Bed {
  id: number
  department_id: number
  label: string
  staff_id: number | null
  staff_name: string | null
  patient_id: number | null
  patient_name: string | null
  state: BedState
}

const STATE_CLASSES: Record<BedState, string> = {
  available: 'bg-gray-100 border-gray-300 hover:border-gray-400',
  occupied_with_staff: 'bg-green-50 border-green-400 hover:border-green-500',
  occupied_no_staff: 'bg-red-50 border-red-400 hover:border-red-500',
}

const STATE_LABEL: Record<BedState, string> = {
  available: 'Available',
  occupied_with_staff: 'Occupied',
  occupied_no_staff: 'No Staff',
}

const STATE_BADGE: Record<BedState, string> = {
  available: 'bg-gray-200 text-gray-700',
  occupied_with_staff: 'bg-green-100 text-green-800',
  occupied_no_staff: 'bg-red-100 text-red-800',
}

export default function BedsPage() {
  const { isAuthenticated } = useAuthStore()
  const [beds, setBeds] = useState<Bed[]>([])
  const [departments, setDepartments] = useState<any[]>([])
  const [staffByDept, setStaffByDept] = useState<Record<number, any[]>>({})
  const [loading, setLoading] = useState(true)
  const [filterDept, setFilterDept] = useState<number | ''>('')

  // Add Bed modal
  const [showAdd, setShowAdd] = useState(false)
  const [addForm, setAddForm] = useState({ department_id: '', label: '' })
  const [addSaving, setAddSaving] = useState(false)

  // Reassign modal
  const [reassignBed, setReassignBed] = useState<Bed | null>(null)
  const [reassignStaffId, setReassignStaffId] = useState<string>('')
  const [reassignSaving, setReassignSaving] = useState(false)

  useEffect(() => {
    if (!isAuthenticated) { window.location.href = '/'; return }
    loadData()
  }, [isAuthenticated])

  const loadData = async (deptId?: number | '') => {
    try {
      const [bedsResp, deptsResp] = await Promise.all([
        api.listBeds(deptId ? { department_id: deptId as number } : undefined),
        api.getDepartments(),
      ])
      setBeds(bedsResp.items)
      setDepartments(deptsResp.items)
    } catch (e) {
      console.error('Failed to load beds:', e)
    } finally {
      setLoading(false)
    }
  }

  const handleFilterChange = (deptId: number | '') => {
    setFilterDept(deptId)
    setLoading(true)
    loadData(deptId)
  }

  const getStaffForDept = async (deptId: number): Promise<any[]> => {
    if (staffByDept[deptId]) return staffByDept[deptId]
    try {
      const resp = await api.getStaff({ department_id: deptId })
      setStaffByDept(prev => ({ ...prev, [deptId]: resp.items }))
      return resp.items
    } catch {
      return []
    }
  }

  const openReassign = async (bed: Bed) => {
    setReassignBed(bed)
    setReassignStaffId(bed.staff_id != null ? String(bed.staff_id) : '')
    await getStaffForDept(bed.department_id)
  }

  const handleReassign = async () => {
    if (!reassignBed) return
    setReassignSaving(true)
    try {
      await api.updateBed(reassignBed.id, {
        staff_id: reassignStaffId === '' ? null : parseInt(reassignStaffId),
      })
      setReassignBed(null)
      await loadData(filterDept)
    } catch (e) {
      console.error('Failed to reassign:', e)
    } finally {
      setReassignSaving(false)
    }
  }

  const handleAddBed = async () => {
    if (!addForm.department_id || !addForm.label.trim()) return
    setAddSaving(true)
    try {
      await api.createBed({
        department_id: parseInt(addForm.department_id),
        label: addForm.label.trim(),
      })
      setShowAdd(false)
      setAddForm({ department_id: '', label: '' })
      await loadData(filterDept)
    } catch (e) {
      console.error('Failed to create bed:', e)
    } finally {
      setAddSaving(false)
    }
  }

  const getDeptName = (id: number) =>
    departments.find(d => d.id === id)?.abbreviation || `Dept ${id}`

  const displayedBeds = beds

  // Group by department for display
  const grouped: Record<number, Bed[]> = {}
  for (const b of displayedBeds) {
    if (!grouped[b.department_id]) grouped[b.department_id] = []
    grouped[b.department_id].push(b)
  }

  return (
    <div className="flex min-h-screen">
      <Sidebar />
      <main className="flex-1 ml-64">
        <div className="p-8">
          {/* Header */}
          <div className="flex items-center justify-between mb-6">
            <div>
              <h1 className="text-3xl font-bold flex items-center gap-2">
                <BedDouble className="h-8 w-8" /> Bed Management
              </h1>
              <p className="text-muted-foreground">Visual overview of bed allocation and staff assignments</p>
            </div>
            <Button onClick={() => setShowAdd(true)}>
              <Plus className="h-4 w-4 mr-2" /> Add Bed
            </Button>
          </div>

          {/* Filters + Legend */}
          <div className="flex items-center justify-between mb-6 flex-wrap gap-4">
            <div className="flex items-center gap-2">
              <label className="text-sm font-medium">Department:</label>
              <select
                className="px-3 py-1.5 border rounded-lg bg-background text-sm"
                value={filterDept}
                onChange={e => handleFilterChange(e.target.value === '' ? '' : parseInt(e.target.value))}
              >
                <option value="">All departments</option>
                {departments.map(d => (
                  <option key={d.id} value={d.id}>{d.abbreviation} — {d.name}</option>
                ))}
              </select>
            </div>

            {/* Legend */}
            <div className="flex items-center gap-4 text-sm">
              <div className="flex items-center gap-1.5">
                <div className="w-4 h-4 rounded bg-gray-200 border border-gray-300" />
                <span className="text-muted-foreground">Available</span>
              </div>
              <div className="flex items-center gap-1.5">
                <div className="w-4 h-4 rounded bg-green-100 border border-green-400" />
                <span className="text-muted-foreground">Occupied + Staff</span>
              </div>
              <div className="flex items-center gap-1.5">
                <div className="w-4 h-4 rounded bg-red-100 border border-red-400" />
                <span className="text-muted-foreground">Occupied, No Staff</span>
              </div>
            </div>
          </div>

          {/* Bed Grid */}
          {loading ? (
            <div className="text-muted-foreground py-12 text-center">Loading beds…</div>
          ) : displayedBeds.length === 0 ? (
            <div className="text-center py-16 border rounded-lg bg-muted/30 text-muted-foreground">
              <BedDouble className="h-12 w-12 mx-auto mb-3 opacity-40" />
              <p className="font-medium">No beds found</p>
              <p className="text-sm">Add a bed to get started</p>
            </div>
          ) : (
            Object.entries(grouped).map(([deptId, deptBeds]) => (
              <div key={deptId} className="mb-8">
                <h2 className="text-base font-semibold mb-3 text-muted-foreground uppercase tracking-wide">
                  {getDeptName(parseInt(deptId))}
                  <span className="ml-2 text-xs font-normal normal-case">
                    {deptBeds.filter(b => b.state === 'available').length}/{deptBeds.length} available
                  </span>
                </h2>
                <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 xl:grid-cols-6 gap-3">
                  {deptBeds.map(bed => (
                    <button
                      key={bed.id}
                      onClick={() => openReassign(bed)}
                      className={cn(
                        'rounded-xl border-2 p-4 text-left transition-all cursor-pointer',
                        STATE_CLASSES[bed.state]
                      )}
                    >
                      <div className="flex items-start justify-between mb-2">
                        <span className="font-semibold text-sm">{bed.label}</span>
                        <span className={cn('text-xs px-1.5 py-0.5 rounded font-medium', STATE_BADGE[bed.state])}>
                          {STATE_LABEL[bed.state]}
                        </span>
                      </div>

                      {bed.patient_id ? (
                        <p className="text-xs text-muted-foreground truncate">
                          {bed.patient_name || `Patient #${bed.patient_id}`}
                        </p>
                      ) : (
                        <p className="text-xs text-muted-foreground italic">Empty</p>
                      )}

                      <div className="mt-2 flex items-center gap-1">
                        <UserCog className="h-3 w-3 text-muted-foreground flex-shrink-0" />
                        <p className="text-xs text-muted-foreground truncate">
                          {bed.staff_name || 'Unassigned'}
                        </p>
                      </div>
                    </button>
                  ))}
                </div>
              </div>
            ))
          )}
        </div>
      </main>

      {/* Add Bed Modal */}
      {showAdd && (
        <div className="fixed inset-0 bg-black/50 z-50 flex items-center justify-center p-4">
          <div className="bg-background rounded-xl w-full max-w-sm shadow-2xl">
            <div className="flex items-center justify-between p-5 border-b">
              <h2 className="text-base font-semibold">Add New Bed</h2>
              <button onClick={() => setShowAdd(false)}><X className="h-5 w-5" /></button>
            </div>
            <div className="p-5 space-y-4">
              <div>
                <label className="text-sm font-medium block mb-1">Department</label>
                <select
                  className="w-full px-3 py-2 border rounded-lg bg-background text-sm"
                  value={addForm.department_id}
                  onChange={e => setAddForm(p => ({ ...p, department_id: e.target.value }))}
                >
                  <option value="">Select department</option>
                  {departments.map(d => (
                    <option key={d.id} value={d.id}>{d.abbreviation} — {d.name}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="text-sm font-medium block mb-1">Bed Label</label>
                <input
                  className="w-full px-3 py-2 border rounded-lg bg-background text-sm"
                  placeholder="e.g. ICU-01, WARD-A3"
                  maxLength={20}
                  value={addForm.label}
                  onChange={e => setAddForm(p => ({ ...p, label: e.target.value }))}
                />
              </div>
            </div>
            <div className="flex gap-3 p-5 border-t">
              <Button
                className="flex-1"
                disabled={!addForm.department_id || !addForm.label.trim() || addSaving}
                onClick={handleAddBed}
              >
                {addSaving ? 'Creating…' : 'Create Bed'}
              </Button>
              <Button variant="outline" onClick={() => setShowAdd(false)}>Cancel</Button>
            </div>
          </div>
        </div>
      )}

      {/* Reassign Staff Modal */}
      {reassignBed && (
        <div className="fixed inset-0 bg-black/50 z-50 flex items-center justify-center p-4">
          <div className="bg-background rounded-xl w-full max-w-sm shadow-2xl">
            <div className="flex items-center justify-between p-5 border-b">
              <h2 className="text-base font-semibold">
                Reassign Staff — {reassignBed.label}
              </h2>
              <button onClick={() => setReassignBed(null)}><X className="h-5 w-5" /></button>
            </div>
            <div className="p-5 space-y-3">
              {reassignBed.patient_name && (
                <p className="text-sm text-muted-foreground">
                  Patient: <span className="font-medium text-foreground">{reassignBed.patient_name}</span>
                </p>
              )}
              <div>
                <label className="text-sm font-medium block mb-1">Assigned Staff</label>
                <select
                  className="w-full px-3 py-2 border rounded-lg bg-background text-sm"
                  value={reassignStaffId}
                  onChange={e => setReassignStaffId(e.target.value)}
                >
                  <option value="">Unassigned</option>
                  {(staffByDept[reassignBed.department_id] || []).map((s: any) => (
                    <option key={s.id} value={s.id}>
                      {s.name} ({s.role})
                    </option>
                  ))}
                </select>
              </div>
            </div>
            <div className="flex gap-3 p-5 border-t">
              <Button
                className="flex-1"
                disabled={reassignSaving}
                onClick={handleReassign}
              >
                {reassignSaving ? 'Saving…' : 'Save'}
              </Button>
              <Button variant="outline" onClick={() => setReassignBed(null)}>Cancel</Button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
