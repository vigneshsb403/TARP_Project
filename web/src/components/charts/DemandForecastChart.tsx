'use client'

import { useEffect, useRef } from 'react'
import ReactEChartsCore from 'echarts-for-react/lib/core'
import * as echarts from 'echarts/core'
import { LineChart } from 'echarts/charts'
import {
  GridComponent,
  TooltipComponent,
  LegendComponent,
  DataZoomComponent,
} from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'

// Register echarts components
echarts.use([
  LineChart,
  GridComponent,
  TooltipComponent,
  LegendComponent,
  DataZoomComponent,
  CanvasRenderer,
])

interface ForecastData {
  time: string
  predicted_admissions: number
  confidence_lower: number
  confidence_upper: number
  confidence_25?: number
  confidence_75?: number
}

interface DemandForecastChartProps {
  data: ForecastData[]
  departmentName: string
}

export function DemandForecastChart({ data, departmentName }: DemandForecastChartProps) {
  const chartRef = useRef<any>(null)

  const formatTime = (time: string) => {
    const date = new Date(time)
    return date.toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' })
  }

  const times = data.map(d => formatTime(d.time))
  const predictions = data.map(d => d.predicted_admissions)
  const lowerBounds = data.map(d => d.confidence_lower)
  const upperBounds = data.map(d => d.confidence_upper)
  const lower25 = data.map(d => d.confidence_25 || d.confidence_lower)
  const upper75 = data.map(d => d.confidence_75 || d.confidence_upper)

  const option = {
    title: {
      text: `Demand Forecast - ${departmentName}`,
      left: 'center',
      textStyle: {
        fontSize: 14,
        fontWeight: 600,
      },
    },
    tooltip: {
      trigger: 'axis',
      axisPointer: {
        type: 'cross',
      },
      formatter: (params: any) => {
        const time = params[0].axisValue
        let html = `<strong>${time}</strong><br/>`

        params.forEach((param: any) => {
          if (param.seriesName === 'Predicted') {
            html += `Predicted: <strong>${param.value.toFixed(1)}</strong><br/>`
          }
        })

        const pred = params.find((p: any) => p.seriesName === 'Predicted')
        if (pred) {
          const idx = pred.dataIndex
          html += `90% CI: ${lowerBounds[idx].toFixed(1)} - ${upperBounds[idx].toFixed(1)}<br/>`
          html += `50% CI: ${lower25[idx].toFixed(1)} - ${upper75[idx].toFixed(1)}`
        }

        return html
      },
    },
    legend: {
      data: ['Predicted', '90% Confidence', '50% Confidence'],
      bottom: 0,
    },
    grid: {
      left: '3%',
      right: '4%',
      bottom: '15%',
      top: '15%',
      containLabel: true,
    },
    xAxis: {
      type: 'category',
      data: times,
      axisLabel: {
        rotate: 45,
      },
    },
    yAxis: {
      type: 'value',
      name: 'Admissions',
      min: 0,
    },
    series: [
      // 90% confidence band (outer fan)
      {
        name: '90% Confidence',
        type: 'line',
        data: upperBounds,
        lineStyle: { opacity: 0 },
        areaStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: 'rgba(59, 130, 246, 0.1)' },
            { offset: 1, color: 'rgba(59, 130, 246, 0.05)' },
          ]),
        },
        stack: 'confidence-90',
        symbol: 'none',
      },
      {
        name: '90% Lower',
        type: 'line',
        data: lowerBounds,
        lineStyle: { opacity: 0 },
        areaStyle: {
          color: 'white',
        },
        stack: 'confidence-90',
        symbol: 'none',
      },
      // 50% confidence band (inner fan)
      {
        name: '50% Confidence',
        type: 'line',
        data: upper75,
        lineStyle: { opacity: 0 },
        areaStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: 'rgba(59, 130, 246, 0.25)' },
            { offset: 1, color: 'rgba(59, 130, 246, 0.15)' },
          ]),
        },
        stack: 'confidence-50',
        symbol: 'none',
      },
      {
        name: '50% Lower',
        type: 'line',
        data: lower25,
        lineStyle: { opacity: 0 },
        areaStyle: {
          color: 'white',
        },
        stack: 'confidence-50',
        symbol: 'none',
      },
      // Main prediction line
      {
        name: 'Predicted',
        type: 'line',
        data: predictions,
        lineStyle: {
          color: '#3b82f6',
          width: 2,
        },
        itemStyle: {
          color: '#3b82f6',
        },
        symbol: 'circle',
        symbolSize: 6,
      },
    ],
  }

  return (
    <div className="w-full h-80">
      <ReactEChartsCore
        ref={chartRef}
        echarts={echarts}
        option={option}
        notMerge={true}
        lazyUpdate={true}
        style={{ height: '100%', width: '100%' }}
      />
    </div>
  )
}
