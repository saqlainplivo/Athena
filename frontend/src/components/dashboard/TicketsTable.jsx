import React, { useState } from 'react'
import { useRecentTickets } from '../../hooks/useAnalytics'

export default function TicketsTable() {
  const { data: tickets, isLoading } = useRecentTickets()
  const [sortField, setSortField] = useState('created_at')
  const [sortDir, setSortDir] = useState('desc')

  const handleSort = (field) => {
    if (sortField === field) {
      setSortDir(sortDir === 'asc' ? 'desc' : 'asc')
    } else {
      setSortField(field)
      setSortDir('desc')
    }
  }

  const sorted = [...(tickets || [])].sort((a, b) => {
    const aVal = a[sortField] || ''
    const bVal = b[sortField] || ''
    const cmp = typeof aVal === 'number'
      ? aVal - bVal
      : String(aVal).localeCompare(String(bVal))
    return sortDir === 'asc' ? cmp : -cmp
  })

  const columns = [
    { key: 'id', label: 'ID', width: 'w-20' },
    { key: 'subject', label: 'Subject', width: 'w-64' },
    { key: 'product', label: 'Product', width: 'w-32' },
    { key: 'assignee', label: 'Assignee', width: 'w-32' },
    { key: 'status', label: 'Status', width: 'w-24' },
    { key: 'priority', label: 'Priority', width: 'w-24' },
    { key: 'satisfaction', label: 'CSAT', width: 'w-24' },
    { key: 'resolution_hours', label: 'Res. Time', width: 'w-24' },
  ]

  return (
    <div className="bg-dark-800 border border-dark-500/20 rounded-xl overflow-hidden">
      <div className="p-4 border-b border-dark-500/20 flex items-center justify-between">
        <h3 className="text-sm font-medium text-gray-200">Recent Tickets</h3>
        <span className="text-xs text-gray-500">{sorted.length} tickets</span>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-dark-500/20">
              {columns.map((col) => (
                <th
                  key={col.key}
                  className={`text-left p-3 text-xs uppercase text-gray-500 cursor-pointer hover:text-gray-300 ${col.width}`}
                  onClick={() => handleSort(col.key)}
                >
                  {col.label}
                  {sortField === col.key && (
                    <span className="ml-1">{sortDir === 'asc' ? '↑' : '↓'}</span>
                  )}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {isLoading ? (
              Array.from({ length: 5 }).map((_, i) => (
                <tr key={i} className="border-b border-dark-500/10">
                  {columns.map((col) => (
                    <td key={col.key} className="p-3">
                      <div className="h-4 bg-dark-500/30 rounded animate-pulse" />
                    </td>
                  ))}
                </tr>
              ))
            ) : (
              sorted.map((ticket, i) => (
                <tr
                  key={ticket.id || i}
                  className="border-b border-dark-500/10 hover:bg-dark-500/10 transition-colors"
                >
                  <td className="p-3 text-gray-400 font-mono text-xs">{ticket.id}</td>
                  <td className="p-3 text-gray-300 max-w-xs truncate">{ticket.subject}</td>
                  <td className="p-3 text-gray-400">{ticket.product}</td>
                  <td className="p-3 text-gray-400">{ticket.assignee}</td>
                  <td className="p-3">
                    <StatusBadge status={ticket.status} />
                  </td>
                  <td className="p-3">
                    <PriorityBadge priority={ticket.priority} />
                  </td>
                  <td className="p-3 text-gray-400">{ticket.satisfaction}</td>
                  <td className="p-3 text-gray-400">{ticket.resolution_hours}h</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  )
}

function StatusBadge({ status }) {
  const colors = {
    Closed: 'bg-gray-500/20 text-gray-400',
    Solved: 'bg-emerald-500/20 text-emerald-400',
    Open: 'bg-blue-500/20 text-blue-400',
    Pending: 'bg-yellow-500/20 text-yellow-400',
    Hold: 'bg-orange-500/20 text-orange-400',
    New: 'bg-purple-500/20 text-purple-400',
  }
  return (
    <span className={`text-xs px-2 py-0.5 rounded-full ${colors[status] || 'bg-gray-500/20 text-gray-400'}`}>
      {status}
    </span>
  )
}

function PriorityBadge({ priority }) {
  const colors = {
    Urgent: 'text-red-400',
    High: 'text-orange-400',
    Normal: 'text-gray-400',
    Low: 'text-gray-600',
  }
  return <span className={`text-xs ${colors[priority] || 'text-gray-400'}`}>{priority}</span>
}
