import React from 'react'
import ChartPanel from './ChartPanel'
import { useAgentPerformance } from '../../hooks/useAnalytics'

export default function AgentsTab() {
  const { data: agents, isLoading } = useAgentPerformance()

  if (isLoading) {
    return <div className="text-gray-500 p-4">Loading agent data...</div>
  }

  const topByVolume = (agents || []).slice(0, 15).map(a => ({
    name: a.assignee,
    tickets: a.ticket_count,
  }))

  const topByResolution = [...(agents || [])]
    .sort((a, b) => a.avg_resolution_hours - b.avg_resolution_hours)
    .slice(0, 15)
    .map(a => ({
      name: a.assignee,
      hours: a.avg_resolution_hours,
    }))

  const topByCSAT = [...(agents || [])]
    .filter(a => a.ticket_count >= 5)
    .sort((a, b) => b.csat_percentage - a.csat_percentage)
    .slice(0, 15)
    .map(a => ({
      name: a.assignee,
      csat: a.csat_percentage,
    }))

  return (
    <div className="space-y-6">
      <ChartPanel
        spec={{
          chart_type: 'bar',
          title: 'Agent Ticket Volume',
          description: 'Number of tickets handled per agent',
          data: topByVolume,
          x_key: 'name',
          y_key: 'tickets',
          show_legend: false,
          show_grid: true,
        }}
        height={400}
      />

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <ChartPanel
          spec={{
            chart_type: 'bar',
            title: 'Fastest Resolution (Hours)',
            description: 'Agents with lowest average resolution time',
            data: topByResolution,
            x_key: 'name',
            y_key: 'hours',
            colors: ['#06B6D4'],
            show_legend: false,
            show_grid: true,
          }}
        />

        <ChartPanel
          spec={{
            chart_type: 'bar',
            title: 'Highest CSAT Percentage',
            description: 'Agents with best satisfaction scores (min 5 tickets)',
            data: topByCSAT,
            x_key: 'name',
            y_key: 'csat',
            colors: ['#F59E0B'],
            show_legend: false,
            show_grid: true,
          }}
        />
      </div>

      {/* Agent table */}
      <div className="bg-dark-800 border border-dark-500/20 rounded-xl overflow-hidden">
        <div className="p-4 border-b border-dark-500/20">
          <h3 className="text-sm font-medium text-gray-200">Agent Performance Table</h3>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-dark-500/20 text-gray-500 text-xs uppercase">
                <th className="text-left p-3">Agent</th>
                <th className="text-right p-3">Tickets</th>
                <th className="text-right p-3">Avg Resolution</th>
                <th className="text-right p-3">CSAT %</th>
              </tr>
            </thead>
            <tbody>
              {(agents || []).map((a, i) => (
                <tr key={i} className="border-b border-dark-500/10 hover:bg-dark-500/10">
                  <td className="p-3 text-gray-300">{a.assignee}</td>
                  <td className="p-3 text-right text-gray-400">{a.ticket_count}</td>
                  <td className="p-3 text-right text-gray-400">{a.avg_resolution_hours}h</td>
                  <td className="p-3 text-right">
                    <span className={a.csat_percentage > 50 ? 'text-emerald-400' : 'text-red-400'}>
                      {a.csat_percentage}%
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
