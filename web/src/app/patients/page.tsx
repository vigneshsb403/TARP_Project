'use client'

import { useEffect, useState } from 'react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/common/Card'
import { Button } from '@/components/common/Button'
import { Sidebar } from '@/components/layout/Sidebar'
import { api } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import { Bed, Search, Activity, AlertTriangle, Heart, Plus, LogOut, X } from 'lucide-react'
import { cn } from '@/lib/utils'

interface Patient {
  id: number
  mrn: string
  name: string
  department_id: number
  department_name?: string
  admission_date: string
  discharge_date: string | null
  diagnosis_codes: string[]
  current_acuity?: {
    news: number
    mews: number
    sofa?: number
    apache?: number
  }
}

export default function PatientsPage() {
  const { isAuthenticated, user } = useAuthStore()
  const isAdmin = user?.role === 'admin'
  const [patients, setPatients] = useState<Patient[]>([])
  const [departments, setDepartments] = useState<any[]>([])
  const [loading, setLoading] = useState(true)
  const [searchTerm, setSearchTerm] = useState('')
  const [filterDepartment, setFilterDepartment] = useState<number | null>(null)
  const [activeOnly, setActiveOnly] = useState(true)
  const [selectedPatient, setSelectedPatient] = useState<Patient | null>(null)
  const [vitals, setVitals] = useState<any[]>([])
  const [showAddForm, setShowAddForm] = useState(false)
  const [addForm, setAddForm] = useState({ name: '', mrn: '', department_id: 0, diagnosis_codes: '' })
  const [submitting, setSubmitting] = useState(false)

  useEffect(() => {
    if (!isAuthenticated) {
      window.location.href = '/'
      return
    }

    loadData()
  }, [isAuthenticated])

  useEffect(() => {
    loadPatients()
  }, [filterDepartment, activeOnly])

  useEffect(() => {
    if (selectedPatient) {
      loadPatientVitals(selectedPatient.id)
    }
  }, [selectedPatient])

  const loadData = async () => {
    try {
      const deptResponse = await api.getDepartments()
      setDepartments(deptResponse.items)
      await loadPatients()
    } catch (error) {
      console.error('Failed to load data:', error)
    }
  }

  const loadPatients = async () => {
    setLoading(true)
    try {
      const params: any = { active_only: activeOnly }
      if (filterDepartment) params.department_id = filterDepartment

      const response = await api.getPatients(params)
      setPatients(response.items)
    } catch (error) {
      console.error('Failed to load patients:', error)
    } finally {
      setLoading(false)
    }
  }

  const loadPatientVitals = async (patientId: number) => {
    try {
      const response = await api.getPatientVitals(patientId)
      setVitals(response.slice(-10))
    } catch (error) {
      console.error('Failed to load vitals:', error)
      setVitals([])
    }
  }

  const handleAddPatient = async () => {
    if (!addForm.name || !addForm.mrn || !addForm.department_id) return
    setSubmitting(true)
    try {
      const codes = addForm.diagnosis_codes
        .split(',')
        .map((c) => c.trim())
        .filter(Boolean)
      await api.createPatient({
        name: addForm.name,
        mrn: addForm.mrn,
        department_id: addForm.department_id,
        diagnosis_codes: codes,
      })
      setShowAddForm(false)
      setAddForm({ name: '', mrn: '', department_id: 0, diagnosis_codes: '' })
      await loadPatients()
    } catch (error) {
      console.error('Failed to add patient:', error)
      alert('Failed to add patient: ' + (error as Error).message)
    } finally {
      setSubmitting(false)
    }
  }

  const handleDischarge = async (patientId: number) => {
    if (!confirm('Are you sure you want to discharge this patient?')) return
    try {
      await api.dischargePatient(patientId)
      setSelectedPatient(null)
      await loadPatients()
    } catch (error) {
      console.error('Failed to discharge patient:', error)
      alert('Failed to discharge: ' + (error as Error).message)
    }
  }

  const filteredPatients = patients.filter(
    (p) =>
      p.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
      p.mrn.toLowerCase().includes(searchTerm.toLowerCase())
  )

  const getDepartmentName = (deptId: number) => {
    const dept = departments.find((d) => d.id === deptId)
    return dept?.abbreviation || 'Unknown'
  }

  const getAcuityColor = (news: number) => {
    if (news <= 4) return 'text-green-600 bg-green-100'
    if (news <= 6) return 'text-yellow-600 bg-yellow-100'
    return 'text-red-600 bg-red-100'
  }

  const getAcuityLabel = (news: number) => {
    if (news <= 4) return 'Low'
    if (news <= 6) return 'Medium'
    return 'High'
  }

  return (
    <div className="flex min-h-screen">
      <Sidebar />
      <main className="flex-1 ml-64">
        <div className="p-8">
          {/* Header */}
          <div className="flex items-center justify-between mb-8">
            <div>
              <h1 className="text-3xl font-bold">Patients</h1>
              <p className="text-muted-foreground">
                Monitor patient census and acuity levels
              </p>
            </div>
            {isAdmin && (
              <Button onClick={() => setShowAddForm(true)}>
                <Plus className="h-4 w-4 mr-2" />
                Add Patient
              </Button>
            )}
          </div>

          {/* Add Patient Modal */}
          {showAddForm && (
            <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50">
              <Card className="w-full max-w-md mx-4">
                <CardHeader className="flex flex-row items-center justify-between">
                  <CardTitle>Add New Patient</CardTitle>
                  <button onClick={() => setShowAddForm(false)} className="text-muted-foreground hover:text-foreground">
                    <X className="h-5 w-5" />
                  </button>
                </CardHeader>
                <CardContent>
                  <div className="space-y-4">
                    <div>
                      <label className="text-sm font-medium">Patient Name *</label>
                      <input
                        type="text"
                        value={addForm.name}
                        onChange={(e) => setAddForm({ ...addForm, name: e.target.value })}
                        placeholder="Full name"
                        className="w-full mt-1 px-3 py-2 border rounded-lg bg-background"
                      />
                    </div>
                    <div>
                      <label className="text-sm font-medium">MRN (Medical Record Number) *</label>
                      <input
                        type="text"
                        value={addForm.mrn}
                        onChange={(e) => setAddForm({ ...addForm, mrn: e.target.value })}
                        placeholder="e.g. MRN-2026-001"
                        className="w-full mt-1 px-3 py-2 border rounded-lg bg-background"
                      />
                    </div>
                    <div>
                      <label className="text-sm font-medium">Department *</label>
                      <select
                        value={addForm.department_id || ''}
                        onChange={(e) => setAddForm({ ...addForm, department_id: Number(e.target.value) })}
                        className="w-full mt-1 px-3 py-2 border rounded-lg bg-background"
                      >
                        <option value="">Select department</option>
                        {departments.map((dept) => (
                          <option key={dept.id} value={dept.id}>
                            {dept.abbreviation} - {dept.name}
                          </option>
                        ))}
                      </select>
                    </div>
                    <div>
                      <label className="text-sm font-medium">Diagnosis Codes</label>
                      <input
                        type="text"
                        value={addForm.diagnosis_codes}
                        onChange={(e) => setAddForm({ ...addForm, diagnosis_codes: e.target.value })}
                        placeholder="Comma-separated, e.g. J18.9, I50.9"
                        className="w-full mt-1 px-3 py-2 border rounded-lg bg-background"
                      />
                    </div>
                    <div className="flex gap-2 pt-2">
                      <Button
                        onClick={handleAddPatient}
                        disabled={submitting || !addForm.name || !addForm.mrn || !addForm.department_id}
                        className="flex-1"
                      >
                        {submitting ? 'Adding...' : 'Add Patient'}
                      </Button>
                      <Button variant="outline" onClick={() => setShowAddForm(false)}>
                        Cancel
                      </Button>
                    </div>
                  </div>
                </CardContent>
              </Card>
            </div>
          )}

          {/* Summary Cards */}
          <div className="grid grid-cols-1 md:grid-cols-4 gap-4 mb-8">
            <Card>
              <CardContent className="pt-6">
                <div className="flex items-center gap-4">
                  <div className="p-3 rounded-lg bg-blue-100">
                    <Bed className="h-6 w-6 text-blue-600" />
                  </div>
                  <div>
                    <p className="text-sm text-muted-foreground">Total Patients</p>
                    <p className="text-2xl font-bold">{patients.length}</p>
                  </div>
                </div>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="pt-6">
                <div className="flex items-center gap-4">
                  <div className="p-3 rounded-lg bg-green-100">
                    <Activity className="h-6 w-6 text-green-600" />
                  </div>
                  <div>
                    <p className="text-sm text-muted-foreground">Low Acuity</p>
                    <p className="text-2xl font-bold">
                      {patients.filter((p) => (p.current_acuity?.news || 0) <= 4).length}
                    </p>
                  </div>
                </div>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="pt-6">
                <div className="flex items-center gap-4">
                  <div className="p-3 rounded-lg bg-yellow-100">
                    <AlertTriangle className="h-6 w-6 text-yellow-600" />
                  </div>
                  <div>
                    <p className="text-sm text-muted-foreground">Medium Acuity</p>
                    <p className="text-2xl font-bold">
                      {
                        patients.filter(
                          (p) =>
                            (p.current_acuity?.news || 0) > 4 &&
                            (p.current_acuity?.news || 0) <= 6
                        ).length
                      }
                    </p>
                  </div>
                </div>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="pt-6">
                <div className="flex items-center gap-4">
                  <div className="p-3 rounded-lg bg-red-100">
                    <AlertTriangle className="h-6 w-6 text-red-600" />
                  </div>
                  <div>
                    <p className="text-sm text-muted-foreground">High Acuity</p>
                    <p className="text-2xl font-bold">
                      {patients.filter((p) => (p.current_acuity?.news || 0) > 6).length}
                    </p>
                  </div>
                </div>
              </CardContent>
            </Card>
          </div>

          {/* Filters */}
          <div className="flex items-center gap-4 mb-6">
            <div className="relative flex-1 max-w-md">
              <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 h-4 w-4 text-muted-foreground" />
              <input
                type="text"
                placeholder="Search by name or MRN..."
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                className="w-full pl-10 pr-4 py-2 border rounded-lg bg-background"
              />
            </div>

            <select
              value={filterDepartment || ''}
              onChange={(e) =>
                setFilterDepartment(e.target.value ? Number(e.target.value) : null)
              }
              className="px-3 py-2 border rounded-lg bg-background"
            >
              <option value="">All Departments</option>
              {departments.map((dept) => (
                <option key={dept.id} value={dept.id}>
                  {dept.abbreviation}
                </option>
              ))}
            </select>

            <label className="flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={activeOnly}
                onChange={(e) => setActiveOnly(e.target.checked)}
                className="h-4 w-4"
              />
              <span className="text-sm">Active patients only</span>
            </label>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            {/* Patient List */}
            <div className="lg:col-span-2">
              <Card>
                <CardHeader>
                  <CardTitle>Patient Census</CardTitle>
                </CardHeader>
                <CardContent>
                  {loading ? (
                    <div className="space-y-4">
                      {[1, 2, 3, 4, 5].map((i) => (
                        <div key={i} className="h-16 bg-muted rounded animate-pulse" />
                      ))}
                    </div>
                  ) : (
                    <div className="space-y-2">
                      {filteredPatients.map((patient) => (
                        <div
                          key={patient.id}
                          onClick={() => setSelectedPatient(patient)}
                          className={cn(
                            'flex items-center justify-between p-4 rounded-lg border cursor-pointer transition-colors',
                            selectedPatient?.id === patient.id
                              ? 'border-primary bg-primary/5'
                              : 'hover:bg-muted/50'
                          )}
                        >
                          <div className="flex items-center gap-4">
                            <div className="h-10 w-10 rounded-full bg-muted flex items-center justify-center">
                              <Bed className="h-5 w-5 text-muted-foreground" />
                            </div>
                            <div>
                              <p className="font-medium">{patient.name}</p>
                              <p className="text-sm text-muted-foreground">
                                MRN: {patient.mrn} •{' '}
                                {getDepartmentName(patient.department_id)}
                              </p>
                            </div>
                          </div>
                          <div className="flex items-center gap-3">
                            {patient.current_acuity && (
                              <span
                                className={cn(
                                  'px-2 py-1 rounded-full text-xs font-medium',
                                  getAcuityColor(patient.current_acuity.news)
                                )}
                              >
                                NEWS: {patient.current_acuity.news}
                              </span>
                            )}
                            <span className="text-sm text-muted-foreground">
                              Admitted:{' '}
                              {new Date(patient.admission_date).toLocaleDateString('en-IN')}
                            </span>
                          </div>
                        </div>
                      ))}
                      {filteredPatients.length === 0 && (
                        <p className="text-center text-muted-foreground py-8">
                          No patients found
                        </p>
                      )}
                    </div>
                  )}
                </CardContent>
              </Card>
            </div>

            {/* Patient Details */}
            <div>
              <Card>
                <CardHeader>
                  <CardTitle>Patient Details</CardTitle>
                </CardHeader>
                <CardContent>
                  {selectedPatient ? (
                    <div className="space-y-6">
                      <div className="flex items-start justify-between">
                        <div>
                          <h3 className="text-lg font-semibold">{selectedPatient.name}</h3>
                          <p className="text-muted-foreground">MRN: {selectedPatient.mrn}</p>
                        </div>
                        {isAdmin && !selectedPatient.discharge_date && (
                          <Button
                            variant="outline"
                            size="sm"
                            className="text-red-600 border-red-200 hover:bg-red-50"
                            onClick={() => handleDischarge(selectedPatient.id)}
                          >
                            <LogOut className="h-4 w-4 mr-1" />
                            Discharge
                          </Button>
                        )}
                      </div>

                      <div className="grid grid-cols-2 gap-4">
                        <div>
                          <p className="text-sm text-muted-foreground">Department</p>
                          <p className="font-medium">
                            {getDepartmentName(selectedPatient.department_id)}
                          </p>
                        </div>
                        <div>
                          <p className="text-sm text-muted-foreground">Admitted</p>
                          <p className="font-medium">
                            {new Date(selectedPatient.admission_date).toLocaleDateString(
                              'en-IN'
                            )}
                          </p>
                        </div>
                      </div>

                      {selectedPatient.current_acuity && (
                        <div>
                          <p className="text-sm text-muted-foreground mb-2">Acuity Scores</p>
                          <div className="grid grid-cols-2 gap-2">
                            <div className="p-3 rounded-lg border">
                              <p className="text-xs text-muted-foreground">NEWS</p>
                              <p
                                className={cn(
                                  'text-xl font-bold',
                                  getAcuityColor(selectedPatient.current_acuity.news).split(
                                    ' '
                                  )[0]
                                )}
                              >
                                {selectedPatient.current_acuity.news}
                              </p>
                            </div>
                            <div className="p-3 rounded-lg border">
                              <p className="text-xs text-muted-foreground">MEWS</p>
                              <p className="text-xl font-bold">
                                {selectedPatient.current_acuity.mews}
                              </p>
                            </div>
                            {selectedPatient.current_acuity.sofa !== undefined && (
                              <div className="p-3 rounded-lg border">
                                <p className="text-xs text-muted-foreground">SOFA</p>
                                <p className="text-xl font-bold">
                                  {selectedPatient.current_acuity.sofa}
                                </p>
                              </div>
                            )}
                            {selectedPatient.current_acuity.apache !== undefined && (
                              <div className="p-3 rounded-lg border">
                                <p className="text-xs text-muted-foreground">APACHE</p>
                                <p className="text-xl font-bold">
                                  {selectedPatient.current_acuity.apache}
                                </p>
                              </div>
                            )}
                          </div>
                        </div>
                      )}

                      {selectedPatient.diagnosis_codes.length > 0 && (
                        <div>
                          <p className="text-sm text-muted-foreground mb-2">Diagnoses</p>
                          <div className="flex flex-wrap gap-1">
                            {selectedPatient.diagnosis_codes.map((code) => (
                              <span
                                key={code}
                                className="px-2 py-1 bg-muted rounded text-xs"
                              >
                                {code}
                              </span>
                            ))}
                          </div>
                        </div>
                      )}

                      {vitals.length > 0 && (
                        <div>
                          <p className="text-sm text-muted-foreground mb-2">
                            Latest Vitals
                          </p>
                          <div className="grid grid-cols-2 gap-2 text-sm">
                            <div className="flex items-center gap-2">
                              <Heart className="h-4 w-4 text-red-500" />
                              <span>HR: {vitals[vitals.length - 1]?.hr} bpm</span>
                            </div>
                            <div className="flex items-center gap-2">
                              <Activity className="h-4 w-4 text-blue-500" />
                              <span>
                                BP: {vitals[vitals.length - 1]?.sbp}/
                                {vitals[vitals.length - 1]?.dbp}
                              </span>
                            </div>
                            <div>SpO2: {vitals[vitals.length - 1]?.spo2}%</div>
                            <div>RR: {vitals[vitals.length - 1]?.rr}/min</div>
                            <div>Temp: {vitals[vitals.length - 1]?.temp}°C</div>
                          </div>
                        </div>
                      )}
                    </div>
                  ) : (
                    <div className="text-center py-8 text-muted-foreground">
                      <Bed className="h-12 w-12 mx-auto mb-4" />
                      <p>Select a patient to view details</p>
                    </div>
                  )}
                </CardContent>
              </Card>
            </div>
          </div>
        </div>
      </main>
    </div>
  )
}
