import React from 'react'
import ChartPanel from '../dashboard/ChartPanel'

export default function ChartMessage({ specs }) {
  if (!specs || specs.length === 0) return null

  return (
    <div className="space-y-4 mt-3">
      {specs.map((spec, i) => (
        <ChartPanel key={i} spec={spec} height={280} />
      ))}
    </div>
  )
}
