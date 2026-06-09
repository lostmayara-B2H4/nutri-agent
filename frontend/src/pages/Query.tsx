import React, { useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { Send, ChevronDown, ChevronUp, Clock, Cpu, Cloud } from 'lucide-react'
import client from '../api/client'
import clsx from 'clsx'

interface QueryResult {
  query_id: string
  answer: string
  sources: Array<{ title?: string; source?: string; ticker?: string }>
  model_used: string
  latency_ms: number
}

export default function Query() {
  const [question, setQuestion] = useState('')
  const [ticker, setTicker] = useState('')
  const [result, setResult] = useState<QueryResult | null>(null)
  const [sourcesOpen, setSourcesOpen] = useState(false)
  const [selectedHistory, setSelectedHistory] = useState<string | null>(null)

  const { data: runs } = useQuery({
    queryKey: ['query-history'],
    queryFn: () => client.get('/api/ingest/runs?page=1&page_size=20').then((r) => r.data),
  })

  const mutation = useMutation({
    mutationFn: (payload: { question: string; ticker?: string }) =>
      client.post<QueryResult>('/api/query', payload).then((r) => r.data),
    onSuccess: (data) => {
      setResult(data)
      setSourcesOpen(false)
    },
  })

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    if (!question.trim()) return
    mutation.mutate({ question, ticker: ticker || undefined })
  }

  return (
    <div className="space-y-6 max-w-4xl">
      <div>
        <h1 className="text-2xl font-bold text-white">Query</h1>
        <p className="text-white/40 text-sm mt-1">Ask anything about your tracked assets</p>
      </div>

      {/* Input */}
      <form onSubmit={handleSubmit} className="bg-sidebar rounded-xl border border-white/10 p-4 space-y-3">
        <textarea
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="What is the current outlook for UMG.AS based on recent analyst reports?"
          rows={3}
          className="w-full bg-bg border border-white/10 rounded-lg px-3 py-2 text-white text-sm focus:outline-none focus:border-accent resize-none"
        />
        <div className="flex gap-3">
          <input
            type="text"
            value={ticker}
            onChange={(e) => setTicker(e.target.value)}
            placeholder="Ticker (optional)"
            className="flex-none w-36 bg-bg border border-white/10 rounded-lg px-3 py-2 text-white text-sm focus:outline-none focus:border-accent"
          />
          <button
            type="submit"
            disabled={mutation.isPending || !question.trim()}
            className="flex items-center gap-2 bg-accent text-bg font-semibold px-4 py-2 rounded-lg text-sm hover:bg-accent/90 disabled:opacity-50 transition-colors"
          >
            <Send size={14} />
            {mutation.isPending ? 'Querying…' : 'Ask'}
          </button>
        </div>
        {mutation.isError && (
          <p className="text-red-400 text-sm">{(mutation.error as any)?.response?.data?.detail || 'Query failed'}</p>
        )}
      </form>

      {/* Result */}
      {result && (
        <div className="bg-sidebar rounded-xl border border-white/10 p-5 space-y-4">
          <div className="flex items-center gap-3 flex-wrap">
            <span className={clsx(
              'flex items-center gap-1 px-2 py-0.5 rounded text-xs font-medium',
              result.model_used === 'cloud' ? 'bg-blue-500/10 text-blue-400' : 'bg-green-500/10 text-green-400'
            )}>
              {result.model_used === 'cloud' ? <Cloud size={10} /> : <Cpu size={10} />}
              {result.model_used === 'cloud' ? 'Cloud' : 'Local'}
            </span>
            <span className="flex items-center gap-1 px-2 py-0.5 rounded text-xs font-medium bg-white/5 text-white/50">
              <Clock size={10} />
              {result.latency_ms.toFixed(0)}ms
            </span>
          </div>

          <div className="text-white/90 text-sm leading-relaxed whitespace-pre-wrap">{result.answer}</div>

          {result.sources?.length > 0 && (
            <div>
              <button
                onClick={() => setSourcesOpen(!sourcesOpen)}
                className="flex items-center gap-1 text-xs text-accent/70 hover:text-accent"
              >
                {sourcesOpen ? <ChevronUp size={12} /> : <ChevronDown size={12} />}
                {result.sources.length} source{result.sources.length !== 1 ? 's' : ''}
              </button>
              {sourcesOpen && (
                <ul className="mt-2 space-y-1">
                  {result.sources.map((s, i) => (
                    <li key={i} className="text-xs text-white/40 pl-3 border-l border-white/10">
                      {s.title || s.source || 'Source'} {s.ticker && `(${s.ticker})`}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  )
}
