'use client'

import { useEffect, useRef, useState } from 'react'
import * as Toast from '@radix-ui/react-toast'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/common/Card'
import { Button } from '@/components/common/Button'
import { Sidebar } from '@/components/layout/Sidebar'
import { api } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import {
  Users,
  Bed,
  AlertTriangle,
  Activity,
  TrendingUp,
  Clock,
  ShieldAlert,
  X,
  BedDouble,
  UserCheck,
  Bell,
  CheckCheck,
} from 'lucide-react'

interface DepartmentStats {
  department_id: number
  name: string
  abbreviation: string
  current_patients: number
  total_beds: number
  occupancy_rate: number
  total_staff: number
  average_acuity: number
}

interface BedToast {
  id: number
  bedLabel: string
  staffName: string
}

export default function DashboardPage() {
  const { user, token, isAuthenticated } = useAuthStore()
  const [departments, setDepartments] = useState<any[]>([])
  const [stats, setStats] = useState<DepartmentStats[]>([])
  const [loading, setLoading] = useState(true)
  const [activeOutbreaks, setActiveOutbreaks] = useState<any[]>([])
  const [outbreakDismissed, setOutbreakDismissed] = useState(false)
  const [bedToasts, setBedToasts] = useState<BedToast[]>([])
  const [notifications, setNotifications] = useState<any[]>([])
  const [unreadCount, setUnreadCount] = useState(0)
  const [staffResponses, setStaffResponses] = useState<any[]>([])
  const wsRef = useRef<WebSocket | null>(null)
  const isAdmin = user?.role === 'admin'

  useEffect(() => {
    if (!isAuthenticated) {
      window.location.href = '/'
      return
    }

    const loadData = async () => {
      try {
        const deptResponse = await api.getDepartments()
        setDepartments(deptResponse.items)

        const statsPromises = deptResponse.items.map(async (dept: any) => {
          const stats = await api.getDepartmentStats(dept.id)
          return { ...stats, name: dept.name, abbreviation: dept.abbreviation }
        })

        const allStats = await Promise.all(statsPromises)
        setStats(allStats)

        try {
          const outbreaksResp = await api.getActiveOutbreaks()
          setActiveOutbreaks(outbreaksResp.items || [])
        } catch {
          // Outbreaks endpoint may not exist yet — ignore
        }

        try {
          const notifResp = await api.getNotifications()
          setNotifications(notifResp.items || [])
          setUnreadCount(notifResp.unread_count || 0)
        } catch {
          // Notifications endpoint may not exist yet — ignore
        }

        if (user?.role === 'admin') {
          try {
            const responses = await api.getNotificationResponses()
            setStaffResponses(responses || [])
          } catch {
            // ignore
          }
        }
      } catch (error) {
        console.error('Failed to load dashboard data:', error)
      } finally {
        setLoading(false)
      }
    }

    loadData()
  }, [isAuthenticated])

  // WebSocket — subscribe to alerts channel for bed staff assignments
  useEffect(() => {
    if (!isAuthenticated || !token) return

    const wsBase = process.env.NEXT_PUBLIC_WS_URL || 'ws://localhost:8000'
    const ws = new WebSocket(`${wsBase}/api/v1/ws/?token=${token}`)
    wsRef.current = ws

    ws.onopen = () => {
      ws.send(JSON.stringify({ type: 'subscribe', channel: 'alerts' }))
    }

    ws.onmessage = (event) => {
      try {
        const msg = JSON.parse(event.data)
        if (msg.data?.type === 'bed_staff_assigned') {
          setBedToasts(prev => [
            ...prev,
            {
              id: Date.now(),
              bedLabel: msg.data.bed_label,
              staffName: msg.data.staff_name,
            },
          ])
        }
      } catch {
        // ignore malformed frames
      }
    }

    return () => {
      ws.close()
      wsRef.current = null
    }
  }, [isAuthenticated, token])

  const dismissToast = (id: number) => {
    setBedToasts(prev => prev.filter(t => t.id !== id))
  }

  // Calculate totals
  const totalPatients = stats.reduce((sum, s) => sum + s.current_patients, 0)
  const totalBeds = stats.reduce((sum, s) => sum + s.total_beds, 0)
  const totalStaff = stats.reduce((sum, s) => sum + s.total_staff, 0)
  const avgOccupancy = stats.length > 0
    ? stats.reduce((sum, s) => sum + s.occupancy_rate, 0) / stats.length
    : 0

  const getOccupancyColor = (rate: number) => {
    if (rate < 70) return 'text-green-500'
    if (rate < 85) return 'text-yellow-500'
    return 'text-red-500'
  }

  if (loading) {
    return (
      <div className="flex min-h-screen">
        <Sidebar />
        <main className="flex-1 ml-64 p-8">
          <div className="animate-pulse space-y-4">
            <div className="h-8 w-64 bg-muted rounded" />
            <div className="grid grid-cols-4 gap-4">
              {[1, 2, 3, 4].map((i) => (
                <div key={i} className="h-32 bg-muted rounded-lg" />
              ))}
            </div>
          </div>
        </main>
      </div>
    )
  }

  return (
    <Toast.Provider swipeDirection="right" duration={5000}>
      <div className="flex min-h-screen">
        <Sidebar />
        <main className="flex-1 ml-64">
          <div className="p-8">
            {/* Outbreak Alert Banner */}
            {activeOutbreaks.length > 0 && !outbreakDismissed && (
              <div className={`mb-6 rounded-lg border px-5 py-4 flex items-center justify-between ${
                activeOutbreaks.some(o => o.severity === 'critical')
                  ? 'bg-red-50 border-red-400 text-red-800'
                  : activeOutbreaks.some(o => o.severity === 'alert')
                  ? 'bg-red-50 border-red-300 text-red-700'
                  : 'bg-orange-50 border-orange-300 text-orange-700'
              }`}>
                <div className="flex items-center gap-3">
                  <ShieldAlert className="h-5 w-5 flex-shrink-0" />
                  <div>
                    <p className="font-semibold">
                      {activeOutbreaks.length} Active Infection Outbreak{activeOutbreaks.length > 1 ? 's' : ''}
                    </p>
                    <p className="text-sm">
                      Affected: {activeOutbreaks.map(o => `Dept ${o.department_id}`).join(', ')}
                      {' • '}Pathogens: {activeOutbreaks.map(o => o.pathogen).join(', ')}
                    </p>
                  </div>
                </div>
                <button onClick={() => setOutbreakDismissed(true)} className="ml-4 opacity-70 hover:opacity-100">
                  <X className="h-4 w-4" />
                </button>
              </div>
            )}

            {/* Notifications Panel */}
            {notifications.length > 0 && (
              <Card className="mb-6 border-blue-200 bg-blue-50/50">
                <CardHeader className="flex flex-row items-center justify-between pb-3">
                  <div className="flex items-center gap-2">
                    <Bell className="h-5 w-5 text-blue-600" />
                    <CardTitle className="text-lg">
                      Notifications
                      {unreadCount > 0 && (
                        <span className="ml-2 inline-flex items-center justify-center px-2 py-0.5 text-xs font-bold text-white bg-blue-600 rounded-full">
                          {unreadCount}
                        </span>
                      )}
                    </CardTitle>
                  </div>
                  {unreadCount > 0 && (
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={async () => {
                        try {
                          await api.markAllNotificationsRead()
                          setNotifications(prev => prev.map(n => ({ ...n, is_read: true })))
                          setUnreadCount(0)
                        } catch (e) {
                          console.error('Failed to mark all as read:', e)
                        }
                      }}
                    >
                      <CheckCheck className="h-4 w-4 mr-1" />
                      Mark all read
                    </Button>
                  )}
                </CardHeader>
                <CardContent>
                  <div className="space-y-2">
                    {notifications.slice(0, 5).map((n) => (
                      <div
                        key={n.id}
                        className={`flex items-start gap-3 p-3 rounded-lg border transition-colors ${
                          n.is_read
                            ? 'bg-background border-border'
                            : 'bg-white border-blue-200 shadow-sm'
                        }`}
                        onClick={async () => {
                          if (!n.is_read) {
                            try {
                              await api.markNotificationRead(n.id)
                              setNotifications(prev =>
                                prev.map(notif =>
                                  notif.id === n.id ? { ...notif, is_read: true } : notif
                                )
                              )
                              setUnreadCount(prev => Math.max(0, prev - 1))
                            } catch (e) {
                              console.error('Failed to mark as read:', e)
                            }
                          }
                        }}
                        style={{ cursor: n.is_read ? 'default' : 'pointer' }}
                      >
                        <div className={`mt-0.5 flex-shrink-0 p-1.5 rounded-full ${
                          n.is_read ? 'bg-gray-100' : 'bg-blue-100'
                        }`}>
                          <Bell className={`h-4 w-4 ${n.is_read ? 'text-gray-500' : 'text-blue-600'}`} />
                        </div>
                        <div className="flex-1 min-w-0">
                          <div className="flex items-center gap-2">
                            <p className={`text-sm ${n.is_read ? 'text-muted-foreground' : 'font-semibold'}`}>
                              {n.title}
                            </p>
                            {!n.is_read && !n.response && (
                              <span className="w-2 h-2 rounded-full bg-blue-600 flex-shrink-0" />
                            )}
                          </div>
                          <p className="text-sm text-muted-foreground mt-0.5">{n.message}</p>
                          <div className="flex items-center gap-2 mt-2">
                            <p className="text-xs text-muted-foreground">
                              {new Date(n.created_at).toLocaleString('en-IN', {
                                dateStyle: 'medium',
                                timeStyle: 'short',
                              })}
                            </p>
                            {n.requires_response && !n.response && (
                              <>
                                <button
                                  className="ml-auto px-3 py-1 text-xs font-medium rounded-md bg-green-600 text-white hover:bg-green-700 transition-colors"
                                  onClick={async (e) => {
                                    e.stopPropagation()
                                    try {
                                      await api.acceptNotification(n.id)
                                      setNotifications(prev =>
                                        prev.map(notif =>
                                          notif.id === n.id ? { ...notif, response: 'accepted', is_read: true } : notif
                                        )
                                      )
                                      setUnreadCount(prev => Math.max(0, prev - 1))
                                    } catch (e) {
                                      console.error('Failed to accept:', e)
                                    }
                                  }}
                                >
                                  Accept
                                </button>
                                <button
                                  className="px-3 py-1 text-xs font-medium rounded-md bg-red-600 text-white hover:bg-red-700 transition-colors"
                                  onClick={async (e) => {
                                    e.stopPropagation()
                                    try {
                                      const res = await api.rejectNotification(n.id)
                                      setNotifications(prev =>
                                        prev.map(notif =>
                                          notif.id === n.id ? { ...notif, response: 'rejected', is_read: true } : notif
                                        )
                                      )
                                      setUnreadCount(prev => Math.max(0, prev - 1))
                                      if (res.reassigned_to) {
                                        alert(`Auto-reassigned to ${res.reassigned_to}`)
                                      } else {
                                        alert('No available candidates — admin has been notified')
                                      }
                                    } catch (e) {
                                      console.error('Failed to reject:', e)
                                    }
                                  }}
                                >
                                  Reject
                                </button>
                              </>
                            )}
                            {n.response === 'accepted' && (
                              <span className="ml-auto px-2 py-0.5 text-xs font-medium rounded-full bg-green-100 text-green-700">Accepted</span>
                            )}
                            {n.response === 'rejected' && (
                              <span className="ml-auto px-2 py-0.5 text-xs font-medium rounded-full bg-red-100 text-red-700">Rejected</span>
                            )}
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                </CardContent>
              </Card>
            )}

            {/* Admin: Staff Response Tracker */}
            {isAdmin && staffResponses.length > 0 && (
              <Card className="mb-6">
                <CardHeader>
                  <CardTitle className="text-lg">Staff Assignment Responses</CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="overflow-x-auto">
                    <table className="w-full">
                      <thead>
                        <tr className="border-b">
                          <th className="text-left py-2 px-3 text-sm font-medium">Staff Member</th>
                          <th className="text-left py-2 px-3 text-sm font-medium">Role</th>
                          <th className="text-left py-2 px-3 text-sm font-medium">Assignment</th>
                          <th className="text-center py-2 px-3 text-sm font-medium">Status</th>
                          <th className="text-left py-2 px-3 text-sm font-medium">Responded</th>
                        </tr>
                      </thead>
                      <tbody>
                        {staffResponses.map((r) => (
                          <tr key={r.id} className="border-b hover:bg-muted/50">
                            <td className="py-2 px-3 text-sm font-medium">{r.user_name}</td>
                            <td className="py-2 px-3 text-sm">
                              <span className={`px-2 py-0.5 rounded text-xs font-medium ${
                                r.user_role === 'doctor' ? 'bg-blue-100 text-blue-700' : 'bg-green-100 text-green-700'
                              }`}>
                                {r.user_role === 'doctor' ? 'Doctor' : 'Nurse'}
                              </span>
                            </td>
                            <td className="py-2 px-3 text-sm text-muted-foreground">{r.message}</td>
                            <td className="text-center py-2 px-3">
                              {!r.response && (
                                <span className="px-2 py-0.5 rounded-full text-xs font-medium bg-yellow-100 text-yellow-700">Pending</span>
                              )}
                              {r.response === 'accepted' && (
                                <span className="px-2 py-0.5 rounded-full text-xs font-medium bg-green-100 text-green-700">Accepted</span>
                              )}
                              {r.response === 'rejected' && (
                                <span className="px-2 py-0.5 rounded-full text-xs font-medium bg-red-100 text-red-700">Rejected</span>
                              )}
                            </td>
                            <td className="py-2 px-3 text-sm text-muted-foreground">
                              {r.responded_at
                                ? new Date(r.responded_at).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' })
                                : '—'}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </CardContent>
              </Card>
            )}

            {/* Header */}
            <div className="flex items-center justify-between mb-8">
              <div>
                <h1 className="text-3xl font-bold">Dashboard</h1>
                <p className="text-muted-foreground">
                  Real-time hospital overview • {new Date().toLocaleDateString('en-IN', {
                    weekday: 'long',
                    year: 'numeric',
                    month: 'long',
                    day: 'numeric'
                  })}
                </p>
              </div>
              <Button>Generate Predictions</Button>
            </div>

            {/* Summary Cards */}
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
              <Card>
                <CardHeader className="flex flex-row items-center justify-between pb-2">
                  <CardTitle className="text-sm font-medium">Current Census</CardTitle>
                  <Bed className="h-4 w-4 text-muted-foreground" />
                </CardHeader>
                <CardContent>
                  <div className="text-2xl font-bold">{totalPatients}</div>
                  <p className="text-xs text-muted-foreground">
                    of {totalBeds} beds ({avgOccupancy.toFixed(1)}% occupied)
                  </p>
                </CardContent>
              </Card>

              <Card>
                <CardHeader className="flex flex-row items-center justify-between pb-2">
                  <CardTitle className="text-sm font-medium">Staff On Duty</CardTitle>
                  <Users className="h-4 w-4 text-muted-foreground" />
                </CardHeader>
                <CardContent>
                  <div className="text-2xl font-bold">{totalStaff}</div>
                  <p className="text-xs text-muted-foreground">
                    Across {departments.length} departments
                  </p>
                </CardContent>
              </Card>

              <Card>
                <CardHeader className="flex flex-row items-center justify-between pb-2">
                  <CardTitle className="text-sm font-medium">Active Alerts</CardTitle>
                  <AlertTriangle className="h-4 w-4 text-muted-foreground" />
                </CardHeader>
                <CardContent>
                  <div className="text-2xl font-bold text-yellow-500">3</div>
                  <p className="text-xs text-muted-foreground">
                    2 coverage, 1 acuity
                  </p>
                </CardContent>
              </Card>

              <Card>
                <CardHeader className="flex flex-row items-center justify-between pb-2">
                  <CardTitle className="text-sm font-medium">Avg Acuity</CardTitle>
                  <Activity className="h-4 w-4 text-muted-foreground" />
                </CardHeader>
                <CardContent>
                  <div className="text-2xl font-bold">0.45</div>
                  <p className="text-xs text-muted-foreground">
                    Normal range (0-1 scale)
                  </p>
                </CardContent>
              </Card>
            </div>

            {/* Department Overview */}
            <Card className="mb-8">
              <CardHeader>
                <CardTitle>Department Status</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="overflow-x-auto">
                  <table className="w-full">
                    <thead>
                      <tr className="border-b">
                        <th className="text-left py-3 px-4 font-medium">Department</th>
                        <th className="text-center py-3 px-4 font-medium">Patients</th>
                        <th className="text-center py-3 px-4 font-medium">Beds</th>
                        <th className="text-center py-3 px-4 font-medium">Occupancy</th>
                        <th className="text-center py-3 px-4 font-medium">Staff</th>
                        <th className="text-center py-3 px-4 font-medium">Status</th>
                      </tr>
                    </thead>
                    <tbody>
                      {stats.map((dept) => (
                        <tr key={dept.department_id} className="border-b hover:bg-muted/50">
                          <td className="py-3 px-4">
                            <div className="flex items-center gap-2">
                              <span className="font-medium">{dept.abbreviation}</span>
                              <span className="text-muted-foreground text-sm">{dept.name}</span>
                            </div>
                          </td>
                          <td className="text-center py-3 px-4">{dept.current_patients}</td>
                          <td className="text-center py-3 px-4">{dept.total_beds}</td>
                          <td className="text-center py-3 px-4">
                            <span className={getOccupancyColor(dept.occupancy_rate)}>
                              {dept.occupancy_rate.toFixed(1)}%
                            </span>
                          </td>
                          <td className="text-center py-3 px-4">{dept.total_staff}</td>
                          <td className="text-center py-3 px-4">
                            <span className="inline-flex items-center rounded-full px-2 py-1 text-xs bg-green-100 text-green-700">
                              Normal
                            </span>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </CardContent>
            </Card>

            {/* Quick Actions */}
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <Card className="cursor-pointer hover:bg-muted/50 transition-colors">
                <CardContent className="pt-6">
                  <div className="flex items-center gap-4">
                    <div className="p-3 rounded-lg bg-primary/10">
                      <Calendar className="h-6 w-6 text-primary" />
                    </div>
                    <div>
                      <h3 className="font-medium">Generate Schedule</h3>
                      <p className="text-sm text-muted-foreground">
                        Create optimized schedules
                      </p>
                    </div>
                  </div>
                </CardContent>
              </Card>

              <Card className="cursor-pointer hover:bg-muted/50 transition-colors">
                <CardContent className="pt-6">
                  <div className="flex items-center gap-4">
                    <div className="p-3 rounded-lg bg-primary/10">
                      <TrendingUp className="h-6 w-6 text-primary" />
                    </div>
                    <div>
                      <h3 className="font-medium">View Predictions</h3>
                      <p className="text-sm text-muted-foreground">
                        12-hour demand forecast
                      </p>
                    </div>
                  </div>
                </CardContent>
              </Card>

              <Card className="cursor-pointer hover:bg-muted/50 transition-colors">
                <CardContent className="pt-6">
                  <div className="flex items-center gap-4">
                    <div className="p-3 rounded-lg bg-primary/10">
                      <Clock className="h-6 w-6 text-primary" />
                    </div>
                    <div>
                      <h3 className="font-medium">Run Scenario</h3>
                      <p className="text-sm text-muted-foreground">
                        Test with simulated data
                      </p>
                    </div>
                  </div>
                </CardContent>
              </Card>
            </div>
          </div>
        </main>
      </div>

      {/* Bed staff assignment toasts */}
      {bedToasts.map(t => (
        <Toast.Root
          key={t.id}
          className="bg-background border rounded-xl shadow-lg px-4 py-3 flex items-start gap-3 w-80 data-[state=open]:animate-in data-[state=closed]:animate-out data-[state=closed]:fade-out-80 data-[state=open]:slide-in-from-bottom-4"
          onOpenChange={open => { if (!open) dismissToast(t.id) }}
        >
          <div className="mt-0.5 flex-shrink-0 p-1.5 rounded-full bg-green-100">
            <UserCheck className="h-4 w-4 text-green-700" />
          </div>
          <div className="flex-1 min-w-0">
            <Toast.Title className="text-sm font-semibold">Staff Assigned</Toast.Title>
            <Toast.Description className="text-sm text-muted-foreground mt-0.5">
              Bed <span className="font-medium text-foreground">{t.bedLabel}</span> → {t.staffName}
            </Toast.Description>
          </div>
          <Toast.Close className="text-muted-foreground hover:text-foreground mt-0.5">
            <X className="h-4 w-4" />
          </Toast.Close>
        </Toast.Root>
      ))}

      <Toast.Viewport className="fixed bottom-4 right-4 flex flex-col gap-2 z-50 outline-none" />
    </Toast.Provider>
  )
}

function Calendar(props: React.SVGProps<SVGSVGElement>) {
  return (
    <svg
      {...props}
      xmlns="http://www.w3.org/2000/svg"
      width="24"
      height="24"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <rect width="18" height="18" x="3" y="4" rx="2" ry="2" />
      <line x1="16" x2="16" y1="2" y2="6" />
      <line x1="8" x2="8" y1="2" y2="6" />
      <line x1="3" x2="21" y1="10" y2="10" />
    </svg>
  )
}
