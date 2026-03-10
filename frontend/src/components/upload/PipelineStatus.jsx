import React, { useEffect, useState } from 'react'
import { CheckCircle, XCircle, Loader, ArrowRight } from 'lucide-react'
import axios from 'axios'
import useStore from '../../store/useStore'

const PIPELINE_STEPS = [
  { node: 'validate_csv', label: 'Validating CSV', emoji: '🔍' },
  { node: 'detect_changes', label: 'Detecting changes', emoji: '🔄' },
  { node: 'chunk_documents', label: 'Chunking tickets', emoji: '🧩' },
  { node: 'drift_check', label: 'Drift check', emoji: '🛡️' },
  { node: 'embed_documents', label: 'Embedding', emoji: '🧠' },
  { node: 'upsert_vectors', label: 'Indexing to Qdrant', emoji: '📦' },
  { node: 'update_postgres', label: 'Updating database', emoji: '💾' },
  { node: 'rebuild_aggregates', label: 'Rebuilding summaries', emoji: '📊' },
  { node: 'update_cache', label: 'Invalidating caches', emoji: '🗑️' },
  { node: 'complete', label: 'Complete', emoji: '✅' },
]

export default function PipelineStatus() {
  const { currentRunId, setActivePage } = useStore()
  const [status, setStatus] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    if (!currentRunId) return

    const interval = setInterval(async () => {
      try {
        const res = await axios.get(`/api/pipeline/status/${currentRunId}`)
        setStatus(res.data)

        if (res.data.status === 'COMPLETE' || res.data.status === 'FAILED') {
          clearInterval(interval)
        }
      } catch (err) {
        setError(err.message)
        clearInterval(interval)
      }
    }, 2000)

    return () => clearInterval(interval)
  }, [currentRunId])

  if (!currentRunId) return null

  const progressPct = status?.progress_pct || 0
  const isComplete = status?.status === 'COMPLETE'
  const isFailed = status?.status === 'FAILED'

  return (
    <div className="max-w-2xl mx-auto mt-8">
      <div className="bg-dark-800 border border-dark-500/20 rounded-xl p-6">
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-sm font-medium text-gray-200">
            Pipeline: {currentRunId}
          </h3>
          <span className={`text-xs px-2 py-0.5 rounded-full ${
            isComplete ? 'bg-emerald-500/20 text-emerald-400' :
            isFailed ? 'bg-red-500/20 text-red-400' :
            'bg-blue-500/20 text-blue-400'
          }`}>
            {status?.status || 'PENDING'}
          </span>
        </div>

        {/* Progress bar */}
        <div className="w-full bg-dark-900 rounded-full h-2 mb-6">
          <div
            className={`h-2 rounded-full transition-all duration-500 ${
              isFailed ? 'bg-red-500' : 'bg-emerald-500'
            }`}
            style={{ width: `${progressPct}%` }}
          />
        </div>

        {/* Steps */}
        <div className="space-y-2">
          {PIPELINE_STEPS.map((step, i) => {
            const stepPct = (i + 1) * 10
            const isDone = progressPct >= stepPct
            const isCurrent = progressPct >= stepPct - 10 && progressPct < stepPct

            return (
              <div
                key={step.node}
                className={`flex items-center gap-3 py-1.5 text-sm ${
                  isDone ? 'text-emerald-400' :
                  isCurrent ? 'text-blue-400' :
                  'text-gray-600'
                }`}
              >
                {isDone ? (
                  <CheckCircle className="w-4 h-4" />
                ) : isCurrent ? (
                  <Loader className="w-4 h-4 animate-spin" />
                ) : (
                  <div className="w-4 h-4 border border-gray-700 rounded-full" />
                )}
                <span>{step.emoji} {step.label}</span>
              </div>
            )
          })}
        </div>

        {/* Stats on complete */}
        {isComplete && status?.stats && (
          <div className="mt-6 pt-4 border-t border-dark-500/20">
            <h4 className="text-xs uppercase text-gray-500 mb-3">Results</h4>
            <div className="grid grid-cols-2 gap-3">
              {Object.entries(status.stats).map(([key, val]) => (
                <div key={key} className="bg-dark-900 rounded-lg p-3">
                  <p className="text-xs text-gray-500">{key.replace(/_/g, ' ')}</p>
                  <p className="text-lg font-bold text-emerald-400">
                    {typeof val === 'number' ? val.toLocaleString() : val}
                  </p>
                </div>
              ))}
            </div>
            <button
              onClick={() => setActivePage('dashboard')}
              className="mt-4 w-full bg-emerald-500 hover:bg-emerald-600 text-white py-2 px-4 rounded-lg flex items-center justify-center gap-2 transition-colors"
            >
              View Dashboard <ArrowRight className="w-4 h-4" />
            </button>
          </div>
        )}

        {/* Error */}
        {isFailed && (
          <div className="mt-4 bg-red-500/10 border border-red-500/30 rounded-lg p-3">
            <p className="text-sm text-red-400">{status?.error || 'Pipeline failed'}</p>
          </div>
        )}
      </div>
    </div>
  )
}
