'use client'

import { useEffect, useState } from 'react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/common/Card'
import { Button } from '@/components/common/Button'
import { Sidebar } from '@/components/layout/Sidebar'
import { api } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import { Users, Search, Clock, Award, Plus, X, Trash2 } from 'lucide-react'
import { cn } from '@/lib/utils'

interface StaffMember {
  id: number
  employee_id: string
  name: string
  role: string
  department_id: number
  department_name?: string
  skills: string[]
  certifications: string[]
  max_hours_weekly: number
  is_active: boolean
}

interface StaffFormData {
  employee_id: string
  name: string
  role: string
  department_id: number | ''
  skills: string
  certifications: string
  max_hours_weekly: number
}

const emptyForm: StaffFormData = {
  employee_id: '',
  name: '',
  role: 'nurse',
  department_id: '',
  skills: '',
  certifications: '',
  max_hours_weekly: 48,
}

export default function StaffPage() {
  const { isAuthenticated } = useAuthStore()
  const [staff, setStaff] = useState<StaffMember[]>([])
  const [departments, setDepartments] = useState<any[]>([])
  const [loading, setLoading] = useState(true)
  const [searchTerm, setSearchTerm] = useState('')
  const [filterDepartment, setFilterDepartment] = useState<number | null>(null)
  const [filterRole, setFilterRole] = useState<string>('')
  const [selectedStaff, setSelectedStaff] = useState<StaffMember | null>(null)

  // Modal state
  const [showModal, setShowModal] = useState(false)
  const [editingStaff, setEditingStaff] = useState<StaffMember | null>(null)
  const [formData, setFormData] = useState<StaffFormData>(emptyForm)
  const [formError, setFormError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  useEffect(() => {
    if (!isAuthenticated) {
      window.location.href = '/'
      return
    }

    loadData()
  }, [isAuthenticated])

  useEffect(() => {
    loadStaff()
  }, [filterDepartment, filterRole])

  const loadData = async () => {
    try {
      const deptResponse = await api.getDepartments()
      setDepartments(deptResponse.items)
      await loadStaff()
    } catch (error) {
      console.error('Failed to load data:', error)
    }
  }

  const loadStaff = async () => {
    setLoading(true)
    try {
      const params: any = {}
      if (filterDepartment) params.department_id = filterDepartment
      if (filterRole) params.role = filterRole

      const response = await api.getStaff(params)
      setStaff(response.items)
    } catch (error) {
      console.error('Failed to load staff:', error)
    } finally {
      setLoading(false)
    }
  }

  const openAddModal = () => {
    setEditingStaff(null)
    setFormData(emptyForm)
    setFormError('')
    setShowModal(true)
  }

  const openEditModal = (member: StaffMember) => {
    setEditingStaff(member)
    setFormData({
      employee_id: member.employee_id,
      name: member.name,
      role: member.role,
      department_id: member.department_id,
      skills: member.skills.join(', '),
      certifications: member.certifications.join(', '),
      max_hours_weekly: member.max_hours_weekly,
    })
    setFormError('')
    setShowModal(true)
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setFormError('')
    setSubmitting(true)

    try {
      const payload = {
        employee_id: formData.employee_id,
        name: formData.name,
        role: formData.role,
        department_id: Number(formData.department_id),
        skills: formData.skills ? formData.skills.split(',').map(s => s.trim()).filter(Boolean) : [],
        certifications: formData.certifications ? formData.certifications.split(',').map(s => s.trim()).filter(Boolean) : [],
        max_hours_weekly: formData.max_hours_weekly,
      }

      if (editingStaff) {
        await api.updateStaff(editingStaff.id, payload)
      } else {
        await api.createStaff(payload)
      }

      setShowModal(false)
      await loadStaff()
      if (editingStaff && selectedStaff?.id === editingStaff.id) {
        setSelectedStaff(null)
      }
    } catch (err: any) {
      setFormError(err.message || 'Failed to save staff member')
    } finally {
      setSubmitting(false)
    }
  }

  const handleDelete = async (id: number) => {
    if (!confirm('Are you sure you want to delete this staff member?')) return
    try {
      await api.deleteStaff(id)
      if (selectedStaff?.id === id) setSelectedStaff(null)
      await loadStaff()
    } catch (err: any) {
      alert(err.message || 'Failed to delete staff member')
    }
  }

  const filteredStaff = staff.filter((s) =>
    s.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
    s.employee_id.toLowerCase().includes(searchTerm.toLowerCase())
  )

  const getDepartmentName = (deptId: number) => {
    const dept = departments.find((d) => d.id === deptId)
    return dept?.abbreviation || 'Unknown'
  }

  const roleColors: Record<string, string> = {
    nurse: 'bg-blue-100 text-blue-800',
    doctor: 'bg-green-100 text-green-800',
    admin: 'bg-purple-100 text-purple-800',
  }

  return (
    <div className="flex min-h-screen">
      <Sidebar />
      <main className="flex-1 ml-64">
        <div className="p-8">
          {/* Header */}
          <div className="flex items-center justify-between mb-8">
            <div>
              <h1 className="text-3xl font-bold">Staff Management</h1>
              <p className="text-muted-foreground">
                View and manage staff members across departments
              </p>
            </div>
            <Button onClick={openAddModal}>
              <Plus className="h-4 w-4 mr-2" />
              Add Staff
            </Button>
          </div>

          {/* Summary Cards */}
          <div className="grid grid-cols-1 md:grid-cols-4 gap-4 mb-8">
            <Card>
              <CardContent className="pt-6">
                <div className="flex items-center gap-4">
                  <div className="p-3 rounded-lg bg-blue-100">
                    <Users className="h-6 w-6 text-blue-600" />
                  </div>
                  <div>
                    <p className="text-sm text-muted-foreground">Total Staff</p>
                    <p className="text-2xl font-bold">{staff.length}</p>
                  </div>
                </div>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="pt-6">
                <div className="flex items-center gap-4">
                  <div className="p-3 rounded-lg bg-green-100">
                    <Users className="h-6 w-6 text-green-600" />
                  </div>
                  <div>
                    <p className="text-sm text-muted-foreground">Doctors</p>
                    <p className="text-2xl font-bold">
                      {staff.filter((s) => s.role === 'doctor').length}
                    </p>
                  </div>
                </div>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="pt-6">
                <div className="flex items-center gap-4">
                  <div className="p-3 rounded-lg bg-blue-100">
                    <Users className="h-6 w-6 text-blue-600" />
                  </div>
                  <div>
                    <p className="text-sm text-muted-foreground">Nurses</p>
                    <p className="text-2xl font-bold">
                      {staff.filter((s) => s.role === 'nurse').length}
                    </p>
                  </div>
                </div>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="pt-6">
                <div className="flex items-center gap-4">
                  <div className="p-3 rounded-lg bg-yellow-100">
                    <Clock className="h-6 w-6 text-yellow-600" />
                  </div>
                  <div>
                    <p className="text-sm text-muted-foreground">On Duty</p>
                    <p className="text-2xl font-bold">
                      {staff.filter((s) => s.is_active).length}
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
                placeholder="Search by name or employee ID..."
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

            <select
              value={filterRole}
              onChange={(e) => setFilterRole(e.target.value)}
              className="px-3 py-2 border rounded-lg bg-background"
            >
              <option value="">All Roles</option>
              <option value="nurse">Nurse</option>
              <option value="doctor">Doctor</option>
            </select>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            {/* Staff List */}
            <div className="lg:col-span-2">
              <Card>
                <CardHeader>
                  <CardTitle>Staff Directory</CardTitle>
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
                      {filteredStaff.map((member) => (
                        <div
                          key={member.id}
                          onClick={() => setSelectedStaff(member)}
                          className={cn(
                            'flex items-center justify-between p-4 rounded-lg border cursor-pointer transition-colors',
                            selectedStaff?.id === member.id
                              ? 'border-primary bg-primary/5'
                              : 'hover:bg-muted/50'
                          )}
                        >
                          <div className="flex items-center gap-4">
                            <div className="h-10 w-10 rounded-full bg-muted flex items-center justify-center">
                              <span className="font-medium">
                                {member.name
                                  .split(' ')
                                  .map((n) => n[0])
                                  .join('')
                                  .slice(0, 2)}
                              </span>
                            </div>
                            <div>
                              <p className="font-medium">{member.name}</p>
                              <p className="text-sm text-muted-foreground">
                                {member.employee_id} &bull; {getDepartmentName(member.department_id)}
                              </p>
                            </div>
                          </div>
                          <span
                            className={cn(
                              'px-2 py-1 rounded-full text-xs font-medium capitalize',
                              roleColors[member.role] || 'bg-gray-100'
                            )}
                          >
                            {member.role}
                          </span>
                        </div>
                      ))}
                      {filteredStaff.length === 0 && (
                        <p className="text-center text-muted-foreground py-8">
                          No staff members found
                        </p>
                      )}
                    </div>
                  )}
                </CardContent>
              </Card>
            </div>

            {/* Staff Details */}
            <div>
              <Card>
                <CardHeader>
                  <CardTitle>Staff Details</CardTitle>
                </CardHeader>
                <CardContent>
                  {selectedStaff ? (
                    <div className="space-y-6">
                      <div className="text-center">
                        <div className="h-20 w-20 rounded-full bg-muted mx-auto flex items-center justify-center mb-4">
                          <span className="text-2xl font-medium">
                            {selectedStaff.name
                              .split(' ')
                              .map((n) => n[0])
                              .join('')
                              .slice(0, 2)}
                          </span>
                        </div>
                        <h3 className="text-xl font-semibold">{selectedStaff.name}</h3>
                        <p className="text-muted-foreground capitalize">{selectedStaff.role}</p>
                      </div>

                      <div className="space-y-4">
                        <div>
                          <p className="text-sm text-muted-foreground">Employee ID</p>
                          <p className="font-medium">{selectedStaff.employee_id}</p>
                        </div>
                        <div>
                          <p className="text-sm text-muted-foreground">Department</p>
                          <p className="font-medium">
                            {getDepartmentName(selectedStaff.department_id)}
                          </p>
                        </div>
                        <div>
                          <p className="text-sm text-muted-foreground">Max Weekly Hours</p>
                          <p className="font-medium">{selectedStaff.max_hours_weekly} hrs</p>
                        </div>
                        <div>
                          <p className="text-sm text-muted-foreground mb-2">Skills</p>
                          <div className="flex flex-wrap gap-1">
                            {selectedStaff.skills.map((skill) => (
                              <span
                                key={skill}
                                className="px-2 py-1 bg-muted rounded text-xs"
                              >
                                {skill}
                              </span>
                            ))}
                          </div>
                        </div>
                        <div>
                          <p className="text-sm text-muted-foreground mb-2">Certifications</p>
                          <div className="flex flex-wrap gap-1">
                            {selectedStaff.certifications.map((cert) => (
                              <span
                                key={cert}
                                className="px-2 py-1 bg-primary/10 text-primary rounded text-xs flex items-center gap-1"
                              >
                                <Award className="h-3 w-3" />
                                {cert}
                              </span>
                            ))}
                          </div>
                        </div>
                      </div>

                      <div className="pt-4 border-t flex gap-2">
                        <Button
                          variant="outline"
                          className="flex-1"
                          onClick={() => openEditModal(selectedStaff)}
                        >
                          Edit
                        </Button>
                        <Button
                          variant="outline"
                          className="text-red-600 hover:bg-red-50"
                          onClick={() => handleDelete(selectedStaff.id)}
                        >
                          <Trash2 className="h-4 w-4" />
                        </Button>
                      </div>
                    </div>
                  ) : (
                    <div className="text-center py-8 text-muted-foreground">
                      <Users className="h-12 w-12 mx-auto mb-4" />
                      <p>Select a staff member to view details</p>
                    </div>
                  )}
                </CardContent>
              </Card>
            </div>
          </div>
        </div>
      </main>

      {/* Add/Edit Staff Modal */}
      {showModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center">
          <div className="absolute inset-0 bg-black/50" onClick={() => setShowModal(false)} />
          <div className="relative bg-background rounded-xl shadow-xl w-full max-w-lg mx-4 max-h-[90vh] overflow-y-auto">
            <div className="flex items-center justify-between p-6 border-b">
              <h2 className="text-xl font-semibold">
                {editingStaff ? 'Edit Staff Member' : 'Add Staff Member'}
              </h2>
              <button onClick={() => setShowModal(false)} className="p-1 rounded hover:bg-muted">
                <X className="h-5 w-5" />
              </button>
            </div>

            <form onSubmit={handleSubmit} className="p-6 space-y-4">
              {formError && (
                <div className="p-3 text-sm text-red-500 bg-red-50 rounded-lg">{formError}</div>
              )}

              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-sm font-medium mb-1">Employee ID</label>
                  <input
                    type="text"
                    required
                    value={formData.employee_id}
                    onChange={(e) => setFormData({ ...formData, employee_id: e.target.value })}
                    placeholder="e.g. NUR01234"
                    className="w-full px-3 py-2 border rounded-lg"
                    disabled={!!editingStaff}
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium mb-1">Name</label>
                  <input
                    type="text"
                    required
                    value={formData.name}
                    onChange={(e) => setFormData({ ...formData, name: e.target.value })}
                    placeholder="Full name"
                    className="w-full px-3 py-2 border rounded-lg"
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-sm font-medium mb-1">Role</label>
                  <select
                    required
                    value={formData.role}
                    onChange={(e) => setFormData({ ...formData, role: e.target.value })}
                    className="w-full px-3 py-2 border rounded-lg bg-background"
                  >
                    <option value="nurse">Nurse</option>
                    <option value="doctor">Doctor</option>
                  </select>
                </div>
                <div>
                  <label className="block text-sm font-medium mb-1">Department</label>
                  <select
                    required
                    value={formData.department_id}
                    onChange={(e) => setFormData({ ...formData, department_id: Number(e.target.value) })}
                    className="w-full px-3 py-2 border rounded-lg bg-background"
                  >
                    <option value="">Select department</option>
                    {departments.map((dept) => (
                      <option key={dept.id} value={dept.id}>
                        {dept.name} ({dept.abbreviation})
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div>
                <label className="block text-sm font-medium mb-1">Max Weekly Hours</label>
                <input
                  type="number"
                  min={1}
                  max={168}
                  value={formData.max_hours_weekly}
                  onChange={(e) => setFormData({ ...formData, max_hours_weekly: Number(e.target.value) })}
                  className="w-full px-3 py-2 border rounded-lg"
                />
              </div>

              <div>
                <label className="block text-sm font-medium mb-1">Skills (comma-separated)</label>
                <input
                  type="text"
                  value={formData.skills}
                  onChange={(e) => setFormData({ ...formData, skills: e.target.value })}
                  placeholder="e.g. IV_insertion, wound_care, ECG_reading"
                  className="w-full px-3 py-2 border rounded-lg"
                />
              </div>

              <div>
                <label className="block text-sm font-medium mb-1">Certifications (comma-separated)</label>
                <input
                  type="text"
                  value={formData.certifications}
                  onChange={(e) => setFormData({ ...formData, certifications: e.target.value })}
                  placeholder="e.g. BLS, ACLS, CCRN"
                  className="w-full px-3 py-2 border rounded-lg"
                />
              </div>

              <div className="flex gap-3 pt-4">
                <Button
                  type="button"
                  variant="outline"
                  className="flex-1"
                  onClick={() => setShowModal(false)}
                >
                  Cancel
                </Button>
                <Button type="submit" className="flex-1" disabled={submitting}>
                  {submitting ? 'Saving...' : editingStaff ? 'Update' : 'Create'}
                </Button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}
