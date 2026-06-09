import React, { useEffect } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { Download, RefreshCw, Mail, Newspaper } from 'lucide-react'
import client from '../api/client'

export default function Ingestion() {
  const queryClient = useQueryClient()

  const { data: runs, isLoading } = useQuery({
    queryKey: ['ingest-runs'],
    queryFn: () => client.get('/api/ingest/runs?page=1&page_size=30').then((r) => r.data),
    refetchInterval: (data: any) => {
      const hasRunning = data?.some?.((r: any) => r.status === 'running')
      return hasRunning ? 5000 : 30000
    },
  })

  const emailMut = useMutation({
    mutationFn: () => client.post('/api/ingest/email').then((r) => r.data),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['ingest-runs'] }),
  })

  const newsMut = useMutation({
    mutationFn: () => client.post('/api/ingest/news').then((r) => r.data),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['ingest-runs'] }),
  })

  const isPending = emailMut.isPending || newsMut.isPending

  return (
    <div className="space-y-6 max-w-4xl">
      <div>
        <h1 className="text-2xl font-bold text-white">Ingestion</h1>
        <p className="text-white/40 text-sm mt-1">Trigger manual ingestion or view run history</p>
      </div>

      {/* Trigger buttons */}
      <div className="flex gap-3">
        <button
          onClick={() => emailMut.mutate()}
          disabled={isPending}
          className="flex items-center gap-2 bg-sidebar border border-white/10 hover:border-accent/40 text-white px-4 py-2 rounded-lg text-sm disabled:opacity-50 transition-colors"
        >
          <Mail size={14} className="text-accent" />
          {emailMut.isPending ? 'Running…' : 'Ingest Email'}
        </button>
        <button
          onClick={() => newsMut.mutate()}
          disabled={isPending}
          className="flex items-center gap-2 bg-sidebar border border-white/10 hover:border-accent/40 text-white px-4 py-2 rounded-lg text-sm disabled:opacity-50 transition-colors"
        >
          <Newspaper size={14} className="text-accent" />
          {newsMut.isPending ? 'Running…' : 'Ingest News'}
        </button>
      </div>

      {/* Results */}
      {(emailMut.data || newsMut.data) && (
        <div className="bg-green-500/10 border border-green-500/20 rounded-lg px-4 py-3 text-sm text-green-400">
          {emailMut.data && `Email: ${emailMut.data.items_ingested} items ingested`}
          {newsMut.data && `News: ${newsMut.data.items_ingested} items ingested`}
        </div>
      )}

      {/* Runs table */}
      <div className="bg-sidebar rounded-xl border border-white/10 overflow-hidden">
        <div className="px-4 py-3 border-b border-white/10 flex items-center justify-between">
          <h2 className="text-sm font-semibold text-white/70">Run History</h2>
          <button
            onClick={() => queryClient.invalidateQueries({ queryKey: ['ingest-runs'] })}
            className="text-white/30 hover:text-white"
          >
            <RefreshCw size={13} />
          </button>
        </div>

        {isLoading ? (
          <div className="p-6 text-center text-white/30 text-sm">Loading…</div>
        ) : runs?.length === 0 ? (
          <div className="p-6 text-center text-white/30 text-sm">No runs yet.</div>
        ) : (
          <table className="w-full text-sm">
            <thead>
              <tr className="text-white/30 text-xs">
                <th className="px-4 py-2 text-left">Source</th>
                <th className="px-4 py-2 text-left">Status</th>
                <th className="px-4 py-2 text-right">Items</th>
                <th className="px-4 py-2 text-right">Duration</th>
                <th className="px-4 py-2 text-right">Started</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/5">
              {runs?.map((run: any) => {
                const duration = run.finished_at && run.started_at
                  ? ((new Date(run.finished_at).getTime() - new Date(run.started_at).getTime()) / 1000).toFixed(1) + 's'
                  : '—'
                return (
                  <tr key={run.id} className="hover:bg-white/2">
                    <td className="px-4 py-2 text-white/70 uppercase text-xs tracking-wide">{run.source_type}</td>
                    <td className="px-4 py-2">
                      <span className={`px-2 py-0.5 rounded text-xs font-medium ${
                        run.status === 'success' ? 'bg-green-500/10 text-green-400' :
                        run.status === 'failed' ? 'bg-red-500/10 text-red-400' :
                        'bg-yellow-500/10 text-yellow-400'
                      }`}>
                        {run.status}
                      </span>
                    </td>
                    <td className="px-4 py-2 text-right text-white/60">{run.items_ingested}</td>
                    <td className="px-4 py-2 text-right text-white/40">{duration}</td>
                    <td className="px-4 py-2 text-right text-white/30 text-xs">
                      {run.started_at ? new Date(run.started_at).toLocaleString() : '—'}
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        )}
      </div>
    </div>
  )
}
