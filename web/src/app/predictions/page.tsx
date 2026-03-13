'use client'

import { useEffect, useState } from 'react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/common/Card'
import { Button } from '@/components/common/Button'
import { Sidebar } from '@/components/layout/Sidebar'
import { DemandForecastChart } from '@/components/charts/DemandForecastChart'
import { api } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import { TrendingUp, RefreshCw, Clock, Users, AlertTriangle } from 'lucide-react'
import { cn } from '@/lib/utils'

interface DemandForecast {
  time: string
  predicted_admissions: number
  confidence_lower: number
  confidence_upper: number
  confidence_25?: number
  confidence_75?: number
}

interface StaffingRecommendation {
  id: number
  department_id: number
  timestamp: string
  recommended_nurses: number
  recommended_doctors: number
  reason: string
}

export default function PredictionsPage() {
  const { isAuthenticated } = useAuthStore()
  const [departments, setDepartments] = useState<any[]>([])
  const [selectedDepartment, setSelectedDepartment] = useState<number | null>(null)
  const [forecasts, setForecasts] = useState<DemandForecast[]>([])
  const [recommendations, setRecommendations] = useState<StaffingRecommendation[]>([])
  const [loading, setLoading] = useState(true)
  const [generating, setGenerating] = useState(false)
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null)
  const [horizonHours, setHorizonHours] = useState<6 | 12 | 24>(12)

  useEffect(() => {
    if (!isAuthenticated) {
      window.location.href = '/'
      return
    }

    loadDepartments()
  }, [isAuthenticated])

  useEffect(() => {
    if (selectedDepartment) {
      loadForecasts()
    }
  }, [selectedDepartment])

  const loadDepartments = async () => {
    try {
      const response = await api.getDepartments()
      setDepartments(response.items)
      if (response.items.length > 0) {
        setSelectedDepartment(response.items[0].id)
      }
    } catch (error) {
      console.error('Failed to load departments:', error)
    }
  }

  const loadForecasts = async () => {
    if (!selectedDepartment) return
    setLoading(true)
    try {
      const response = await api.getDemandForecasts(selectedDepartment)
      setForecasts(response)
      setLastUpdated(new Date())
    } catch (error) {
      console.error('Failed to load forecasts:', error)
    } finally {
      setLoading(false)
    }
  }

  const handleGenerate = async () => {
    setGenerating(true)
    try {
      await api.generatePredictions({
        department_ids: selectedDepartment ? [selectedDepartment] : undefined,
        horizon_hours: horizonHours,
      })
      await loadForecasts()
    } catch (error) {
      console.error('Failed to generate predictions:', error)
    } finally {
      setGenerating(false)
    }
  }

  const selectedDept = departments.find((d) => d.id === selectedDepartment)

  // Calculate summary stats from forecasts
  const forecastStats = {
    peakDemand: forecasts.length > 0
      ? Math.max(...forecasts.map((f) => f.predicted_admissions))
      : 0,
    avgDemand: forecasts.length > 0
      ? forecasts.reduce((sum, f) => sum + f.predicted_admissions, 0) / forecasts.length
      : 0,
    peakTime: forecasts.length > 0
      ? forecasts.reduce((max, f) =>
          f.predicted_admissions > max.predicted_admissions ? f : max
        ).time
      : null,
    highRiskPeriods: forecasts.filter(
      (f) => f.predicted_admissions > f.confidence_upper * 0.8
    ).length,
  }

  return (
    <div className="flex min-h-screen">
      <Sidebar />
      <main className="flex-1 ml-64">
        <div className="p-8">
          {/* Header */}
          <div className="flex items-center justify-between mb-8">
            <div>
              <h1 className="text-3xl font-bold">Demand Predictions</h1>
              <p className="text-muted-foreground">
                ML-powered {horizonHours}-hour demand forecasts with confidence intervals
              </p>
            </div>
            <div className="flex items-center gap-4">
              {lastUpdated && (
                <span className="text-sm text-muted-foreground">
                  Last updated: {lastUpdated.toLocaleTimeString('en-IN')}
                </span>
              )}
              <Button
                onClick={handleGenerate}
                disabled={generating}
              >
                {generating ? (
                  <>
                    <RefreshCw className="h-4 w-4 mr-2 animate-spin" />
                    Generating...
                  </>
                ) : (
                  <>
                    <TrendingUp className="h-4 w-4 mr-2" />
                    Generate Predictions
                  </>
                )}
              </Button>
            </div>
          </div>

          {/* Horizon Selector */}
          <div className="flex items-center gap-3 mb-4">
            <label className="text-sm font-medium">Forecast Horizon:</label>
            <div className="flex gap-1 rounded-lg border p-1 bg-muted/30">
              {([6, 12, 24] as const).map(h => (
                <button
                  key={h}
                  onClick={() => setHorizonHours(h)}
                  className={cn(
                    'px-4 py-1.5 rounded text-sm font-medium transition-colors',
                    horizonHours === h
                      ? 'bg-primary text-primary-foreground'
                      : 'hover:bg-muted'
                  )}
                >
                  {h}h
                </button>
              ))}
            </div>
            {horizonHours === 24 && (
              <span className="text-xs text-muted-foreground italic">
                Confidence bands are wider at extended horizons
              </span>
            )}
          </div>

          {/* Department Selector */}
          <div className="flex items-center gap-4 mb-6">
            <label className="text-sm font-medium">Department:</label>
            <div className="flex flex-wrap gap-2">
              {departments.map((dept) => (
                <button
                  key={dept.id}
                  onClick={() => setSelectedDepartment(dept.id)}
                  className={cn(
                    'px-4 py-2 rounded-lg text-sm font-medium transition-colors',
                    selectedDepartment === dept.id
                      ? 'bg-primary text-primary-foreground'
                      : 'bg-muted hover:bg-muted/80'
                  )}
                >
                  {dept.abbreviation}
                </button>
              ))}
            </div>
          </div>

          {/* Summary Cards */}
          <div className="grid grid-cols-1 md:grid-cols-4 gap-4 mb-8">
            <Card>
              <CardContent className="pt-6">
                <div className="flex items-center gap-4">
                  <div className="p-3 rounded-lg bg-blue-100">
                    <TrendingUp className="h-6 w-6 text-blue-600" />
                  </div>
                  <div>
                    <p className="text-sm text-muted-foreground">Peak Demand</p>
                    <p className="text-2xl font-bold">{forecastStats.peakDemand.toFixed(1)}</p>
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
                    <p className="text-sm text-muted-foreground">Avg Demand</p>
                    <p className="text-2xl font-bold">{forecastStats.avgDemand.toFixed(1)}</p>
                  </div>
                </div>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="pt-6">
                <div className="flex items-center gap-4">
                  <div className="p-3 rounded-lg bg-purple-100">
                    <Clock className="h-6 w-6 text-purple-600" />
                  </div>
                  <div>
                    <p className="text-sm text-muted-foreground">Peak Time</p>
                    <p className="text-2xl font-bold">
                      {forecastStats.peakTime
                        ? new Date(forecastStats.peakTime).toLocaleTimeString('en-IN', {
                            hour: '2-digit',
                            minute: '2-digit',
                          })
                        : '-'}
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
                    <p className="text-sm text-muted-foreground">High Risk Periods</p>
                    <p className="text-2xl font-bold">{forecastStats.highRiskPeriods}</p>
                  </div>
                </div>
              </CardContent>
            </Card>
          </div>

          {/* Forecast Chart */}
          <Card className="mb-8">
            <CardHeader>
              <CardTitle>
                {horizonHours}-Hour Demand Forecast — {selectedDept?.name || 'Select Department'}
              </CardTitle>
            </CardHeader>
            <CardContent>
              {loading ? (
                <div className="h-80 flex items-center justify-center">
                  <div className="animate-pulse text-muted-foreground">
                    Loading forecast data...
                  </div>
                </div>
              ) : forecasts.length === 0 ? (
                <div className="h-80 flex flex-col items-center justify-center text-muted-foreground">
                  <TrendingUp className="h-12 w-12 mb-4" />
                  <p>No forecast data available</p>
                  <p className="text-sm">Click "Generate Predictions" to create a new forecast</p>
                </div>
              ) : (
                <DemandForecastChart
                  data={forecasts}
                  departmentName={selectedDept?.name || ''}
                />
              )}
            </CardContent>
          </Card>

          {/* All Departments Overview */}
          <Card>
            <CardHeader>
              <CardTitle>Department Demand Overview</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
                {departments.map((dept) => (
                  <div
                    key={dept.id}
                    onClick={() => setSelectedDepartment(dept.id)}
                    className={cn(
                      'p-4 rounded-lg border cursor-pointer transition-colors',
                      selectedDepartment === dept.id
                        ? 'border-primary bg-primary/5'
                        : 'hover:bg-muted/50'
                    )}
                  >
                    <div className="flex items-center justify-between mb-2">
                      <span className="font-semibold">{dept.abbreviation}</span>
                      <span
                        className={cn(
                          'px-2 py-0.5 rounded text-xs',
                          dept.type === 'critical'
                            ? 'bg-red-100 text-red-700'
                            : 'bg-blue-100 text-blue-700'
                        )}
                      >
                        {dept.type}
                      </span>
                    </div>
                    <p className="text-sm text-muted-foreground">{dept.name}</p>
                    <div className="mt-2 flex items-center justify-between text-sm">
                      <span>Beds: {dept.bed_count}</span>
                      <span className="text-muted-foreground">
                        Ratio: 1:{dept.nurse_ratio}
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>

          {/* Methodology Info */}
          <Card className="mt-8">
            <CardHeader>
              <CardTitle>About These Predictions</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="grid grid-cols-1 md:grid-cols-3 gap-6 text-sm">
                <div>
                  <h4 className="font-medium mb-2">Model Architecture</h4>
                  <p className="text-muted-foreground">
                    LSTM neural network trained on historical admission patterns,
                    incorporating seasonal trends, day-of-week effects, and holiday patterns.
                  </p>
                </div>
                <div>
                  <h4 className="font-medium mb-2">Confidence Intervals</h4>
                  <p className="text-muted-foreground">
                    The chart shows 50% (dark band) and 90% (light band) confidence intervals.
                    Wider bands indicate higher uncertainty in the prediction.
                  </p>
                </div>
                <div>
                  <h4 className="font-medium mb-2">Input Features</h4>
                  <p className="text-muted-foreground">
                    Historical admissions, current census, average acuity, time of day,
                    day of week, and seasonal indicators are used for predictions.
                  </p>
                </div>
              </div>
            </CardContent>
          </Card>
        </div>
      </main>
    </div>
  )
}
