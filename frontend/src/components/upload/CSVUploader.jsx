import React, { useCallback, useState } from 'react'
import { useDropzone } from 'react-dropzone'
import { Upload, FileText, AlertCircle, Database } from 'lucide-react'
import axios from 'axios'
import useStore from '../../store/useStore'

export default function CSVUploader() {
  const [uploading, setUploading] = useState(false)
  const [error, setError] = useState(null)
  const { setCurrentRunId } = useStore()

  const ingestDefault = useCallback(async () => {
    setError(null)
    setUploading(true)

    try {
      const response = await axios.post('/api/ingest')
      setCurrentRunId(response.data.run_id)
    } catch (err) {
      setError(err.response?.data?.detail || 'Ingest failed')
    } finally {
      setUploading(false)
    }
  }, [setCurrentRunId])

  const onDrop = useCallback(async (acceptedFiles) => {
    const file = acceptedFiles[0]
    if (!file) return

    if (!file.name.endsWith('.csv')) {
      setError('Please upload a CSV file')
      return
    }

    if (file.size > 100 * 1024 * 1024) {
      setError('File exceeds 100MB limit')
      return
    }

    setError(null)
    setUploading(true)

    try {
      const formData = new FormData()
      formData.append('file', file)

      const response = await axios.post('/api/upload', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })

      setCurrentRunId(response.data.run_id)
    } catch (err) {
      setError(err.response?.data?.detail || 'Upload failed')
    } finally {
      setUploading(false)
    }
  }, [setCurrentRunId])

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: { 'text/csv': ['.csv'] },
    maxFiles: 1,
    disabled: uploading,
  })

  return (
    <div className="max-w-2xl mx-auto space-y-4">
      {/* Quick ingest button */}
      <button
        onClick={ingestDefault}
        disabled={uploading}
        className="w-full bg-emerald-600 hover:bg-emerald-700 disabled:bg-gray-700 disabled:cursor-wait text-white rounded-xl p-5 flex items-center justify-center gap-3 transition-colors"
      >
        {uploading ? (
          <>
            <div className="w-5 h-5 border-2 border-white border-t-transparent rounded-full animate-spin" />
            <span>Processing...</span>
          </>
        ) : (
          <>
            <Database className="w-5 h-5" />
            <div className="text-left">
              <p className="font-medium">Ingest Zendesk Tickets</p>
              <p className="text-xs text-emerald-200 opacity-75">Run pipeline on Zendesk_tix.csv</p>
            </div>
          </>
        )}
      </button>

      <div className="flex items-center gap-3 text-gray-600 text-xs">
        <div className="flex-1 border-t border-dark-500/20" />
        <span>or upload a different CSV</span>
        <div className="flex-1 border-t border-dark-500/20" />
      </div>

      {/* Drag and drop upload */}
      <div
        {...getRootProps()}
        className={`border-2 border-dashed rounded-xl p-10 text-center cursor-pointer transition-all ${
          isDragActive
            ? 'border-emerald-500 bg-emerald-500/5'
            : uploading
            ? 'border-gray-700 bg-dark-800 cursor-wait'
            : 'border-dark-500/30 hover:border-emerald-500/50 bg-dark-800'
        }`}
      >
        <input {...getInputProps()} />

        {uploading ? (
          <div className="space-y-3">
            <div className="w-12 h-12 border-2 border-emerald-500 border-t-transparent rounded-full animate-spin mx-auto" />
            <p className="text-gray-400">Uploading...</p>
          </div>
        ) : (
          <div className="space-y-4">
            <div className="w-14 h-14 bg-emerald-500/10 rounded-full flex items-center justify-center mx-auto">
              {isDragActive ? (
                <FileText className="w-7 h-7 text-emerald-400" />
              ) : (
                <Upload className="w-7 h-7 text-emerald-400" />
              )}
            </div>
            <div>
              <p className="text-gray-200 font-medium">
                {isDragActive ? 'Drop your CSV here' : 'Upload a Custom CSV'}
              </p>
              <p className="text-sm text-gray-500 mt-1">
                Drag and drop or click to browse. Max 100MB.
              </p>
            </div>
          </div>
        )}
      </div>

      {error && (
        <div className="mt-4 bg-red-500/10 border border-red-500/30 rounded-lg p-3 flex items-center gap-2">
          <AlertCircle className="w-4 h-4 text-red-400 flex-shrink-0" />
          <p className="text-sm text-red-400">{error}</p>
        </div>
      )}
    </div>
  )
}
