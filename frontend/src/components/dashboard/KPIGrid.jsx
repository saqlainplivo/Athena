import React from 'react'
import { TrendingUp, Clock, ThumbsUp, AlertCircle } from 'lucide-react'
import { useOverview } from '../../hooks/useAnalytics'

const KPI_CARDS = [
  {
    key: 'total_tickets',
    label: 'Total Tickets',
    icon: TrendingUp,
    format: (v) => v?.toLocaleString() || '0',
    color: 'text-emerald-400',
    bg: 'bg-emerald-500/10',
  },
  {
    key: 'avg_resolution_hours',
    label: 'Avg Resolution',
    icon: Clock,
    format: (v) => `${v || 0}h`,
    color: 'text-blue-400',
    bg: 'bg-blue-500/10',
  },
  {
    key: 'csat_percentage',
    label: 'CSAT Score',
    icon: ThumbsUp,
    format: (v) => `${v || 0}%`,
    color: 'text-yellow-400',
    bg: 'bg-yellow-500/10',
  },
  {
    key: 'open_tickets',
    label: 'Open Tickets',
    icon: AlertCircle,
    format: (v) => v?.toLocaleString() || '0',
    color: 'text-red-400',
    bg: 'bg-red-500/10',
  },
]

export default function KPIGrid() {
  const { data, isLoading } = useOverview()

  return (
    <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
      {KPI_CARDS.map((kpi) => {
        const Icon = kpi.icon
        const value = data?.[kpi.key]
        return (
          <div
            key={kpi.key}
            className="bg-dark-800 border border-dark-500/20 rounded-xl p-5 hover:border-emerald-500/30 transition-colors"
          >
            <div className="flex items-center justify-between mb-3">
              <span className="text-xs text-gray-500 uppercase tracking-wider">
                {kpi.label}
              </span>
              <div className={`${kpi.bg} p-2 rounded-lg`}>
                <Icon className={`w-4 h-4 ${kpi.color}`} />
              </div>
            </div>
            <div className="text-2xl font-bold text-white">
              {isLoading ? (
                <div className="h-8 w-20 bg-dark-500/30 rounded animate-pulse" />
              ) : (
                kpi.format(value)
              )}
            </div>
          </div>
        )
      })}
    </div>
  )
}
