import React from 'react'
import ChartPanel from './ChartPanel'
import { useProductBreakdown, useIssueTypes } from '../../hooks/useAnalytics'

export default function ProductsTab() {
  const { data: products } = useProductBreakdown()
  const { data: issues } = useIssueTypes()

  return (
    <div className="space-y-6">
      <ChartPanel
        spec={{
          chart_type: 'bar',
          title: 'Tickets by Product',
          description: 'Total ticket volume per product line',
          data: (products || []).slice(0, 15),
          x_key: 'product',
          y_key: 'count',
          show_legend: false,
          show_grid: true,
        }}
        height={400}
      />

      <ChartPanel
        spec={{
          chart_type: 'bar',
          title: 'Top Issue Types',
          description: 'Most common issue categories across all products',
          data: (issues || []).slice(0, 15),
          x_key: 'issue_type',
          y_key: 'count',
          colors: ['#F59E0B'],
          show_legend: false,
          show_grid: true,
        }}
        height={400}
      />
    </div>
  )
}
