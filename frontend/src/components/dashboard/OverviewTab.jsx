import React from 'react'
import KPIGrid from './KPIGrid'
import ChartPanel from './ChartPanel'
import {
  useProductBreakdown, useTimeSeries, useShiftDistribution,
  useResolutionBuckets, useSatisfaction,
} from '../../hooks/useAnalytics'

export default function OverviewTab() {
  const { data: products } = useProductBreakdown()
  const { data: timeSeries } = useTimeSeries()
  const { data: shifts } = useShiftDistribution()
  const { data: resolution } = useResolutionBuckets()
  const { data: satisfaction } = useSatisfaction()

  return (
    <div className="space-y-6">
      <KPIGrid />

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <ChartPanel
          spec={{
            chart_type: 'line',
            title: 'Ticket Volume Over Time',
            description: 'Monthly ticket count trend',
            data: timeSeries || [],
            x_key: 'month',
            y_key: 'count',
            colors: ['#10B981'],
            show_legend: false,
            show_grid: true,
          }}
        />

        <ChartPanel
          spec={{
            chart_type: 'bar',
            title: 'Tickets by Product',
            description: 'Distribution across product lines',
            data: (products || []).slice(0, 10),
            x_key: 'product',
            y_key: 'count',
            show_legend: false,
            show_grid: true,
          }}
        />

        <ChartPanel
          spec={{
            chart_type: 'pie',
            title: 'Shift Distribution',
            description: 'Ticket volume by support shift',
            data: shifts || [],
            x_key: 'shift',
            y_key: 'count',
            show_legend: true,
            show_grid: false,
          }}
        />

        <ChartPanel
          spec={{
            chart_type: 'bar',
            title: 'Resolution Time Distribution',
            description: 'How long it takes to resolve tickets',
            data: resolution || [],
            x_key: 'bucket',
            y_key: 'count',
            colors: ['#06B6D4'],
            show_legend: false,
            show_grid: true,
          }}
        />

        <ChartPanel
          spec={{
            chart_type: 'pie',
            title: 'Customer Satisfaction',
            description: 'CSAT score distribution',
            data: satisfaction || [],
            x_key: 'satisfaction',
            y_key: 'count',
            show_legend: true,
            show_grid: false,
          }}
          height={320}
        />
      </div>
    </div>
  )
}
