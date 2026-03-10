import React from 'react'
import { Sparkles } from 'lucide-react'

const SUGGESTED_PROMPTS = [
  "What's causing the most tickets this month?",
  "Which agent has the best resolution time?",
  "Show me a breakdown of 10DLC issues",
  "Why are delivery rates low for international SMS?",
  "Compare CSAT across product lines",
  "What's the trend in voice call failures?",
  "Which customers generate the most high-priority tickets?",
  "Show resolution time distribution as a chart",
  "What are the top 5 issues for Tier 1 support?",
  "How does EMEA compare to PST shift on resolution speed?",
]

export default function SuggestedPrompts({ onSelect }) {
  return (
    <div className="p-6">
      <div className="flex items-center gap-2 mb-4">
        <Sparkles className="w-4 h-4 text-emerald-400" />
        <span className="text-sm text-gray-400">Suggested questions</span>
      </div>
      <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
        {SUGGESTED_PROMPTS.map((prompt, i) => (
          <button
            key={i}
            onClick={() => onSelect(prompt)}
            className="text-left text-sm bg-dark-800 border border-dark-500/20 rounded-lg p-3 text-gray-400 hover:text-emerald-400 hover:border-emerald-500/30 transition-all"
          >
            {prompt}
          </button>
        ))}
      </div>
    </div>
  )
}
