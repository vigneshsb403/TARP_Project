'use client'

import { useEffect, useState } from 'react'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/common/Card'
import { Button } from '@/components/common/Button'
import { Sidebar } from '@/components/layout/Sidebar'
import { api } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import {
  Settings,
  Building,
  Clock,
  Bell,
  Database,
  Play,
  Pause,
  RotateCcw,
  Sliders,
  Activity,
  RotateCw,
} from 'lucide-react'
import { cn } from '@/lib/utils'

interface ScenarioConfig {
  difficulty: 'easy' | 'medium' | 'hard' | 'chaos'
  duration_hours: number
  departments: string[]
}

export default function SettingsPage() {
  const { isAuthenticated, user } = useAuthStore()
  const [departments, setDepartments] = useState<any[]>([])
  const [loading, setLoading] = useState(true)
  const [scenarioConfig, setScenarioConfig] = useState<ScenarioConfig>({
    difficulty: 'medium',
    duration_hours: 24,
    departments: [],
  })
  const [playbackSpeed, setPlaybackSpeed] = useState(60)
  const [isPlaying, setIsPlaying] = useState(false)
  const [currentScenario, setCurrentScenario] = useState<any>(null)
  const [ewsConfigs, setEwsConfigs] = useState<any[]>([])
  const [ewsEdits, setEwsEdits] = useState<Record<string, any>>({})
  const [ewsSaving, setEwsSaving] = useState(false)

  useEffect(() => {
    if (!isAuthenticated) {
      window.location.href = '/'
      return
    }

    loadData()
  }, [isAuthenticated])

  const loadData = async () => {
    try {
      const response = await api.getDepartments()
      setDepartments(response.items)
      setScenarioConfig((prev) => ({
        ...prev,
        departments: response.items.map((d: any) => d.abbreviation),
      }))

      // Try to get current scenario state
      try {
        const state = await api.getScenarioState()
        setCurrentScenario(state)
        setIsPlaying(state?.is_running || false)
      } catch {
        // No active scenario
      }

      // Load EWS config
      try {
        const ewsResp = await api.getEWSConfig()
        setEwsConfigs(ewsResp.items || [])
      } catch {
        // EWS config may not exist yet
      }
    } catch (error) {
      console.error('Failed to load data:', error)
    } finally {
      setLoading(false)
    }
  }

  const handleGenerateScenario = async () => {
    try {
      const response = await api.generateScenario(scenarioConfig)
      setCurrentScenario(response)
    } catch (error) {
      console.error('Failed to generate scenario:', error)
    }
  }

  const handlePlayback = async () => {
    if (!currentScenario) return
    try {
      if (isPlaying) {
        await api.pausePlayback()
        setIsPlaying(false)
      } else {
        await api.startPlayback({
          scenario_id: currentScenario.id,
          speed: playbackSpeed,
        })
        setIsPlaying(true)
      }
    } catch (error) {
      console.error('Failed to toggle playback:', error)
    }
  }

  const handleSaveEWS = async () => {
    setEwsSaving(true)
    try {
      for (const [param, changes] of Object.entries(ewsEdits)) {
        await api.updateEWSParameter(param, changes)
      }
      const ewsResp = await api.getEWSConfig()
      setEwsConfigs(ewsResp.items || [])
      setEwsEdits({})
    } catch (error) {
      console.error('Failed to save EWS config:', error)
    } finally {
      setEwsSaving(false)
    }
  }

  const handleResetEWS = async () => {
    try {
      const resp = await api.resetEWSConfig()
      setEwsConfigs(resp.items || [])
      setEwsEdits({})
    } catch (error) {
      console.error('Failed to reset EWS config:', error)
    }
  }

  const difficultyOptions = [
    {
      value: 'easy',
      label: 'Easy',
      description: 'Predictable day, full staff, minimal surprises',
    },
    {
      value: 'medium',
      label: 'Medium',
      description: 'Typical hospital day with occasional surges',
    },
    {
      value: 'hard',
      label: 'Hard',
      description: 'Multiple emergencies, staff shortages, high acuity',
    },
    {
      value: 'chaos',
      label: 'Chaos',
      description: 'Stress test - mass casualty + pandemic + understaffed',
    },
  ] as const

  return (
    <div className="flex min-h-screen">
      <Sidebar />
      <main className="flex-1 ml-64">
        <div className="p-8">
          {/* Header */}
          <div className="flex items-center justify-between mb-8">
            <div>
              <h1 className="text-3xl font-bold">Settings</h1>
              <p className="text-muted-foreground">
                Configure system settings and demo scenarios
              </p>
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Scenario Generator */}
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Sliders className="h-5 w-5" />
                  Scenario Generator
                </CardTitle>
                <CardDescription>
                  Generate synthetic data scenarios for testing
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-6">
                {/* Difficulty Selection */}
                <div>
                  <label className="text-sm font-medium mb-3 block">Difficulty Level</label>
                  <div className="grid grid-cols-2 gap-2">
                    {difficultyOptions.map((option) => (
                      <button
                        key={option.value}
                        onClick={() =>
                          setScenarioConfig((prev) => ({
                            ...prev,
                            difficulty: option.value,
                          }))
                        }
                        className={cn(
                          'p-3 rounded-lg border text-left transition-colors',
                          scenarioConfig.difficulty === option.value
                            ? 'border-primary bg-primary/5'
                            : 'hover:bg-muted/50'
                        )}
                      >
                        <p className="font-medium">{option.label}</p>
                        <p className="text-xs text-muted-foreground">{option.description}</p>
                      </button>
                    ))}
                  </div>
                </div>

                {/* Duration */}
                <div>
                  <label className="text-sm font-medium mb-2 block">Duration (hours)</label>
                  <input
                    type="number"
                    value={scenarioConfig.duration_hours}
                    onChange={(e) =>
                      setScenarioConfig((prev) => ({
                        ...prev,
                        duration_hours: parseInt(e.target.value) || 24,
                      }))
                    }
                    min={1}
                    max={168}
                    className="w-full px-3 py-2 border rounded-lg bg-background"
                  />
                </div>

                {/* Departments */}
                <div>
                  <label className="text-sm font-medium mb-2 block">Departments</label>
                  <div className="flex flex-wrap gap-2">
                    {departments.map((dept) => (
                      <button
                        key={dept.id}
                        onClick={() => {
                          const abbr = dept.abbreviation
                          setScenarioConfig((prev) => ({
                            ...prev,
                            departments: prev.departments.includes(abbr)
                              ? prev.departments.filter((d) => d !== abbr)
                              : [...prev.departments, abbr],
                          }))
                        }}
                        className={cn(
                          'px-3 py-1 rounded text-sm transition-colors',
                          scenarioConfig.departments.includes(dept.abbreviation)
                            ? 'bg-primary text-primary-foreground'
                            : 'bg-muted hover:bg-muted/80'
                        )}
                      >
                        {dept.abbreviation}
                      </button>
                    ))}
                  </div>
                </div>

                <Button onClick={handleGenerateScenario} className="w-full">
                  <Database className="h-4 w-4 mr-2" />
                  Generate Scenario
                </Button>
              </CardContent>
            </Card>

            {/* Playback Controls */}
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Clock className="h-5 w-5" />
                  Simulation Playback
                </CardTitle>
                <CardDescription>
                  Control time simulation for testing scenarios
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-6">
                {currentScenario ? (
                  <>
                    <div className="p-4 rounded-lg bg-muted/50">
                      <p className="text-sm text-muted-foreground">Active Scenario</p>
                      <p className="font-medium">
                        {currentScenario.difficulty?.toUpperCase()} - {currentScenario.duration_hours}h
                      </p>
                      <p className="text-sm text-muted-foreground mt-1">
                        ID: {currentScenario.id?.slice(0, 8)}...
                      </p>
                    </div>

                    {/* Playback Speed */}
                    <div>
                      <label className="text-sm font-medium mb-2 block">
                        Playback Speed (1 real second = {playbackSpeed} simulated seconds)
                      </label>
                      <div className="flex items-center gap-4">
                        <input
                          type="range"
                          value={playbackSpeed}
                          onChange={(e) => setPlaybackSpeed(parseInt(e.target.value))}
                          min={1}
                          max={3600}
                          className="flex-1"
                        />
                        <span className="text-sm font-mono w-16 text-right">{playbackSpeed}x</span>
                      </div>
                      <div className="flex justify-between text-xs text-muted-foreground mt-1">
                        <span>Real-time</span>
                        <span>1h/sec</span>
                      </div>
                    </div>

                    {/* Playback Buttons */}
                    <div className="flex gap-2">
                      <Button
                        onClick={handlePlayback}
                        variant={isPlaying ? 'outline' : 'default'}
                        className="flex-1"
                      >
                        {isPlaying ? (
                          <>
                            <Pause className="h-4 w-4 mr-2" />
                            Pause
                          </>
                        ) : (
                          <>
                            <Play className="h-4 w-4 mr-2" />
                            Start
                          </>
                        )}
                      </Button>
                      <Button variant="outline">
                        <RotateCcw className="h-4 w-4 mr-2" />
                        Reset
                      </Button>
                    </div>
                  </>
                ) : (
                  <div className="text-center py-8 text-muted-foreground">
                    <Database className="h-12 w-12 mx-auto mb-4" />
                    <p>No active scenario</p>
                    <p className="text-sm">Generate a scenario first to enable playback</p>
                  </div>
                )}
              </CardContent>
            </Card>

            {/* Department Configuration */}
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Building className="h-5 w-5" />
                  Department Configuration
                </CardTitle>
                <CardDescription>
                  View department settings and staffing ratios
                </CardDescription>
              </CardHeader>
              <CardContent>
                <div className="space-y-3">
                  {departments.map((dept) => (
                    <div
                      key={dept.id}
                      className="flex items-center justify-between p-3 rounded-lg border"
                    >
                      <div>
                        <p className="font-medium">{dept.abbreviation}</p>
                        <p className="text-sm text-muted-foreground">{dept.name}</p>
                      </div>
                      <div className="text-right text-sm">
                        <p>Beds: {dept.bed_count}</p>
                        <p className="text-muted-foreground">
                          Nurse ratio: 1:{dept.nurse_ratio}
                        </p>
                      </div>
                    </div>
                  ))}
                </div>
              </CardContent>
            </Card>

            {/* Notification Settings */}
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Bell className="h-5 w-5" />
                  Notifications
                </CardTitle>
                <CardDescription>
                  Configure notification preferences
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="flex items-center justify-between">
                  <div>
                    <p className="font-medium">Schedule Changes</p>
                    <p className="text-sm text-muted-foreground">
                      Notify when schedules are published or modified
                    </p>
                  </div>
                  <input
                    type="checkbox"
                    defaultChecked
                    className="h-4 w-4"
                  />
                </div>
                <div className="flex items-center justify-between">
                  <div>
                    <p className="font-medium">Coverage Alerts</p>
                    <p className="text-sm text-muted-foreground">
                      Alert when staffing falls below minimum levels
                    </p>
                  </div>
                  <input
                    type="checkbox"
                    defaultChecked
                    className="h-4 w-4"
                  />
                </div>
                <div className="flex items-center justify-between">
                  <div>
                    <p className="font-medium">Swap Requests</p>
                    <p className="text-sm text-muted-foreground">
                      Notify about pending swap requests
                    </p>
                  </div>
                  <input
                    type="checkbox"
                    defaultChecked
                    className="h-4 w-4"
                  />
                </div>
                <div className="flex items-center justify-between">
                  <div>
                    <p className="font-medium">Prediction Alerts</p>
                    <p className="text-sm text-muted-foreground">
                      Alert when predicted demand exceeds capacity
                    </p>
                  </div>
                  <input
                    type="checkbox"
                    defaultChecked
                    className="h-4 w-4"
                  />
                </div>
              </CardContent>
            </Card>
          </div>

          {/* EWS Configuration */}
          <Card className="mt-6">
            <CardHeader>
              <div className="flex items-center justify-between">
                <CardTitle className="flex items-center gap-2">
                  <Activity className="h-5 w-5" />
                  EWS Configuration
                </CardTitle>
                <div className="flex gap-2">
                  <Button
                    variant="outline"
                    onClick={handleResetEWS}
                    className="text-xs h-8"
                  >
                    <RotateCw className="h-3 w-3 mr-1" /> Reset to Defaults
                  </Button>
                  <Button
                    onClick={handleSaveEWS}
                    disabled={ewsSaving || Object.keys(ewsEdits).length === 0}
                    className="text-xs h-8"
                  >
                    {ewsSaving ? 'Saving...' : 'Save EWS Config'}
                  </Button>
                </div>
              </div>
              <p className="text-sm text-muted-foreground mt-1">
                Configure scoring thresholds for the Early Warning Score (EWS) formula
              </p>
            </CardHeader>
            <CardContent>
              {ewsConfigs.length === 0 ? (
                <p className="text-sm text-muted-foreground">No EWS config found. Run the database migration first.</p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead>
                      <tr className="border-b">
                        <th className="text-left py-2 px-3 font-medium">Parameter</th>
                        <th className="text-center py-2 px-3 font-medium">Normal (0 pts)</th>
                        <th className="text-center py-2 px-3 font-medium">Mild (pts)</th>
                        <th className="text-center py-2 px-3 font-medium">Moderate (pts)</th>
                        <th className="text-center py-2 px-3 font-medium">Severe (pts)</th>
                      </tr>
                    </thead>
                    <tbody>
                      {ewsConfigs.map(cfg => {
                        const edit = ewsEdits[cfg.parameter] || {}
                        const val = (field: string) =>
                          edit[field] !== undefined ? edit[field] : cfg[field]
                        const update = (field: string, value: any) =>
                          setEwsEdits(prev => ({
                            ...prev,
                            [cfg.parameter]: { ...(prev[cfg.parameter] || {}), [field]: value },
                          }))
                        return (
                          <tr key={cfg.parameter} className="border-b hover:bg-muted/30">
                            <td className="py-2 px-3 font-medium capitalize">{cfg.parameter}</td>
                            <td className="py-2 px-3 text-center">
                              {cfg.normal_min != null ? `${val('normal_min')}–${val('normal_max')}` : 'alert=0'}
                            </td>
                            <td className="py-2 px-3 text-center">
                              <input
                                type="number"
                                className="w-16 border rounded px-1 py-0.5 text-center bg-background"
                                value={val('mild_points')}
                                onChange={e => update('mild_points', parseInt(e.target.value))}
                              />
                            </td>
                            <td className="py-2 px-3 text-center">
                              <input
                                type="number"
                                className="w-16 border rounded px-1 py-0.5 text-center bg-background"
                                value={val('moderate_points')}
                                onChange={e => update('moderate_points', parseInt(e.target.value))}
                              />
                            </td>
                            <td className="py-2 px-3 text-center">
                              <input
                                type="number"
                                className="w-16 border rounded px-1 py-0.5 text-center bg-background"
                                value={val('severe_points')}
                                onChange={e => update('severe_points', parseInt(e.target.value))}
                              />
                            </td>
                          </tr>
                        )
                      })}
                    </tbody>
                  </table>
                </div>
              )}
            </CardContent>
          </Card>

          {/* User Info */}
          <Card className="mt-6">
            <CardHeader>
              <CardTitle>Account Information</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                <div>
                  <p className="text-sm text-muted-foreground">Name</p>
                  <p className="font-medium">{user?.name || 'N/A'}</p>
                </div>
                <div>
                  <p className="text-sm text-muted-foreground">Email</p>
                  <p className="font-medium">{user?.email || 'N/A'}</p>
                </div>
                <div>
                  <p className="text-sm text-muted-foreground">Role</p>
                  <p className="font-medium capitalize">{user?.role || 'N/A'}</p>
                </div>
              </div>
            </CardContent>
          </Card>

          {/* System Info */}
          <Card className="mt-6">
            <CardHeader>
              <CardTitle>System Information</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-sm">
                <div>
                  <p className="text-muted-foreground">Backend</p>
                  <p className="font-medium">FastAPI</p>
                </div>
                <div>
                  <p className="text-muted-foreground">Database</p>
                  <p className="font-medium">PostgreSQL + TimescaleDB</p>
                </div>
                <div>
                  <p className="text-muted-foreground">ML Framework</p>
                  <p className="font-medium">PyTorch LSTM</p>
                </div>
                <div>
                  <p className="text-muted-foreground">Optimizer</p>
                  <p className="font-medium">Google OR-Tools</p>
                </div>
              </div>
              <p className="text-xs text-muted-foreground mt-4">
                This is a production-architected demo with synthetic data.
                No real patient information is stored or processed.
              </p>
            </CardContent>
          </Card>
        </div>
      </main>
    </div>
  )
}
