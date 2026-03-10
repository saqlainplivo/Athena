import React from 'react'
import CSVUploader from '../components/upload/CSVUploader'
import PipelineStatus from '../components/upload/PipelineStatus'
import useStore from '../store/useStore'

export default function Upload() {
  const { currentRunId } = useStore()

  return (
    <div className="p-6 space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-gray-100">Data Upload</h1>
        <p className="text-sm text-gray-500 mt-1">
          Upload your Zendesk ticket export CSV to populate the intelligence platform
        </p>
      </div>

      <CSVUploader />
      {currentRunId && <PipelineStatus />}

      {/* Instructions */}
      <div className="max-w-2xl mx-auto mt-8">
        <div className="bg-dark-800 border border-dark-500/20 rounded-xl p-6">
          <h3 className="text-sm font-medium text-gray-200 mb-3">How it works</h3>
          <div className="space-y-3 text-sm text-gray-400">
            <div className="flex items-start gap-3">
              <span className="text-emerald-400 font-mono text-xs mt-0.5">01</span>
              <p>Upload your Zendesk ticket CSV export (up to 50MB)</p>
            </div>
            <div className="flex items-start gap-3">
              <span className="text-emerald-400 font-mono text-xs mt-0.5">02</span>
              <p>The system detects new and changed tickets (incremental updates)</p>
            </div>
            <div className="flex items-start gap-3">
              <span className="text-emerald-400 font-mono text-xs mt-0.5">03</span>
              <p>Tickets are chunked, embedded, and indexed for AI search</p>
            </div>
            <div className="flex items-start gap-3">
              <span className="text-emerald-400 font-mono text-xs mt-0.5">04</span>
              <p>Dashboard and AI chat are ready to explore your data</p>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
