'use client'

import { useEffect, useState } from 'react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/common/Card'
import { Button } from '@/components/common/Button'
import { Sidebar } from '@/components/layout/Sidebar'
import { api } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import { ShieldAlert, Plus, X, CheckCircle } from 'lucide-react'
import { cn } from '@/lib/utils'

const SEVERITY_COLORS: Record<string, string> = {
  watch: 'bg-yellow-100 text-yellow-800 border-yellow-300',
  warning: 'bg-orange-100 text-orange-800 border-orange-300',
  alert: 'bg-red-100 text-red-800 border-red-300',
  critical: 'bg-red-200 text-red-900 border-red-500',
}

const SEVERITY_BG: Record<string, string> = {
  watch: 'border-l-yellow-400',
  warning: 'border-l-orange-400',
  alert: 'border-l-red-400',
  critical: 'border-l-red-700',
}

interface Outbreak {
  id: number
  department_id: number
  pathogen: string
  severity: string
  status: string
  start_time: string
  end_time?: string
  acuity_multiplier: number
  staffing_floor_multiplier: number
  notes?: string
}

export default function OutbreaksPage() {
  const { isAuthenticated } = useAuthStore()
  const [outbreaks, setOutbreaks] = useState<Outbreak[]>([])
  const [departments, setDepartments] = useState<any[]>([])
  const [loading, setLoading] = useState(true)
  const [showModal, setShowModal] = useState(false)
  const [form, setForm] = useState({
    department_id: '',
    pathogen: '',
    severity: 'warning',
    acuity_multiplier: 1.2,
    staffing_floor_multiplier: 1.3,
    notes: '',
  })

  useEffect(() => {
    if (!isAuthenticated) { window.location.href = '/'; return }
    loadData()
  }, [isAuthenticated])

  const loadData = async () => {
    try {
      const [obsResp, deptsResp] = await Promise.all([
        api.listOutbreaks(),
        api.getDepartments(),
      ])
      setOutbreaks(obsResp.items)
      setDepartments(deptsResp.items)
    } catch (e) {
      console.error('Failed to load outbreaks:', e)
    } finally {
      setLoading(false)
    }
  }

  const handleCreate = async () => {
    try {
      await api.createOutbreak({
        ...form,
        department_id: parseInt(form.department_id),
      })
      setShowModal(false)
      setForm({ department_id: '', pathogen: '', severity: 'warning', acuity_multiplier: 1.2, staffing_floor_multiplier: 1.3, notes: '' })
      loadData()
    } catch (e) {
      console.error('Failed to create outbreak:', e)
    }
  }

  const handleResolve = async (id: number) => {
    await api.resolveOutbreak(id)
    loadData()
  }

  const active = outbreaks.filter(o => o.status === 'active')
  const historical = outbreaks.filter(o => o.status !== 'active')
  const getDeptName = (id: number) => departments.find(d => d.id === id)?.abbreviation || `Dept ${id}`

  return (
    <div className="flex min-h-screen">
      <Sidebar />
      <main className="flex-1 ml-64">
        <div className="p-8">
          <div className="flex items-center justify-between mb-8">
            <div>
              <h1 className="text-3xl font-bold flex items-center gap-2">
                <ShieldAlert className="h-8 w-8" /> Infection Outbreaks
              </h1>
              <p className="text-muted-foreground">Monitor active outbreaks and their impact on staffing</p>
            </div>
            <Button onClick={() => setShowModal(true)}>
              <Plus className="h-4 w-4 mr-2" /> Report Outbreak
            </Button>
          </div>

          {/* Active Outbreaks */}
          <div className="mb-8">
            <h2 className="text-lg font-semibold mb-4">Active Outbreaks ({active.length})</h2>
            {loading ? (
              <div className="text-muted-foreground">Loading...</div>
            ) : active.length === 0 ? (
              <div className="text-center py-8 border rounded-lg text-muted-foreground bg-muted/30">
                <CheckCircle className="h-10 w-10 mx-auto mb-2 text-green-500" />
                No active outbreaks
              </div>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {active.map(ob => (
                  <div
                    key={ob.id}
                    className={cn(
                      'rounded-lg border-l-4 border p-5 flex flex-col gap-3',
                      SEVERITY_BG[ob.severity] || 'border-l-gray-400'
                    )}
                  >
                    <div className="flex items-start justify-between">
                      <div>
                        <div className="flex items-center gap-2 mb-1">
                          <span className={cn('px-2 py-0.5 rounded text-xs font-semibold uppercase border', SEVERITY_COLORS[ob.severity])}>
                            {ob.severity}
                          </span>
                          <span className="font-semibold">{ob.pathogen}</span>
                        </div>
                        <p className="text-sm text-muted-foreground">
                          {getDeptName(ob.department_id)} • Started {new Date(ob.start_time).toLocaleString('en-IN', { dateStyle: 'short', timeStyle: 'short' })}
                        </p>
                      </div>
                      <Button variant="outline" onClick={() => handleResolve(ob.id)} className="text-xs h-8">
                        <CheckCircle className="h-3 w-3 mr-1" /> Resolve
                      </Button>
                    </div>
                    <div className="grid grid-cols-2 gap-3 text-sm">
                      <div className="bg-orange-50 rounded p-2">
                        <p className="text-muted-foreground text-xs">Acuity multiplier</p>
                        <p className="font-bold text-orange-700">{ob.acuity_multiplier}×</p>
                      </div>
                      <div className="bg-red-50 rounded p-2">
                        <p className="text-muted-foreground text-xs">Staffing floor</p>
                        <p className="font-bold text-red-700">{ob.staffing_floor_multiplier}×</p>
                      </div>
                    </div>
                    {ob.notes && (
                      <p className="text-xs text-muted-foreground italic">{ob.notes}</p>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Historical */}
          {historical.length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle>Historical Outbreaks</CardTitle>
              </CardHeader>
              <CardContent className="p-0">
                <table className="w-full">
                  <thead>
                    <tr className="border-b bg-muted/50">
                      <th className="text-left py-3 px-4 text-sm font-medium">Pathogen</th>
                      <th className="text-left py-3 px-4 text-sm font-medium">Department</th>
                      <th className="text-left py-3 px-4 text-sm font-medium">Severity</th>
                      <th className="text-left py-3 px-4 text-sm font-medium">Status</th>
                      <th className="text-left py-3 px-4 text-sm font-medium">Duration</th>
                    </tr>
                  </thead>
                  <tbody>
                    {historical.map(ob => (
                      <tr key={ob.id} className="border-b hover:bg-muted/30">
                        <td className="py-3 px-4 font-medium">{ob.pathogen}</td>
                        <td className="py-3 px-4 text-sm">{getDeptName(ob.department_id)}</td>
                        <td className="py-3 px-4">
                          <span className={cn('px-2 py-0.5 rounded text-xs font-medium border', SEVERITY_COLORS[ob.severity])}>
                            {ob.severity}
                          </span>
                        </td>
                        <td className="py-3 px-4 text-sm capitalize">{ob.status}</td>
                        <td className="py-3 px-4 text-sm text-muted-foreground">
                          {new Date(ob.start_time).toLocaleDateString('en-IN')}
                          {ob.end_time && ` → ${new Date(ob.end_time).toLocaleDateString('en-IN')}`}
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
              <h2 className="text-lg font-semibold">Report Infection Outbreak</h2>
              <button onClick={() => setShowModal(false)}><X className="h-5 w-5" /></button>
            </div>
            <div className="p-6 space-y-4">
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
              <div>
                <label className="text-sm font-medium block mb-1">Pathogen</label>
                <input
                  className="w-full px-3 py-2 border rounded-lg bg-background"
                  value={form.pathogen}
                  onChange={e => setForm(p => ({ ...p, pathogen: e.target.value }))}
                  placeholder="e.g. MRSA, C. diff, COVID-19"
                />
              </div>
              <div>
                <label className="text-sm font-medium block mb-1">Severity</label>
                <select
                  className="w-full px-3 py-2 border rounded-lg bg-background"
                  value={form.severity}
                  onChange={e => setForm(p => ({ ...p, severity: e.target.value }))}
                >
                  <option value="watch">Watch</option>
                  <option value="warning">Warning</option>
                  <option value="alert">Alert</option>
                  <option value="critical">Critical</option>
                </select>
              </div>
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="text-sm font-medium block mb-1">Acuity Multiplier</label>
                  <input
                    type="number"
                    step="0.1"
                    min="1.0"
                    max="3.0"
                    className="w-full px-3 py-2 border rounded-lg bg-background"
                    value={form.acuity_multiplier}
                    onChange={e => setForm(p => ({ ...p, acuity_multiplier: parseFloat(e.target.value) || 1.2 }))}
                  />
                </div>
                <div>
                  <label className="text-sm font-medium block mb-1">Staffing Floor</label>
                  <input
                    type="number"
                    step="0.1"
                    min="1.0"
                    max="3.0"
                    className="w-full px-3 py-2 border rounded-lg bg-background"
                    value={form.staffing_floor_multiplier}
                    onChange={e => setForm(p => ({ ...p, staffing_floor_multiplier: parseFloat(e.target.value) || 1.3 }))}
                  />
                </div>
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
                disabled={!form.pathogen || !form.department_id}
              >
                Report Outbreak
              </Button>
              <Button variant="outline" onClick={() => setShowModal(false)}>Cancel</Button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
