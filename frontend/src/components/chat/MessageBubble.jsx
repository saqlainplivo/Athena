import React, { useState } from 'react'
import ReactMarkdown from 'react-markdown'
import { ChevronDown, ChevronUp, Clock, Cpu } from 'lucide-react'
import ChartMessage from './ChartMessage'

export default function MessageBubble({ message }) {
  const [showCitations, setShowCitations] = useState(false)
  const isUser = message.role === 'user'

  if (isUser) {
    return (
      <div className="flex justify-end mb-4">
        <div className="max-w-[75%] bg-emerald-600 text-white rounded-2xl rounded-br-sm px-4 py-3 text-sm">
          {message.content}
        </div>
      </div>
    )
  }

  // Assistant message
  return (
    <div className="flex justify-start mb-4">
      <div className="max-w-[85%] space-y-2">
        {/* Text content */}
        {message.content && (
          <div className="bg-dark-800 border border-dark-500/20 rounded-2xl rounded-bl-sm px-4 py-3">
            <div className="prose prose-invert prose-sm max-w-none text-gray-300">
              <ReactMarkdown>{message.content}</ReactMarkdown>
            </div>
          </div>
        )}

        {/* Charts */}
        {message.chart_specs && message.chart_specs.length > 0 && (
          <ChartMessage specs={message.chart_specs} />
        )}

        {/* Table data */}
        {message.table_data && message.table_data.rows?.length > 0 && (
          <div className="bg-dark-800 border border-dark-500/20 rounded-xl overflow-hidden">
            <div className="overflow-x-auto max-h-80">
              <table className="w-full text-xs">
                <thead>
                  <tr className="border-b border-dark-500/20">
                    {message.table_data.columns.map((col) => (
                      <th key={col} className="text-left p-2 text-gray-500 uppercase">
                        {col}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {message.table_data.rows.slice(0, 20).map((row, i) => (
                    <tr key={i} className="border-b border-dark-500/10">
                      {message.table_data.columns.map((col) => (
                        <td key={col} className="p-2 text-gray-400 max-w-xs truncate">
                          {row[col] ?? ''}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {message.table_data.rows.length > 20 && (
              <p className="text-xs text-gray-600 p-2 text-center">
                Showing 20 of {message.table_data.rows.length} rows
              </p>
            )}
          </div>
        )}

        {/* Citations */}
        {message.citations && message.citations.length > 0 && (
          <div>
            <button
              onClick={() => setShowCitations(!showCitations)}
              className="flex items-center gap-1 text-xs text-gray-500 hover:text-gray-400 transition-colors"
            >
              {showCitations ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />}
              {message.citations.length} sources
            </button>
            {showCitations && (
              <div className="mt-2 space-y-1">
                {message.citations.map((c, i) => (
                  <div key={i} className="bg-dark-900 rounded-lg p-2 text-xs">
                    <div className="flex items-center gap-2 text-gray-500">
                      {c.ticket_id && <span className="text-emerald-400">#{c.ticket_id}</span>}
                      <span>relevance: {(c.relevance_score * 100).toFixed(0)}%</span>
                    </div>
                    <p className="text-gray-600 mt-1 truncate">{c.snippet}</p>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* Metadata */}
        {message.metadata && (
          <div className="flex items-center gap-3 text-xs text-gray-600">
            <span className="flex items-center gap-1">
              <Cpu className="w-3 h-3" /> {message.metadata.model_used}
            </span>
            <span className="flex items-center gap-1">
              <Clock className="w-3 h-3" /> {Math.round(message.metadata.total_time_ms)}ms
            </span>
            {message.metadata.chunks_retrieved > 0 && (
              <span>{message.metadata.chunks_retrieved} chunks</span>
            )}
          </div>
        )}
      </div>
    </div>
  )
}
